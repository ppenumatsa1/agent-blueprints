from __future__ import annotations

import hashlib
import json
import os
import threading
from dataclasses import asdict, is_dataclass
from datetime import datetime
from enum import Enum
from typing import TYPE_CHECKING, Any, Callable, Literal
from urllib.parse import urlsplit
from uuid import UUID

import httpx

from .application import CallerContext
from .credentials import application_credential, application_credential_prewarm

if TYPE_CHECKING:
    from agent_framework import WorkflowCheckpoint
    from app.order_resolution.workflow import OrderResolutionDecision


BindingKind = Literal["owner", "reviewer", "approver", "decision"]
Outcome = Literal["automatic", "approved", "rejected"]


class AmbiguousBusinessOperation(RuntimeError):
    """The API write may have applied and must not be replayed automatically."""


class ApiTokenProvider:
    def __init__(self, scope: str, credential: Any | None = None) -> None:
        if (
            not isinstance(scope, str)
            or not scope.startswith("api://")
            or not scope.endswith("/.default")
            or any(character.isspace() for character in scope)
            or len(scope) > 512
        ):
            raise ValueError("The internal API scope must use api://.../.default.")
        self._scope = scope
        self._credential = credential or application_credential()

    def authorization_header(self) -> str:
        token = self._credential.get_token(self._scope)
        return f"Bearer {token.token}"

    def prewarm(self) -> None:
        with application_credential_prewarm("internal-api"):
            self._credential.get_token(self._scope)


def _encoded(value: Any) -> Any:
    if is_dataclass(value):
        return _encoded(asdict(value))
    if isinstance(value, dict):
        return {str(key): _encoded(item) for key, item in value.items()}
    if isinstance(value, (list, tuple, set, frozenset)):
        return [_encoded(item) for item in value]
    if isinstance(value, datetime):
        return value.isoformat()
    if isinstance(value, UUID):
        return str(value)
    if isinstance(value, Enum):
        return value.value
    return value


def _datetime(value: Any) -> datetime | None:
    if value is None:
        return None
    if not isinstance(value, str):
        raise TypeError("The API datetime is invalid.")
    return datetime.fromisoformat(value.replace("Z", "+00:00"))


def _exact(value: Any, keys: set[str], label: str) -> dict[str, Any]:
    if not isinstance(value, dict) or set(value) != keys:
        raise TypeError(f"The internal API {label} contract drifted.")
    return value


class HttpHostedBusinessStore:
    """Authenticated internal API adapter for hosted business and identity state."""

    _CASE_KEYS = {
        "id",
        "tenant_id",
        "owner_id",
        "reviewer_id",
        "approval_mode",
        "approval_policy_version",
        "payload",
        "status",
        "decision",
        "request_id",
        "execution_complete",
        "failure_code",
    }
    _PROPOSAL_KEYS = {
        "case_id",
        "proposal_version",
        "tenant_id",
        "owner_id",
        "reviewer_id",
        "approval_mode",
        "approval_policy_version",
        "input_digest",
        "policy_evidence_digest",
        "policy_version",
        "action",
        "destination_id",
        "approval_required",
        "reason_codes",
        "decision_handle_digest",
        "decision_expires_at",
        "decision_channel",
    }
    _DECISION_KEYS = {
        "case_id",
        "proposal_version",
        "action",
        "destination_id",
        "decision",
        "actor_id",
        "tenant_id",
        "scope",
        "channel",
        "decided_at",
    }
    _PRINCIPAL_KEYS = {"tenant_id", "subject", "scopes", "roles"}

    def __init__(
        self,
        endpoint: str,
        token_provider: ApiTokenProvider,
        *,
        timeout_seconds: float = 30,
        request: Callable[..., Any] | None = None,
    ) -> None:
        value = endpoint.rstrip("/")
        parsed = urlsplit(value)
        if (
            not parsed.hostname
            or parsed.username is not None
            or parsed.password is not None
            or parsed.query
            or parsed.fragment
            or (
                parsed.scheme != "https"
                and not (
                    parsed.scheme == "http" and parsed.hostname in {"localhost", "127.0.0.1", "::1"}
                )
            )
        ):
            raise ValueError("The internal API endpoint must use HTTPS or loopback HTTP.")
        if timeout_seconds <= 0:
            raise ValueError("The internal API timeout must be positive.")
        self._endpoint = value
        self._token_provider = token_provider
        self._timeout_seconds = timeout_seconds
        self._request = request or httpx.request
        self._unknown_operations: set[str] = set()
        self._lock = threading.RLock()

    def prewarm(self) -> None:
        self._token_provider.prewarm()

    def append_observations(self, case_id: UUID, batch: dict[str, Any]) -> None:
        from azure.core.exceptions import AzureError

        from .observations import ObservationDeliveryError

        try:
            receipt = self._request_json("POST", f"/cases/{case_id}/observations", payload=batch)
        except (AzureError, RuntimeError, httpx.HTTPError, OSError, TimeoutError):
            raise ObservationDeliveryError("Observation append failed.") from None
        if (
            set(receipt) != {"schema_version", "batch_id", "accepted"}
            or receipt["schema_version"] != "workflow-step-receipt/1"
            or receipt["batch_id"] != batch["batch_id"]
            or type(receipt["accepted"]) is not int
            or receipt["accepted"] != len(batch["events"])
        ):
            raise ObservationDeliveryError("Observation receipt is invalid.")

    @classmethod
    def from_environment(cls) -> "HttpHostedBusinessStore":
        endpoint = os.environ.get("ORDER_RESOLUTION_API_ENDPOINT", "").strip()
        scope = os.environ.get("ORDER_RESOLUTION_API_SCOPE", "").strip()
        try:
            timeout = float(os.environ.get("ORDER_RESOLUTION_API_TIMEOUT_SECONDS", "30"))
        except ValueError as exc:
            raise ValueError("ORDER_RESOLUTION_API_TIMEOUT_SECONDS must be numeric.") from exc
        return cls(endpoint, ApiTokenProvider(scope), timeout_seconds=timeout)

    @staticmethod
    def _platform_correlation(caller: CallerContext) -> dict[str, str]:
        return {
            "platform_user_id": caller.user_id,
            "platform_session_id": caller.session_id,
            "platform_call_id": caller.call_id,
        }

    @staticmethod
    def _binding_operation(label: str, case_id: UUID, *values: str) -> str:
        digest = hashlib.sha256(
            json.dumps(values, separators=(",", ":"), ensure_ascii=False).encode("utf-8")
        ).hexdigest()[:32]
        return f"case:{case_id}:{label}:{digest}"

    def _mark_unknown(self, operation_id: str) -> None:
        with self._lock:
            self._unknown_operations.add(operation_id)

    def _request_json(
        self,
        method: str,
        path: str,
        *,
        payload: dict[str, Any],
        operation_id: str | None = None,
    ) -> dict[str, Any]:
        if operation_id is not None:
            if not operation_id or len(operation_id) > 256:
                raise ValueError("A bounded internal operation ID is required.")
            with self._lock:
                if operation_id in self._unknown_operations:
                    raise AmbiguousBusinessOperation(
                        "The internal API operation is unknown and cannot be replayed."
                    )
        headers = {
            "Authorization": self._token_provider.authorization_header(),
            "Accept": "application/json",
            "Content-Type": "application/json",
        }
        if operation_id is not None:
            headers["Idempotency-Key"] = operation_id
        try:
            response = self._request(
                method,
                f"{self._endpoint}{path}",
                headers=headers,
                json=_encoded(payload),
                timeout=self._timeout_seconds,
            )
        except (httpx.HTTPError, TimeoutError, OSError):
            if operation_id is not None:
                self._mark_unknown(operation_id)
                raise AmbiguousBusinessOperation(
                    "The internal API acknowledgment was lost; do not retry automatically."
                ) from None
            raise RuntimeError("The internal API read failed.") from None
        if response.status_code >= 500 or response.status_code in {408, 425, 429}:
            if operation_id is not None:
                self._mark_unknown(operation_id)
                raise AmbiguousBusinessOperation(
                    "The internal API write outcome is unknown; do not retry automatically."
                )
            raise RuntimeError("The internal API read failed.")
        if response.status_code < 200 or response.status_code >= 300:
            if response.status_code < 400 and operation_id is not None:
                self._mark_unknown(operation_id)
                raise AmbiguousBusinessOperation(
                    "The internal API write did not return an authoritative acknowledgment."
                )
            try:
                response.raise_for_status()
            except httpx.HTTPStatusError as error:
                raise httpx.HTTPStatusError(
                    f"The internal API returned HTTP {response.status_code}.",
                    request=error.request,
                    response=error.response,
                ) from None
        try:
            body = response.json()
        except (TypeError, ValueError):
            if operation_id is not None:
                self._mark_unknown(operation_id)
                raise AmbiguousBusinessOperation(
                    "The internal API write acknowledgment was malformed."
                ) from None
            raise RuntimeError("The internal API read response was malformed.") from None
        if not isinstance(body, dict):
            if operation_id is not None:
                self._mark_unknown(operation_id)
                raise AmbiguousBusinessOperation(
                    "The internal API write acknowledgment was malformed."
                )
            raise RuntimeError("The internal API read response was malformed.")
        return body

    def for_binding(
        self,
        caller: CallerContext,
        conversation_id: str,
        binding_kind: BindingKind,
    ) -> "_BoundBusinessStore":
        return _BoundBusinessStore(self, caller, conversation_id, binding_kind)

    def for_review(
        self, caller: CallerContext, decision: OrderResolutionDecision
    ) -> ReviewExecutionStore:
        return ReviewExecutionStore(self, caller, decision)

    def tool_request(self, case_id, caller, conversation_id, operation, **values):
        return self._request_json(
            "POST",
            f"/cases/{case_id}/tools/{operation}",
            payload={
                **self._platform_correlation(caller),
                "conversation_id": conversation_id,
                "channel": "foundry-responses",
                **values,
            },
        )

    def tool_mcp_endpoint(self):
        parsed = urlsplit(self._endpoint)
        return f"{parsed.scheme}://{parsed.netloc}/api/order-tools/"

    def tool_authorization_header(self):
        return self._token_provider.authorization_header()

    def _principal(self, body: dict[str, Any]) -> Any:
        from app.domain.models import Principal

        value = _exact(body, self._PRINCIPAL_KEYS, "principal")
        if any(
            not isinstance(value[key], str) or not value[key].strip() or len(value[key]) > 256
            for key in ("tenant_id", "subject")
        ) or any(
            not isinstance(value[key], list)
            or any(not isinstance(item, str) or not item.strip() for item in value[key])
            for key in ("scopes", "roles")
        ):
            raise TypeError("The internal API principal contract is invalid.")
        return Principal(
            tenant_id=value["tenant_id"],
            subject=value["subject"],
            scopes=frozenset(value["scopes"]),
            roles=frozenset(value["roles"]),
        )

    def resolve_start_principal(
        self,
        *,
        case_id: UUID,
        caller: CallerContext,
        conversation_id: str,
    ) -> Any:
        operation_id = self._binding_operation(
            "verify-start-binding",
            case_id,
            conversation_id,
        )
        return self._principal(
            self._request_json(
                "POST",
                f"/cases/{case_id}/bindings/start",
                payload={
                    **self._platform_correlation(caller),
                    "conversation_id": conversation_id,
                    "channel": "foundry-responses",
                },
                operation_id=operation_id,
            )
        )

    def authorize_resume(
        self,
        *,
        case_id: UUID,
        caller: CallerContext,
        conversation_id: str,
        channel: str,
    ) -> Any:
        operation_id = self._binding_operation(
            "verify-resume-binding",
            case_id,
            conversation_id,
            channel,
        )
        return self._principal(
            self._request_json(
                "POST",
                f"/cases/{case_id}/bindings/resume",
                payload={
                    **self._platform_correlation(caller),
                    "conversation_id": conversation_id,
                    "channel": channel,
                },
                operation_id=operation_id,
            )
        )

    def _case(self, body: dict[str, Any]) -> Any:
        from app.domain.models import Case
        from .application import _validate_approval_policy

        value = _exact(body, self._CASE_KEYS, "case")
        _validate_approval_policy(value)
        return Case(
            id=UUID(value["id"]),
            tenant_id=value["tenant_id"],
            owner_id=value["owner_id"],
            reviewer_id=value["reviewer_id"],
            approval_mode=value["approval_mode"],
            approval_policy_version=value["approval_policy_version"],
            payload=value["payload"],
            status=value["status"],
            decision=value["decision"],
            request_id=value["request_id"],
            checkpoint_id=None,
            terminal_checkpoint_id=None,
            execution_complete=value["execution_complete"],
            failure_code=value["failure_code"],
        )

    def _proposal(self, body: dict[str, Any]) -> Any:
        from app.order_resolution.durability import Proposal
        from .application import _validate_approval_policy

        value = _exact(body, self._PROPOSAL_KEYS, "proposal")
        _validate_approval_policy(value)
        return Proposal(
            **(
                value
                | {
                    "reason_codes": tuple(value["reason_codes"]),
                    "decision_expires_at": _datetime(value["decision_expires_at"]),
                }
            )
        )

    def _decision(self, body: dict[str, Any]) -> Any:
        from app.order_resolution.durability import Decision, DecisionRecord

        value = _exact(body, self._DECISION_KEYS, "decision")
        return DecisionRecord(
            **(
                value
                | {
                    "decision": Decision(value["decision"]),
                    "decided_at": _datetime(value["decided_at"]),
                }
            )
        )


class ReviewExecutionStore:
    """Callbacks for the exact decision and invocation that claimed the checkpoint."""

    def __init__(
        self,
        api: HttpHostedBusinessStore,
        caller: CallerContext,
        decision: OrderResolutionDecision,
    ) -> None:
        self._api = api
        self._decision = decision
        self._body = {
            **api._platform_correlation(caller),
            **decision.model_dump(mode="json", exclude={"case_id", "session_id"}),
        }

    def _request(self, step: str, *, operation_id: str | None = None) -> dict[str, Any]:
        return self._api._request_json(
            "POST",
            f"/cases/{self._decision.case_id}/review/{step}",
            payload=self._body,
            operation_id=operation_id,
        )

    def _operation_id(self, step: str) -> str:
        return f"case:{self._decision.case_id}:review:{self._decision.proposal_version}:{step}"

    def claim_checkpoint(self) -> WorkflowCheckpoint:
        from agent_framework import WorkflowCheckpointException

        from app.order_resolution.checkpoint_codec import (
            MAX_CHECKPOINT_BYTES,
            decode_checkpoint,
            waiting_approval,
        )

        operation_id = self._operation_id("claim")
        result = self._request("claim", operation_id=operation_id)
        try:
            receipt = _exact(result, {"checkpoint_id", "checkpoint"}, "review claim")
            payload = receipt["checkpoint"]
            if not isinstance(payload, str) or len(payload.encode("utf-8")) > MAX_CHECKPOINT_BYTES:
                raise ValueError("Invalid checkpoint size.")
            checkpoint = decode_checkpoint(payload)
            if checkpoint.checkpoint_id != receipt["checkpoint_id"] or waiting_approval(
                checkpoint
            ) != (self._decision.case_id, self._decision.conversation_id, self._decision.handle):
                raise ValueError("Invalid checkpoint binding.")
        except (TypeError, ValueError, WorkflowCheckpointException):
            self._api._mark_unknown(operation_id)
            raise AmbiguousBusinessOperation(
                "The review claim did not return its exact checkpoint; do not replay."
            ) from None
        return checkpoint

    def _read(self, case_id: UUID) -> dict[str, Any]:
        if case_id != self._decision.case_id:
            raise PermissionError("The restored review is bound to a different case.")
        return _exact(self._request("read"), {"case", "proposal"}, "review read")

    def get(self, case_id: UUID) -> Any:
        return self._api._case(self._read(case_id)["case"])

    def get_current_proposal(self, case_id: str) -> Any:
        return self._api._proposal(self._read(UUID(case_id))["proposal"])

    def apply_once(self, case_id: UUID, approved: bool, _action: Any) -> None:
        if case_id != self._decision.case_id or approved != self._decision.approved:
            raise PermissionError("The restored effect does not match the claimed review.")
        self._write("effect")
        self._write("finish")

    def _write(self, step: Literal["effect", "finish"]) -> None:
        operation_id = self._operation_id(step)
        result = self._request(step, operation_id=operation_id)
        try:
            case = self._api._case(result)
            if (
                case.id != self._decision.case_id
                or case.request_id != self._decision.handle
                or case.decision != self._decision.decision
                or case.status != ("completed" if self._decision.approved else "rejected")
                or (step == "finish" and not case.execution_complete)
            ):
                raise ValueError("Invalid review outcome.")
        except (TypeError, ValueError):
            self._api._mark_unknown(operation_id)
            raise AmbiguousBusinessOperation(
                "The review did not return an authoritative outcome; do not replay."
            ) from None


class _BoundBusinessStore:
    def __init__(
        self,
        api: HttpHostedBusinessStore,
        caller: CallerContext,
        conversation_id: str,
        binding_kind: BindingKind,
    ) -> None:
        self._api = api
        self._caller = caller
        self._conversation_id = conversation_id
        self._binding_kind = binding_kind
        self._outcome: Outcome | None = None

    def _binding(self) -> dict[str, str]:
        return {
            **self._api._platform_correlation(self._caller),
            "conversation_id": self._conversation_id,
            "channel": "foundry-responses",
        }

    def _read_kind(self) -> Literal["owner", "decision"]:
        return "owner" if self._binding_kind == "owner" else "decision"

    def get(self, case_id: UUID) -> Any:
        return self._api._case(
            self._api._request_json(
                "POST",
                f"/cases/{case_id}/read",
                payload={
                    **self._binding(),
                    "binding_kind": self._read_kind(),
                },
            )
        )

    def commit_resolution(self, case_id: UUID, candidate: dict[str, Any]) -> Any:
        if self._binding_kind != "owner":
            raise PermissionError("Only the bound owner may commit a resolution.")
        return self._api._case(
            self._api._request_json(
                "POST",
                f"/cases/{case_id}/resolution/commit",
                payload={**self._binding(), "candidate": candidate},
                operation_id=f"case:{case_id}:resolution",
            )
        )

    def prepare_hosted_approval(
        self,
        case_id: UUID,
        candidate_request_id: str,
        *,
        channel: str,
    ) -> Any:
        from app.order_resolution.observability import workflow_marker_span

        with workflow_marker_span(
            "resolution_submit",
            case_id=case_id,
            conversation_id=self._conversation_id,
            outcome="pending",
        ):
            return self._api._proposal(
                self._api._request_json(
                    "POST",
                    f"/cases/{case_id}/approvals/prepare",
                    payload={
                        **self._binding(),
                        "channel": channel,
                        "request_id": candidate_request_id,
                    },
                    operation_id=f"case:{case_id}:approval:{candidate_request_id}",
                )
            )

    def prepare_checkpoint_approval(
        self, case_id: UUID, request_id: str, checkpoint_id: str, payload: str
    ) -> None:
        from app.order_resolution.observability import workflow_marker_span

        if self._binding_kind != "owner":
            raise PermissionError("Only the bound owner may publish an approval checkpoint.")
        operation_id = self._api._binding_operation("prepare-checkpoint", case_id, request_id)
        with workflow_marker_span(
            "resolution_submit",
            case_id=case_id,
            conversation_id=self._conversation_id,
            outcome="pending",
        ):
            receipt = self._api._request_json(
                "POST",
                f"/cases/{case_id}/checkpoints/prepare",
                payload={**self._binding(), "request_id": request_id, "checkpoint": payload},
                operation_id=operation_id,
            )
            if receipt != {"checkpoint_id": checkpoint_id}:
                self._api._mark_unknown(operation_id)
                raise AmbiguousBusinessOperation(
                    "The approval checkpoint acknowledgment is invalid; do not replay."
                )

    def get_current_proposal(self, case_id: str) -> Any:
        value = UUID(case_id)
        return self._api._proposal(
            self._api._request_json(
                "POST",
                f"/cases/{value}/proposal/read",
                payload={
                    **self._binding(),
                    "binding_kind": self._read_kind(),
                },
            )
        )

    def record_hosted_decision(self, command: Any) -> Any:
        from app.order_resolution.observability import workflow_marker_span

        case_id = UUID(command.case_id)
        outcome = _encoded(command.decision)
        with workflow_marker_span(
            "resolution_submit",
            case_id=case_id,
            conversation_id=self._conversation_id,
            outcome=outcome,
        ):
            return self._api._decision(
                self._api._request_json(
                    "POST",
                    f"/cases/{case_id}/decisions/claim",
                    payload={
                        **self._binding(),
                        "proposal_version": command.proposal_version,
                        "action": command.action,
                        "destination_id": command.destination_id,
                        "handle": command.handle,
                        "decision": outcome,
                    },
                    operation_id=(f"case:{case_id}:decision:{command.proposal_version}:{outcome}"),
                )
            )

    def claim_hosted_decision(self, _decision: Any) -> Any:
        raise RuntimeError("HTTP decisions must be claimed from the bound command.")

    def apply_automatic(self, case_id: UUID, _action: Any) -> None:
        self._outcome = "automatic"
        self._apply(case_id)

    def apply_once(self, case_id: UUID, approved: bool, _action: Any) -> None:
        self._outcome = "approved" if approved else "rejected"
        self._apply(case_id)

    def _apply(self, case_id: UUID) -> None:
        from app.order_resolution.observability import workflow_marker_span

        assert self._outcome is not None
        with workflow_marker_span(
            "resolution_submit",
            case_id=case_id,
            conversation_id=self._conversation_id,
            outcome=self._outcome,
        ):
            self._api._case(
                self._api._request_json(
                    "POST",
                    f"/cases/{case_id}/effects/apply",
                    payload={
                        **self._binding(),
                        "mode": self._outcome,
                    },
                    operation_id=f"case:{case_id}:action:{self._outcome}",
                )
            )

    def finish_hosted(self, case_id: UUID) -> None:
        from app.order_resolution.observability import workflow_marker_span

        if self._outcome is None:
            raise RuntimeError("The hosted action must be applied before completion.")
        with workflow_marker_span(
            "resolution_submit",
            case_id=case_id,
            conversation_id=self._conversation_id,
            outcome=self._outcome,
        ):
            self._api._case(
                self._api._request_json(
                    "POST",
                    f"/cases/{case_id}/finish",
                    payload={
                        **self._binding(),
                        "mode": self._outcome,
                    },
                    operation_id=f"case:{case_id}:completion:{self._outcome}",
                )
            )
