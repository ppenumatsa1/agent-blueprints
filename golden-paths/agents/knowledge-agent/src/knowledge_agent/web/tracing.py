from __future__ import annotations

import atexit
import json
import logging
import re
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass
from threading import Lock

from azure.identity import ManagedIdentityCredential
from django.conf import settings
from opentelemetry.sdk.trace.export import SpanExportResult

from knowledge_agent.preflight import ReadFailure
from knowledge_agent.telemetry import TelemetryHandle, configure_native_tracing

logger = logging.getLogger(__name__)
_handle: TelemetryHandle | None = None
_credential: ManagedIdentityCredential | None = None
_probe_lock = Lock()


def start_native_tracing() -> None:
    global _handle, _credential
    if not settings.TELEMETRY_ENABLED or _handle is not None:
        return
    credential = ManagedIdentityCredential(
        client_id=settings.MANAGED_IDENTITY_CLIENT_ID,
        connection_timeout=10,
        read_timeout=10,
        retry_total=0,
        logging_enable=False,
    )
    handle = None
    try:
        handle = configure_native_tracing(
            enabled=True,
            connection_string=settings.TELEMETRY_CONNECTION_STRING,
            credential=credential,
        )
    finally:
        if handle is None:
            credential.close()
    if handle is None:
        raise RuntimeError("Native telemetry initialization did not complete.")
    _handle, _credential = handle, credential
    atexit.register(stop_native_tracing)


def stop_native_tracing() -> None:
    global _handle, _credential
    handle, credential = _handle, _credential
    _handle, _credential = None, None
    try:
        if handle is not None:
            handle.shutdown()
    finally:
        if credential is not None:
            credential.close()


@dataclass
class NativeReadObservation:
    http_status: int | None = None

    def observe_response(self, response: object) -> None:
        status = getattr(getattr(response, "http_response", None), "status_code", None)
        self.http_status = status if type(status) is int and 100 <= status <= 599 else None


@contextmanager
def native_read_trace() -> Iterator[NativeReadObservation]:
    with _probe_lock:
        handle = _handle
        if handle is None:
            raise ReadFailure(None, "NativeTelemetryNotConfigured")
        # Drain earlier reads before comparing this request's selected native trace.
        if not handle.provider.force_flush(timeout_millis=10000):
            raise ReadFailure(None, "NativeTelemetryDrainIncomplete")
        previous_trace = handle.exporter.last_trace_id
        observation = NativeReadObservation()
        outcome = "failed"
        try:
            yield observation
            outcome = "completed"
        finally:
            flushed = handle.provider.force_flush(timeout_millis=10000)
            exporter = handle.exporter
            trace_id = exporter.last_trace_id
            fresh = (
                isinstance(trace_id, str)
                and re.fullmatch(r"[0-9a-f]{32}", trace_id) is not None
                and int(trace_id, 16) != 0
                and trace_id != previous_trace
            )
            export_completed = fresh and flushed
            result = exporter.last_result
            logger.info(
                "%s",
                json.dumps(
                    {
                        "event": "native_sdk_read_trace",
                        "operation": "agents_get_version",
                        "read_outcome": outcome,
                        "read_http_status": observation.http_status,
                        "trace_id": trace_id if fresh else None,
                        "selected_span_count": exporter.last_span_count if fresh else None,
                        "export_http_status": (
                            exporter.last_http_status if export_completed else None
                        ),
                        "export_result": (
                            result.name.lower()
                            if export_completed and result is not None
                            else "not_observed"
                        ),
                        "provider_flush_completed": flushed,
                        "flush_succeeded": export_completed and result is SpanExportResult.SUCCESS,
                    },
                    separators=(",", ":"),
                ),
            )
