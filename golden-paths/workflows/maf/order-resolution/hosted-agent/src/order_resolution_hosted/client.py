from __future__ import annotations

import hashlib
import hmac
import json as json_module
import logging
import re
import threading
import time
from dataclasses import dataclass, replace
from enum import Enum
from typing import Any, Callable, Protocol
from urllib.error import HTTPError
from urllib.parse import urlsplit, urlunsplit
from urllib.request import HTTPRedirectHandler, Request, build_opener

from opentelemetry import trace
from opentelemetry.trace import SpanKind, Status, StatusCode
from opentelemetry.trace.propagation.tracecontext import TraceContextTextMapPropagator

from .credentials import application_credential, application_credential_prewarm


FOUNDRY_SCOPE = "https://ai.azure.com/.default"
FRESH_START_OPERATION = "fresh_start"
FRESH_REVIEW_OPERATION = "fresh_review"
_CONVERSATION_LOCK_WAIT_SECONDS = 10.0
_CONVERSATION_LOCK_INTERVAL_SECONDS = 0.5
_CONTINUATION_WAIT_SECONDS = 10.0
_CONTINUATION_POLL_SECONDS = 0.5
_propagator = TraceContextTextMapPropagator()


def DefaultAzureCredential(*args: Any, **kwargs: Any) -> Any:
    if args or kwargs:
        from azure.identity import DefaultAzureCredential as credential_type

        return credential_type(*args, **kwargs)
    return application_credential()


class OperationStatus(str, Enum):
    PENDING = "pending"
    ACKNOWLEDGED = "acknowledged"
    FAILED = "failed"
    REJECTED = "rejected"
    UNKNOWN = "unknown"


@dataclass(frozen=True)
class OperationRecord:
    operation_id: str
    request_digest: str
    status: OperationStatus
    remote_id: str | None = None


@dataclass(frozen=True)
class OperationClaim:
    record: OperationRecord
    acquired: bool


class OperationJournal(Protocol):
    def claim(self, operation_id: str, request_digest: str) -> OperationClaim: ...

    def update(self, record: OperationRecord) -> OperationRecord: ...

    def get(self, operation_id: str) -> OperationRecord | None: ...


class MemoryOperationJournal:
    """Test/local journal; production callers must supply durable application storage."""

    def __init__(self) -> None:
        self._records: dict[str, OperationRecord] = {}
        self._lock = threading.RLock()

    def claim(self, operation_id: str, request_digest: str) -> OperationClaim:
        with self._lock:
            existing = self._records.get(operation_id)
            if existing is not None:
                if existing.request_digest != request_digest:
                    raise ValueError("The operation ID is bound to different request content.")
                return OperationClaim(existing, acquired=False)
            record = OperationRecord(operation_id, request_digest, OperationStatus.PENDING)
            self._records[operation_id] = record
            return OperationClaim(record, acquired=True)

    def update(self, record: OperationRecord) -> OperationRecord:
        with self._lock:
            existing = self._records.get(record.operation_id)
            if existing is None or existing.request_digest != record.request_digest:
                raise ValueError("The operation claim is missing or conflicts.")
            if (
                existing.status is OperationStatus.FAILED
                and record.status is OperationStatus.UNKNOWN
            ):
                return existing
            if existing.status in (OperationStatus.ACKNOWLEDGED, OperationStatus.FAILED):
                if record.status is existing.status and existing.remote_id == record.remote_id:
                    return existing
                raise ValueError("A recorded response cannot change outcome.")
            self._records[record.operation_id] = record
            return record

    def get(self, operation_id: str) -> OperationRecord | None:
        with self._lock:
            return self._records.get(operation_id)


class AmbiguousCreate(RuntimeError):
    """The POST may have applied; callers must reconcile and must not replay it."""


class HostedResponseFailed(RuntimeError):
    def __init__(self) -> None:
        super().__init__("Foundry returned a failed response; do not retry the create.")


class HostedRequestRejected(RuntimeError):
    def __init__(self, status_code: int) -> None:
        if status_code not in (401, 403):
            raise ValueError("Unsupported hosted authentication status.")
        self.status_code = status_code
        super().__init__(f"The hosted service rejected the request with HTTP {status_code}.")


class HostedPreviouslyRejected(RuntimeError):
    def __init__(self) -> None:
        super().__init__("The operation was previously rejected.")


class HostedContinuationUnavailable(RuntimeError):
    def __init__(self) -> None:
        super().__init__(
            "The exact pending hosted workflow reply is unavailable; no continuation was submitted."
        )


class AuthorizationProvider(Protocol):
    """Supply transport authorization without changing the workflow's user scope."""

    def authorization_header(self) -> str: ...

    def prewarm(self) -> None: ...


class TokenProvider:
    def __init__(self, credential: Any | None = None) -> None:
        self._credential = credential or DefaultAzureCredential()

    def authorization_header(self) -> str:
        token = self._credential.get_token(FOUNDRY_SCOPE)
        return f"Bearer {token.token}"

    def prewarm(self) -> None:
        with application_credential_prewarm("foundry"):
            self._credential.get_token(FOUNDRY_SCOPE)


class _JsonResponse:
    def __init__(self, status_code: int, body: bytes) -> None:
        self.status_code = status_code
        self._body = body

    def json(self) -> Any:
        return json_module.loads(self._body.decode("utf-8"))

    def raise_for_status(self) -> None:
        raise RuntimeError(f"Responses request failed with HTTP {self.status_code}.")


def _is_in_progress_conversation_lock(response: Any) -> bool:
    if response.status_code != 409:
        return False
    try:
        body = response.json()
    except (TypeError, ValueError):
        return False
    error = body.get("error") if isinstance(body, dict) else None
    return (
        isinstance(error, dict)
        and error.get("type") == "conflict"
        and error.get("code") == "conversation_locked"
        and error.get("message") == "Conversation is locked \u2014 task is in_progress"
    )


class _RejectRedirects(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        raise RuntimeError("Responses redirects are not permitted.")


def _post_json(
    endpoint: str,
    *,
    headers: dict[str, str],
    json: dict[str, Any],
    timeout: float,
) -> _JsonResponse:
    request = Request(
        endpoint,
        data=json_module.dumps(
            json,
            ensure_ascii=False,
            separators=(",", ":"),
            allow_nan=False,
        ).encode("utf-8"),
        headers=headers,
        method="POST",
    )
    try:
        with build_opener(_RejectRedirects()).open(request, timeout=timeout) as response:
            return _JsonResponse(response.status, response.read())
    except HTTPError as error:
        try:
            if 300 <= error.code < 400:
                raise RuntimeError("Responses redirects are not permitted.") from None
            return _JsonResponse(error.code, error.read())
        finally:
            error.close()


def _get_json(
    endpoint: str,
    *,
    headers: dict[str, str],
    timeout: float,
) -> _JsonResponse:
    request = Request(endpoint, headers=headers, method="GET")
    try:
        with build_opener(_RejectRedirects()).open(request, timeout=timeout) as response:
            body = response.read(65_537)
            if len(body) > 65_536:
                raise ValueError("The Responses retrieval exceeded its size limit.")
            return _JsonResponse(response.status, body)
    except HTTPError as error:
        try:
            if 300 <= error.code < 400:
                raise RuntimeError("Responses redirects are not permitted.") from None
            return _JsonResponse(error.code, b"")
        finally:
            error.close()


@dataclass(frozen=True)
class ConversationBinding:
    conversation_id: str

    def __post_init__(self) -> None:
        if (
            not isinstance(self.conversation_id, str)
            or not self.conversation_id.strip()
            or len(self.conversation_id) > 256
        ):
            raise ValueError("A server-selected conversation binding is required.")


class ResponsesClient:
    """Issue at-most-once-biased Responses creates with explicit reconciliation."""

    def __init__(
        self,
        endpoint: str,
        journal: OperationJournal,
        *,
        conversation_endpoint: str | None = None,
        token_provider: AuthorizationProvider | None = None,
        conversation_token_provider: AuthorizationProvider | None = None,
        timeout_seconds: float = 60,
        post: Callable[..., Any] | None = None,
        get: Callable[..., Any] | None = None,
    ) -> None:
        self._endpoint = self._validated_endpoint(endpoint, "Responses")
        self._conversation_endpoint = (
            self._validated_endpoint(conversation_endpoint, "Conversation")
            if conversation_endpoint
            else None
        )
        if timeout_seconds <= 0:
            raise ValueError("The timeout must be positive.")
        self._journal = journal
        self._token_provider = token_provider if token_provider is not None else TokenProvider()
        self._conversation_token_provider = (
            conversation_token_provider
            if conversation_token_provider is not None
            else self._token_provider
        )
        self._timeout_seconds = timeout_seconds
        self._post = post or _post_json
        self._get = get or _get_json

    def prewarm(self) -> None:
        self._token_provider.prewarm()
        if self._conversation_token_provider is not self._token_provider:
            self._conversation_token_provider.prewarm()

    @staticmethod
    def _validated_endpoint(endpoint: str, label: str) -> str:
        value = endpoint.rstrip("/")
        parsed = urlsplit(value)
        if (
            not parsed.hostname
            or parsed.username is not None
            or parsed.password is not None
            or (
                parsed.scheme != "https"
                and not (
                    parsed.scheme == "http" and parsed.hostname in {"localhost", "127.0.0.1", "::1"}
                )
            )
        ):
            raise ValueError(f"The {label} endpoint must use HTTPS or loopback HTTP.")
        return value

    @staticmethod
    def _digest(endpoint: str, payload: dict[str, Any]) -> str:
        encoded = json_module.dumps(
            {"endpoint": endpoint, "payload": payload},
            sort_keys=True,
            separators=(",", ":"),
            ensure_ascii=False,
            allow_nan=False,
        ).encode("utf-8")
        return hashlib.sha256(encoded).hexdigest()

    def _post_once(
        self,
        endpoint: str,
        operation_id: str,
        payload: dict[str, Any],
        *,
        response_create: bool,
        retry_conversation_lock: bool = False,
        identity_payload: dict[str, Any] | None = None,
        authorization_header: Callable[[], str] | None = None,
        require_completed: bool = False,
    ) -> str:
        if not isinstance(operation_id, str) or not operation_id.strip() or len(operation_id) > 256:
            raise ValueError("A bounded operation ID is required.")
        digest = self._digest(
            endpoint, identity_payload if identity_payload is not None else payload
        )
        authorization = None
        if self._journal.get(operation_id) is None:
            authorization = (authorization_header or self._token_provider.authorization_header)()
        claim = self._journal.claim(operation_id, digest)
        record = claim.record
        if record.status is OperationStatus.ACKNOWLEDGED:
            return record.remote_id or ""
        if record.status is OperationStatus.FAILED:
            raise HostedResponseFailed()
        if record.status is OperationStatus.UNKNOWN:
            raise AmbiguousCreate("The operation is unknown and cannot be replayed.")
        if record.status is OperationStatus.REJECTED:
            raise HostedPreviouslyRejected()
        if not claim.acquired:
            observed = self._journal.update(replace(record, status=OperationStatus.UNKNOWN))
            if observed.status is OperationStatus.FAILED:
                raise HostedResponseFailed()
            raise AmbiguousCreate(
                "The pending operation has no active owner proof and cannot be replayed."
            )
        if authorization is None:
            raise RuntimeError("The operation journal returned an inconsistent active claim.")
        headers = {
            "Authorization": authorization,
            "Content-Type": "application/json",
        }
        try:
            with trace.get_tracer("agent-blueprints.order-resolution.client").start_as_current_span(
                "foundry.invoke" if response_create else "foundry.conversation.create",
                kind=SpanKind.CLIENT,
                record_exception=False,
                set_status_on_exception=False,
            ) as span:
                _propagator.inject(headers)
                try:
                    response = self._post(
                        endpoint,
                        headers=headers,
                        json=payload,
                        timeout=self._timeout_seconds,
                    )
                    # The pinned hosted server rejects this lock conflict before invoking the handler.
                    if retry_conversation_lock and _is_in_progress_conversation_lock(response):
                        deadline = time.monotonic() + min(
                            _CONVERSATION_LOCK_WAIT_SECONDS, self._timeout_seconds
                        )
                        while _is_in_progress_conversation_lock(response):
                            remaining = deadline - time.monotonic()
                            if remaining <= _CONVERSATION_LOCK_INTERVAL_SECONDS:
                                break
                            time.sleep(_CONVERSATION_LOCK_INTERVAL_SECONDS)
                            remaining = deadline - time.monotonic()
                            if remaining <= 0:
                                break
                            response = self._post(
                                endpoint,
                                headers=headers,
                                json=payload,
                                timeout=min(self._timeout_seconds, remaining),
                            )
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
                span.set_attribute("http.response.status_code", response.status_code)
                if response.status_code >= 300:
                    span.set_attribute("error.type", str(response.status_code))
                    span.set_status(Status(StatusCode.ERROR))
        except Exception:
            self._journal.update(replace(record, status=OperationStatus.UNKNOWN))
            raise AmbiguousCreate("The create acknowledgment was lost; do not retry.") from None
        if 300 <= response.status_code < 400 or response.status_code >= 500:
            self._journal.update(replace(record, status=OperationStatus.UNKNOWN))
            raise AmbiguousCreate("The service response is ambiguous; do not retry the create.")
        if response.status_code >= 400:
            self._journal.update(replace(record, status=OperationStatus.REJECTED))
            if response.status_code in (401, 403):
                raise HostedRequestRejected(response.status_code)
            response.raise_for_status()
        malformed = object()
        try:
            body = response.json()
        except Exception:
            body = malformed
        if body is malformed:
            self._journal.update(replace(record, status=OperationStatus.UNKNOWN))
            raise AmbiguousCreate(
                "The successful response acknowledgment was malformed; do not retry."
            )
        remote_id = body.get("id") if isinstance(body, dict) else None
        if not isinstance(remote_id, str) or not remote_id:
            self._journal.update(replace(record, status=OperationStatus.UNKNOWN))
            raise AmbiguousCreate("The successful response did not contain an authoritative ID.")
        if response_create and isinstance(body, dict) and body.get("status") == "failed":
            self._journal.update(
                replace(record, status=OperationStatus.FAILED, remote_id=remote_id)
            )
            raise HostedResponseFailed()
        if require_completed and (
            body.get("status") != "completed" or body.get("error") is not None
        ):
            self._journal.update(replace(record, status=OperationStatus.UNKNOWN))
            raise AmbiguousCreate("The synchronous response outcome is unknown; do not replay.")
        self._journal.update(
            replace(
                record,
                status=OperationStatus.ACKNOWLEDGED,
                remote_id=remote_id,
            )
        )
        return remote_id

    def create_conversation(
        self,
        *,
        operation_id: str,
    ) -> ConversationBinding:
        if self._conversation_endpoint is None:
            raise ValueError("An explicit conversation endpoint is required.")
        conversation_id = self._post_once(
            self._conversation_endpoint,
            operation_id,
            {"metadata": {"operation_id": operation_id}},
            response_create=False,
            authorization_header=self._conversation_token_provider.authorization_header,
        )
        return ConversationBinding(conversation_id)

    def start(
        self,
        *,
        operation_id: str,
        binding: ConversationBinding,
        case_id: str,
    ) -> str:
        return self._post_once(
            self._endpoint,
            operation_id,
            self._start_payload(operation_id, binding, case_id),
            response_create=True,
        )

    def start_delegated(
        self,
        *,
        operation_id: str,
        binding: ConversationBinding,
        case_id: str,
        authorization_header: Callable[[], str],
    ) -> str:
        return self._post_once(
            self._endpoint,
            operation_id,
            {
                "background": False,
                "input": json_module.dumps(
                    {"case_id": case_id, "conversation_id": binding.conversation_id},
                    separators=(",", ":"),
                ),
                "metadata": {"operation": FRESH_START_OPERATION, "operation_id": operation_id},
                "store": True,
            },
            response_create=True,
            authorization_header=authorization_header,
            require_completed=True,
        )

    @staticmethod
    def _start_payload(
        operation_id: str, binding: ConversationBinding, case_id: str
    ) -> dict[str, Any]:
        return {
            "background": True,
            "conversation": {"id": binding.conversation_id},
            "input": json_module.dumps({"case_id": case_id}, separators=(",", ":")),
            "metadata": {"operation_id": operation_id},
            "store": True,
        }

    def completed_policy_failure(
        self,
        *,
        operation_id: str,
        binding: ConversationBinding,
        case_id: str,
        failure_code: str,
    ) -> str | None:
        """Verify a completed graph response, not the durability of its terminal checkpoint."""
        from azure.core.exceptions import AzureError

        record = self._journal.get(operation_id)
        expected_digest = self._digest(
            self._endpoint, self._start_payload(operation_id, binding, case_id)
        )
        if (
            operation_id != f"case:{case_id}:start"
            or record is None
            or record.status is not OperationStatus.ACKNOWLEDGED
            or not hmac.compare_digest(record.request_digest, expected_digest)
            or not isinstance(record.remote_id, str)
            or re.fullmatch(r"[A-Za-z0-9_-]{1,256}", record.remote_id) is None
        ):
            return None
        parsed = urlsplit(self._endpoint)
        if parsed.fragment or not parsed.path.rstrip("/").endswith("/responses"):
            return None
        endpoint = urlunsplit(
            (
                parsed.scheme,
                parsed.netloc,
                f"{parsed.path.rstrip('/')}/{record.remote_id}",
                parsed.query,
                "",
            )
        )
        try:
            response = self._get(
                endpoint,
                headers={
                    "Authorization": self._token_provider.authorization_header(),
                    "Accept": "application/json",
                },
                timeout=self._timeout_seconds,
            )
            if response.status_code != 200:
                return None
            body = response.json()
        except (AzureError, OSError, RuntimeError, TypeError, ValueError):
            logging.getLogger(__name__).warning("Hosted response completion is unavailable.")
            return None
        expected = {"case_id": case_id, "decision": "failed", "failure_code": failure_code}
        if not isinstance(body, dict) or (
            body.get("id") != record.remote_id
            or body.get("status") != "completed"
            or body.get("error") is not None
            or body.get("conversation") != {"id": binding.conversation_id}
            or not isinstance(body.get("metadata"), dict)
            or body["metadata"].get("operation_id") != operation_id
        ):
            return None
        output = body.get("output")
        if (
            not isinstance(output, list)
            or len(output) != 1
            or not isinstance(output[0], dict)
            or output[0].get("type") != "structured_outputs"
            or output[0].get("output") != expected
        ):
            return None
        return record.remote_id

    def _pending_wire_call_id(self, binding: ConversationBinding, case_id: Any) -> str:
        """Resolve the SDK's wire alias from the exact acknowledged start response."""
        from azure.core.exceptions import AzureError

        if not isinstance(case_id, str) or not case_id or len(case_id) > 256:
            raise HostedContinuationUnavailable()
        operation_id = f"case:{case_id}:start"
        record = self._journal.get(operation_id)
        expected_digest = self._digest(
            self._endpoint, self._start_payload(operation_id, binding, case_id)
        )
        parsed = urlsplit(self._endpoint)
        if (
            record is None
            or record.status is not OperationStatus.ACKNOWLEDGED
            or not hmac.compare_digest(record.request_digest, expected_digest)
            or not isinstance(record.remote_id, str)
            or re.fullmatch(r"[A-Za-z0-9_-]{1,256}", record.remote_id) is None
            or parsed.fragment
            or not parsed.path.rstrip("/").endswith("/responses")
        ):
            raise HostedContinuationUnavailable()
        endpoint = urlunsplit(
            (
                parsed.scheme,
                parsed.netloc,
                f"{parsed.path.rstrip('/')}/{record.remote_id}",
                parsed.query,
                "",
            )
        )
        deadline = time.monotonic() + min(_CONTINUATION_WAIT_SECONDS, self._timeout_seconds)
        while True:
            try:
                response = self._get(
                    endpoint,
                    headers={
                        "Authorization": self._token_provider.authorization_header(),
                        "Accept": "application/json",
                    },
                    timeout=min(self._timeout_seconds, max(0.001, deadline - time.monotonic())),
                )
                body = response.json() if response.status_code == 200 else None
            except (AzureError, OSError, RuntimeError, TypeError, ValueError):
                raise HostedContinuationUnavailable() from None
            if not isinstance(body, dict) or (
                body.get("id") != record.remote_id
                or body.get("conversation") != {"id": binding.conversation_id}
                or not isinstance(body.get("metadata"), dict)
                or body["metadata"].get("operation_id") != operation_id
            ):
                raise HostedContinuationUnavailable()
            status = body.get("status")
            if status not in ("queued", "in_progress"):
                break
            remaining = deadline - time.monotonic()
            if remaining <= _CONTINUATION_POLL_SECONDS:
                raise HostedContinuationUnavailable()
            time.sleep(_CONTINUATION_POLL_SECONDS)
        if status == "failed":
            raise HostedResponseFailed()
        if status != "completed" or body.get("error") is not None:
            raise HostedContinuationUnavailable()
        output = body.get("output")
        if not isinstance(output, list) or any(not isinstance(item, dict) for item in output):
            raise HostedContinuationUnavailable()
        requests = [
            item
            for item in output
            if item.get("type") == "function_call" and item.get("name") == "request_info"
        ]
        if len(requests) != 1:
            raise HostedContinuationUnavailable()
        pending = requests[0]
        call_id = pending.get("call_id")
        try:
            arguments = json_module.loads(pending["arguments"])
        except (KeyError, TypeError, ValueError):
            raise HostedContinuationUnavailable() from None
        if (
            not isinstance(call_id, str)
            or re.fullmatch(r"[A-Za-z0-9_-]{1,256}", call_id) is None
            or not isinstance(arguments, dict)
            or set(arguments) != {"request_id", "request"}
            or arguments["request_id"] != call_id
            or not isinstance(arguments["request"], dict)
            or set(arguments["request"]) - {"case_id", "conversation_id", "trace_link"}
            or arguments["request"].get("case_id") != case_id
            or arguments["request"].get("conversation_id") != binding.conversation_id
        ):
            raise HostedContinuationUnavailable()
        return call_id

    def resume(
        self,
        *,
        operation_id: str,
        binding: ConversationBinding,
        request_id: str,
        decision: dict[str, Any],
    ) -> str:
        if (
            decision.get("conversation_id") != binding.conversation_id
            or decision.get("channel") != "foundry-responses"
            or decision.get("handle") != request_id
        ):
            raise PermissionError("The structured decision does not match the client binding.")
        payload = {
            "background": True,
            "conversation": {"id": binding.conversation_id},
            "input": [
                {
                    "type": "function_call_output",
                    "call_id": request_id,
                    "output": json_module.dumps(
                        decision,
                        sort_keys=True,
                        separators=(",", ":"),
                        ensure_ascii=False,
                        allow_nan=False,
                    ),
                }
            ],
            "metadata": {"operation_id": operation_id},
            "store": True,
        }
        wire_payload = payload
        if self._journal.get(operation_id) is None:
            # Native hosting projects a separate call ID. Keep the durable operation
            # identity bound to the business handle, including for pre-fix acknowledgments.
            wire_call_id = self._pending_wire_call_id(binding, decision.get("case_id"))
            wire_payload = {
                **payload,
                "input": [{**payload["input"][0], "call_id": wire_call_id}],
            }
        return self._post_once(
            self._endpoint,
            operation_id,
            wire_payload,
            response_create=True,
            retry_conversation_lock=True,
            identity_payload=payload,
        )

    def review(
        self,
        *,
        operation_id: str,
        decision: dict[str, Any],
        authorization_header: Callable[[], str],
    ) -> str:
        return self._post_once(
            self._endpoint,
            operation_id,
            {
                "background": False,
                "input": json_module.dumps(decision, separators=(",", ":"), allow_nan=False),
                "metadata": {"operation": FRESH_REVIEW_OPERATION, "operation_id": operation_id},
                "store": False,
            },
            response_create=True,
            authorization_header=authorization_header,
            require_completed=True,
        )

    def reconcile_acknowledgment(
        self,
        operation_id: str,
        authoritative_remote_ids: list[str],
    ) -> OperationRecord:
        record = self._journal.get(operation_id)
        if record is None:
            raise ValueError("The operation was not claimed.")
        if record.status is OperationStatus.FAILED:
            return record
        candidates = sorted({value for value in authoritative_remote_ids if value})
        if len(candidates) != 1:
            return record
        return self._journal.update(
            replace(
                record,
                status=OperationStatus.ACKNOWLEDGED,
                remote_id=candidates[0],
            )
        )
