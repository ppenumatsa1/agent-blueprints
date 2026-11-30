"""Bounded, event-only delivery for one supported Responses hook lifecycle."""

from __future__ import annotations

import asyncio
import json
import logging
import re
import threading
from collections import deque
from contextvars import ContextVar
from typing import Any, Callable
from uuid import UUID, uuid4

from opentelemetry import context, trace
from opentelemetry.trace import Link, SpanKind, Status, StatusCode

from app.order_resolution.observability import stage_completion_observer, stage_observer

_LOG = logging.getLogger(__name__)
_current: ContextVar[InvocationObservations | None] = ContextVar(
    "order_resolution_observations", default=None
)


def _current_task() -> asyncio.Task[Any] | None:
    try:
        return asyncio.current_task()
    except RuntimeError:
        return None


class ObservationDeliveryError(RuntimeError):
    pass


class InvocationObservations:
    MAX_EVENTS = 64
    MAX_BATCHES = 4

    def __init__(
        self,
        *,
        on_delivery_failed: Callable[[InvocationObservations], None] | None = None,
    ) -> None:
        self.invocation_id = uuid4()
        self.case_id: UUID | None = None
        self.conversation_id: str | None = None
        self.phase: str | None = None
        self.deliver: Callable[[UUID, dict[str, Any]], None] | None = None
        self.events: list[dict[str, Any]] = []
        self.pending: deque[str] = deque()
        self.incomplete = False
        self.delivery_failed = False
        self.anchor_context = trace.get_current_span().get_span_context()
        self._open_stages: set[str] = set()
        self._owner_task = _current_task()
        self._owner_closed = False
        self._detached = False
        self._finalized = False
        self._delivered = True
        self._retry_queued = False
        self._on_delivery_failed = on_delivery_failed
        self._lock = threading.RLock()
        self._current_token = _current.set(self)
        self._observer_token = stage_observer.set(self.observe)
        self._completion_token = stage_completion_observer.set(self.finish)

    def bind(self, store: Any, case_id: UUID, conversation_id: str, phase: str) -> None:
        with self._lock:
            if _current_task() is not self._owner_task:
                self._detached = True
            if self.case_id is not None:
                if (self.case_id, self.conversation_id, self.phase) != (
                    case_id,
                    conversation_id,
                    phase,
                ):
                    self.incomplete = True
                return
            self.case_id, self.conversation_id, self.phase = case_id, conversation_id, phase
            callback = getattr(store, "append_observations", None)
            self.deliver = callback if callable(callback) else None

    def owns_hook_completion(self) -> bool:
        with self._lock:
            return not self._detached and self.case_id is not None

    def hook_status(self) -> str:
        with self._lock:
            if self.case_id is None:
                return "unavailable"
            if not self._finalized:
                return "incomplete" if self.incomplete or self.delivery_failed else "recording"
            return "incomplete" if not self._delivered or self.incomplete else "complete"

    def observe(self, **values: Any) -> None:
        with self._lock:
            if self._finalized:
                return
            if (
                self.case_id != values["case_id"]
                or self.conversation_id != values["conversation_id"]
                or len(self.events) >= self.MAX_EVENTS
            ):
                self.incomplete = True
                return
            event = {
                "event_id": str(uuid4()),
                "stage_instance_id": str(values["stage_instance_id"]),
                "invocation_id": str(self.invocation_id),
                "phase": self.phase,
                "stage": values["stage"],
                "state": values["state"],
                "created_at": values["created_at"].isoformat(),
            }
            if values.get("kind") == "executor":
                event["kind"] = "executor"
            span = values["span_context"]
            if span.is_valid:
                event.update(trace_id=f"{span.trace_id:032x}", span_id=f"{span.span_id:016x}")
            if values["error_type"] is not None:
                event["error_type"] = values["error_type"]
            instance_id = event["stage_instance_id"]
            if event["state"] == "started":
                self._open_stages.add(instance_id)
            elif instance_id in self._open_stages:
                self._open_stages.remove(instance_id)
            else:
                self.incomplete = True
            self.events.append(event)

    def flush(self, status: str = "recording") -> bool:
        with self._lock:
            if self.case_id is None:
                return True
            if len(self.pending) >= self.MAX_BATCHES:
                self.incomplete = True
                _LOG.warning("workflow_observations_buffer_full")
                return False
            batch = {
                "schema_version": (
                    "workflow-step-batch/2"
                    if any(event.get("kind") == "executor" for event in self.events)
                    else "workflow-step-batch/1"
                ),
                "batch_id": str(uuid4()),
                "conversation_id": self.conversation_id,
                "channel": "foundry-responses",
                "invocation_id": str(self.invocation_id),
                "phase": self.phase,
                "capture_status": "incomplete" if self.incomplete else status,
                "events": self.events,
            }
            # Serialized before dispatch; transport mutation cannot change a retry.
            self.pending.append(json.dumps(batch, separators=(",", ":")))
            self.events = []
            return self.retry()

    def retry(self) -> bool:
        with self._lock:
            while self.pending:
                try:
                    if self.deliver is None:
                        raise ObservationDeliveryError("Observation delivery is unavailable.")
                    self.deliver(self.case_id, json.loads(self.pending[0]))
                except (ObservationDeliveryError, OSError, TimeoutError):
                    self.delivery_failed = True
                    _LOG.warning("workflow_observations_delivery_failed")
                    return False
                self.pending.popleft()
            self.delivery_failed = False
            return True

    def finish(self, error: BaseException | None) -> bool:
        del error
        try:
            with self._lock:
                if self._finalized:
                    return self._delivered
                if self.case_id is None:
                    return True
                self._finalized = True
                if self._open_stages:
                    self.incomplete = True
                self._delivered = self.flush("complete")
                notify = (
                    self._on_delivery_failed
                    if not self._delivered
                    and self._on_delivery_failed is not None
                    and not self._retry_queued
                    else None
                )
                if notify is not None:
                    self._retry_queued = True
            if notify is not None:
                notify(self)
            return self._delivered
        finally:
            self._clear_current_context()

    def _reset_owner_tokens(self) -> None:
        if self._owner_closed:
            return
        self._owner_closed = True
        try:
            try:
                stage_completion_observer.reset(self._completion_token)
            except ValueError:
                stage_completion_observer.set(None)
        finally:
            try:
                try:
                    stage_observer.reset(self._observer_token)
                except ValueError:
                    stage_observer.set(None)
            finally:
                try:
                    _current.reset(self._current_token)
                except ValueError:
                    _current.set(None)

    def _clear_current_context(self) -> None:
        if _current_task() is self._owner_task and not self._owner_closed:
            self._reset_owner_tokens()
            return
        stage_completion_observer.set(None)
        stage_observer.set(None)
        _current.set(None)

    def close(self) -> None:
        if _current_task() is self._owner_task:
            self._reset_owner_tokens()
            return
        stage_completion_observer.set(None)
        stage_observer.set(None)
        _current.set(None)

    def retry_isolated(self) -> bool:
        """A real repair operation, never a child of another workflow invocation."""
        completion_token = stage_completion_observer.set(None)
        observer_token = stage_observer.set(None)
        current_token = _current.set(None)
        context_token = context.attach(context.Context())
        try:
            links = [Link(self.anchor_context)] if self.anchor_context.is_valid else []
            with trace.get_tracer(
                "agent-blueprints.order-resolution.observations"
            ).start_as_current_span(
                "workflow.observations.retry",
                kind=SpanKind.INTERNAL,
                links=links,
                attributes={"blueprint.workflow.invocation_id": str(self.invocation_id)},
                record_exception=False,
                set_status_on_exception=False,
            ) as span:
                try:
                    delivered = self.retry()
                except BaseException as error:
                    error_type = type(error).__name__
                    span.set_attribute(
                        "error.type",
                        error_type
                        if re.fullmatch(r"[A-Za-z_][A-Za-z0-9_.]{0,127}", error_type)
                        else "Error",
                    )
                    span.set_status(Status(StatusCode.ERROR))
                    raise
                if not delivered:
                    span.set_attribute("error.type", "ObservationDeliveryError")
                    span.set_status(Status(StatusCode.ERROR))
                return delivered
        finally:
            try:
                context.detach(context_token)
            finally:
                try:
                    stage_completion_observer.reset(completion_token)
                finally:
                    try:
                        stage_observer.reset(observer_token)
                    finally:
                        _current.reset(current_token)


def bind_invocation(store: Any, case_id: UUID, conversation_id: str, phase: str) -> None:
    sink = _current.get()
    if sink is not None:
        sink.bind(store, case_id, conversation_id, phase)


def flush_invocation() -> None:
    sink = _current.get()
    if sink is not None:
        sink.flush()


def finish_invocation(error: BaseException | None = None) -> None:
    sink = _current.get()
    if sink is not None:
        sink.finish(error)
