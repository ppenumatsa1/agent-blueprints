"""App-only callbacks; human authorization remains with the application and Toolbox."""

import hashlib
import re
from dataclasses import dataclass
from typing import Any, Awaitable, Callable
from urllib.parse import urlsplit
from uuid import UUID

import httpx
from azure.identity.aio import ManagedIdentityCredential
from opentelemetry.trace.propagation.tracecontext import TraceContextTextMapPropagator

from .graph import ReviewDecision


class AmbiguousWrite(RuntimeError):
    """A callback may have applied; do not automatically replay it."""


@dataclass(frozen=True)
class Caller:
    user_id: str
    session_id: str
    call_id: str

    def __post_init__(self):
        if any(not isinstance(value, str) or not value.strip() or len(value) > 512
               for value in (self.user_id, self.session_id, self.call_id)):
            raise PermissionError("The Foundry invocation context is incomplete.")

    def binding(self, conversation_id: str) -> dict[str, str]:
        if not isinstance(conversation_id, str) or not conversation_id.strip() or len(conversation_id) > 256:
            raise ValueError("A bounded application conversation is required.")
        return {
            "platform_user_id": self.user_id,
            "platform_session_id": self.session_id,
            "platform_call_id": self.call_id,
            "conversation_id": conversation_id,
            "channel": "foundry-responses",
        }


def validate_business_settings(endpoint: str, scope: str) -> None:
    parsed = urlsplit(endpoint)
    if (
        parsed.scheme != "https"
        or not parsed.hostname
        or parsed.username is not None
        or parsed.password is not None
        or parsed.query
        or parsed.fragment
        or not parsed.path.rstrip("/").endswith("/api/internal/hosted/v1")
        or any(part in (".", "..") for part in parsed.path.split("/"))
    ):
        raise ValueError("Internal API endpoint must be an HTTPS hosted v1 endpoint.")
    if not re.fullmatch(r"api://[0-9a-fA-F-]{36}/\.default", scope):
        raise ValueError("Internal API scope must be the API application default scope.")
    try:
        UUID(scope[6:-9])
    except ValueError as exc:
        raise ValueError("Internal API scope has an invalid application ID.") from exc


class BusinessClient:
    def __init__(
        self,
        endpoint: str,
        scope: str,
        credential: ManagedIdentityCredential,
        caller: Caller,
        client: httpx.AsyncClient,
        summary_reader: Callable[[str, str, str, str], Awaitable[None]],
    ):
        validate_business_settings(endpoint, scope)
        self.endpoint = endpoint.rstrip("/")
        self.scope = scope
        self.credential = credential
        self.caller = caller
        self.client = client
        self.summary_reader = summary_reader
        self._continuation_id: str | None = None

    def bind_continuation(self, continuation_id: str) -> None:
        self._continuation_id = str(UUID(continuation_id))

    async def _post(
        self, case_id: str, path: str, payload: dict[str, Any], *,
        operation: str | None = None, mutation: bool = False, continuation: bool = False,
    ) -> dict[str, Any]:
        case_id = str(UUID(case_id))
        token = await self.credential.get_token(self.scope)
        headers = {"Authorization": f"Bearer {token.token}", "Accept": "application/json"}
        TraceContextTextMapPropagator().inject(headers)
        headers.pop("tracestate", None)
        if operation is not None:
            headers["Idempotency-Key"] = f"case:{case_id}:{operation}"
        if continuation:
            if self._continuation_id is None:
                raise PermissionError("The claimed review continuation is required.")
            headers["X-Review-Continuation"] = self._continuation_id
        try:
            response = await self.client.post(
                f"{self.endpoint}/cases/{case_id}/{path}",
                json=payload,
                headers=headers,
                timeout=30,
                follow_redirects=False,
            )
        except (httpx.HTTPError, TimeoutError, OSError):
            if operation is not None or mutation:
                raise AmbiguousWrite("The internal callback acknowledgment was lost.") from None
            raise RuntimeError("The internal callback was unavailable.") from None
        if response.status_code >= 500 or response.status_code in (408, 425, 429):
            if operation is not None or mutation:
                raise AmbiguousWrite("The internal callback outcome is unknown.")
            raise RuntimeError("The internal callback was unavailable.")
        if not 200 <= response.status_code < 300:
            if response.status_code < 400 and (operation is not None or mutation):
                raise AmbiguousWrite("The internal callback redirected unexpectedly.")
            raise PermissionError(f"The internal callback was rejected (HTTP {response.status_code}).")
        try:
            if len(response.content) > 65536:
                raise ValueError("Response exceeds the size limit.")
            result = response.json()
            if not isinstance(result, dict):
                raise ValueError("Response must be an object.")
            return result
        except (ValueError, UnicodeError):
            if operation is not None or mutation:
                raise AmbiguousWrite("The internal callback acknowledgment was invalid.") from None
            raise RuntimeError("The internal callback response was invalid.") from None

    async def bind_start(self, case_id: str, conversation_id: str) -> None:
        result = await self._post(
            case_id, "bindings/start", self.caller.binding(conversation_id),
            operation="verify-start-binding",
        )
        if set(result) != {"tenant_id", "subject", "scopes", "roles"}:
            raise AmbiguousWrite("The start binding acknowledgment was invalid.")

    async def thread(self, case_id: str, conversation_id: str) -> str:
        result = await self._post(
            case_id, "workflow/thread", self.caller.binding(conversation_id),
            operation="workflow-thread",
        )
        if set(result) != {"thread_id"} or not isinstance(result["thread_id"], str):
            raise AmbiguousWrite("The workflow thread acknowledgment was invalid.")
        try:
            return str(UUID(result["thread_id"]))
        except ValueError:
            raise AmbiguousWrite("The workflow thread acknowledgment was invalid.") from None

    async def prepare_approval(self, case_id: str, conversation_id: str, request_id: str) -> None:
        if not request_id.startswith("ordr-delegated-") or len(request_id) > 256:
            raise ValueError("A delegated approval request ID is required.")
        body = {**self.caller.binding(conversation_id), "request_id": request_id}
        result = await self._post(
            case_id, "approvals/prepare", body, operation=f"approval:{request_id}"
        )
        digest = hashlib.sha256(request_id.encode("utf-8")).hexdigest()
        if (
            result.get("case_id") != case_id
            or result.get("decision_handle_digest") != digest
            or result.get("decision_channel") != "foundry-responses"
        ):
            raise AmbiguousWrite("The approval acknowledgment was invalid.")

    async def claim_review(self, decision: ReviewDecision) -> str:
        result = await self._review(decision, "claim", operation="claim")
        if set(result) != {"thread_id", "continuation_id"}:
            raise AmbiguousWrite("The review claim acknowledgment was invalid.")
        try:
            continuation = str(UUID(result["continuation_id"]))
            thread = str(UUID(result["thread_id"]))
        except (ValueError, TypeError, AttributeError):
            raise AmbiguousWrite("The review claim acknowledgment was invalid.") from None
        self._continuation_id = continuation
        return thread

    async def _review(
        self, decision: ReviewDecision, step: str, *, operation: str | None
    ) -> dict[str, Any]:
        body = {
            **self.caller.binding(decision.conversation_id),
            **decision.model_dump(mode="json", exclude={"case_id", "conversation_id", "channel"}),
        }
        return await self._post(
            str(decision.case_id), f"review/{step}", body,
            operation=(
                f"review:{decision.proposal_version}:{operation}"
                if operation is not None else None
            ),
            continuation=step in ("effect", "finish"),
        )

    async def read_review(self, decision: ReviewDecision) -> dict[str, Any]:
        return await self._review(decision, "read", operation=None)

    async def append_observations(self, case_id: str, batch: dict[str, Any]) -> None:
        result = await self._post(case_id, "observations", batch, mutation=True)
        if (
            set(result) != {"schema_version", "batch_id", "accepted"}
            or result["schema_version"] != "workflow-step-receipt/1"
            or result["batch_id"] != batch["batch_id"]
            or type(result["accepted"]) is not int
            or result["accepted"] != len(batch["events"])
        ):
            raise AmbiguousWrite("The observation acknowledgment was invalid.")

    async def read_case(self, case_id: str, conversation_id: str) -> dict[str, Any]:
        return await self._post(
            case_id, "read", {**self.caller.binding(conversation_id), "binding_kind": "owner"}
        )

    async def read_summary(self, case_id: str, conversation_id: str, order_id: str, intent: str) -> None:
        await self.summary_reader(case_id, conversation_id, order_id, intent)

    async def commit_resolution(
        self, case_id: str, conversation_id: str, candidate: dict[str, Any]
    ) -> dict[str, Any]:
        return await self._post(
            case_id, "resolution/commit",
            {**self.caller.binding(conversation_id), "candidate": candidate}, operation="resolution",
        )

    async def apply_automatic(self, case_id: str, conversation_id: str) -> dict[str, Any]:
        return await self._post(
            case_id, "effects/apply", {**self.caller.binding(conversation_id), "mode": "automatic"},
            operation="action:automatic",
        )

    async def finish_automatic(self, case_id: str, conversation_id: str) -> dict[str, Any]:
        return await self._post(
            case_id, "finish", {**self.caller.binding(conversation_id), "mode": "automatic"},
            operation="finish:automatic",
        )

    async def apply_review(self, decision: ReviewDecision) -> dict[str, Any]:
        return await self._review(decision, "effect", operation="effect")

    async def finish_review(self, decision: ReviewDecision) -> dict[str, Any]:
        return await self._review(decision, "finish", operation="finish")
