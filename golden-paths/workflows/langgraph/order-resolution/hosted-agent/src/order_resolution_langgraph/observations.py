"""Batch only actual LangGraph node-turn observations for the application."""

import re
from contextlib import contextmanager
from contextvars import ContextVar
from datetime import datetime, timezone
from typing import Any
from uuid import uuid4

from opentelemetry.trace import Span

_STAGES = frozenset({"triage", "policy", "resolution", "hitl"})
current: ContextVar["InvocationObservations | None"] = ContextVar(
    "order_resolution_invocation_observations", default=None
)


class InvocationObservations:
    def __init__(self, case_id: str, conversation_id: str, phase: str):
        if phase not in ("start", "resume"):
            raise ValueError("An observation phase is required.")
        self.case_id = case_id
        self.conversation_id = conversation_id
        self.phase = phase
        self.invocation_id = str(uuid4())
        self.events: list[dict[str, Any]] = []

    @contextmanager
    def activate(self):
        token = current.set(self)
        try:
            yield
        finally:
            current.reset(token)

    def begin(self, stage: str, span: Span) -> str | None:
        if stage not in _STAGES:
            return None
        instance = str(uuid4())
        self._append(instance, stage, "started", span)
        return instance

    def end(
        self, instance: str | None, stage: str, span: Span, error: BaseException | None = None
    ) -> None:
        if instance is not None:
            self._append(instance, stage, "failed" if error is not None else "succeeded", span, error)

    def _append(
        self, instance: str, stage: str, state: str, span: Span,
        error: BaseException | None = None,
    ) -> None:
        if len(self.events) >= 64:
            raise RuntimeError("The workflow observation batch exceeds its bound.")
        item: dict[str, Any] = {
            "kind": "executor",
            "event_id": str(uuid4()),
            "stage_instance_id": instance,
            "invocation_id": self.invocation_id,
            "phase": self.phase,
            "stage": stage,
            "state": state,
            "created_at": datetime.now(timezone.utc).isoformat(),
        }
        span_context = span.get_span_context()
        if span_context.is_valid:
            item["trace_id"] = f"{span_context.trace_id:032x}"
            item["span_id"] = f"{span_context.span_id:016x}"
        if error is not None:
            name = type(error).__name__
            item["error_type"] = name if re.fullmatch(r"[A-Za-z_][A-Za-z0-9_.]{0,127}", name) else "Error"
        self.events.append(item)

    async def deliver(self, services, *, incomplete: bool = False) -> None:
        batch = {
            "schema_version": "workflow-step-batch/2",
            "batch_id": str(uuid4()),
            "conversation_id": self.conversation_id,
            "channel": "foundry-responses",
            "invocation_id": self.invocation_id,
            "phase": self.phase,
            "capture_status": "incomplete" if incomplete else "complete",
            "events": self.events,
        }
        await services.append_observations(self.case_id, batch)
