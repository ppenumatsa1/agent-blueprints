from __future__ import annotations

import asyncio
import os
from typing import TYPE_CHECKING, Any, Callable, Protocol
from uuid import UUID

from app.domain.errors import (
    HostedAccessDenied,
    HostedAuthenticationFailed,
    HostedExecutionFailed,
    HostedOperationPreviouslyRejected,
    HostedOutcomeUnknown,
    HostedWorkflowError,
)
from app.infrastructure.identity import AuthenticatedRequest
from app.order_resolution.approval_policy import DELEGATED_APPROVAL_PREFIX

from .client import (
    FOUNDRY_SCOPE,
    AmbiguousCreate,
    ConversationBinding,
    HostedContinuationUnavailable,
    HostedPreviouslyRejected,
    HostedRequestRejected,
    HostedResponseFailed,
    OperationJournal,
    ResponsesClient,
    TokenProvider,
)

if TYPE_CHECKING:
    from app.infrastructure.delegation import OnBehalfOf


HOSTED_CHANNEL = "foundry-responses"


def ManagedIdentityCredential(*args: Any, **kwargs: Any) -> Any:
    from azure.identity import ManagedIdentityCredential as credential_type

    return credential_type(*args, **kwargs)


class HostedAuthorityBindings(Protocol):
    """Application-owned human authority bound to a Foundry conversation."""

    def bind_start(
        self,
        case_id: UUID,
        principal: Any,
        *,
        conversation_id: str,
        channel: str,
    ) -> None: ...

    def load_binding(self, case_id: UUID) -> ConversationBinding: ...

    def bind_resume(
        self,
        case_id: UUID,
        principal: Any,
        *,
        conversation_id: str,
        channel: str,
        decision_command: Any,
    ) -> None: ...


def _require_authenticated_actor(actor: Any) -> None:
    value = getattr(actor, "subject", None)
    if not isinstance(value, str) or not value.strip() or len(value) > 256:
        raise PermissionError("An authenticated application actor is required.")


def _decision_payload(
    case_id: UUID,
    command: Any,
    binding: ConversationBinding,
) -> dict[str, Any]:
    decision = getattr(getattr(command, "decision", None), "value", None)
    expected = (
        str(case_id),
        "workflow.approve",
        HOSTED_CHANNEL,
    )
    observed = (
        getattr(command, "case_id", None),
        getattr(command, "scope", None),
        getattr(command, "channel", None),
    )
    if observed != expected or decision not in ("approved", "rejected"):
        raise PermissionError("The hosted decision command is not authorized.")
    values = {
        "proposal_version": getattr(command, "proposal_version", None),
        "action": getattr(command, "action", None),
        "destination_id": getattr(command, "destination_id", None),
        "handle": getattr(command, "handle", None),
    }
    if (
        not isinstance(values["proposal_version"], int)
        or values["proposal_version"] < 1
        or any(
            not isinstance(values[name], str) or not values[name]
            for name in ("action", "destination_id", "handle")
        )
    ):
        raise PermissionError("The hosted decision command is incomplete.")
    return {
        "case_id": str(case_id),
        **values,
        "decision": decision,
        "conversation_id": binding.conversation_id,
        "channel": HOSTED_CHANNEL,
    }


class ResponsesWorkflowHost:
    """API-side bridge from authenticated commands to native Responses."""

    @property
    def supports_summary_intent(self) -> bool:
        return (
            os.environ.get("ORDER_RESOLUTION_HOSTED_TOOLS_ENABLED") == "true"
            and os.environ.get("ORDER_RESOLUTION_TOOL_MCP_ENABLED") == "true"
        )

    def __init__(
        self,
        responses: ResponsesClient,
        authority_bindings: HostedAuthorityBindings,
        *,
        delegate_review: Callable[[AuthenticatedRequest], str] | None = None,
    ) -> None:
        self._responses = responses
        self._authority_bindings = authority_bindings
        self._delegate_review = delegate_review

    def initialize(self) -> None:
        self._responses.prewarm()

    def completed_policy_failure(self, case_id: UUID, failure_code: str) -> tuple[str, str] | None:
        binding = self._authority_bindings.load_binding(case_id)
        if not isinstance(binding, ConversationBinding):
            raise TypeError("The hosted authority adapter returned an invalid binding.")
        response_id = self._responses.completed_policy_failure(
            operation_id=f"case:{case_id}:start",
            binding=binding,
            case_id=str(case_id),
            failure_code=failure_code,
        )
        return (binding.conversation_id, response_id) if response_id is not None else None

    @staticmethod
    async def _dispatch(create: Callable[..., str], **values: Any) -> None:
        try:
            await asyncio.to_thread(create, **values)
        except HostedRequestRejected as exc:
            error = HostedAuthenticationFailed if exc.status_code == 401 else HostedAccessDenied
            raise error(str(exc)) from exc
        except HostedResponseFailed as exc:
            raise HostedExecutionFailed(str(exc)) from exc
        except AmbiguousCreate as exc:
            raise HostedOutcomeUnknown(str(exc)) from exc
        except HostedPreviouslyRejected as exc:
            raise HostedOperationPreviouslyRejected(str(exc)) from exc
        except HostedContinuationUnavailable as exc:
            raise HostedWorkflowError(str(exc)) from exc

    async def start(self, case_id: UUID, actor: Any) -> None:
        await self._start(case_id, actor)

    async def start_delegated(self, case_id: UUID, identity: AuthenticatedRequest) -> None:
        delegate = self._delegate_review
        if (
            delegate is None
            or not isinstance(identity, AuthenticatedRequest)
            or not identity.access_token
            or not {"workflow.read", "workflow.write"}.issubset(identity.principal.scopes)
        ):
            raise PermissionError("An authenticated delegated submitter is required.")
        await self._start(
            case_id,
            identity.principal,
            authorization_header=lambda: f"Bearer {delegate(identity)}",
        )

    async def _start(
        self,
        case_id: UUID,
        actor: Any,
        *,
        authorization_header: Callable[[], str] | None = None,
    ) -> None:
        _require_authenticated_actor(actor)
        binding = await self._conversation(
            self._responses.create_conversation,
            operation_id=f"case:{case_id}:conversation",
        )
        await asyncio.to_thread(
            self._authority_bindings.bind_start,
            case_id,
            actor,
            conversation_id=binding.conversation_id,
            channel=HOSTED_CHANNEL,
        )
        create = self._responses.start
        options = {}
        if authorization_header is not None:
            create = self._responses.start_delegated
            options["authorization_header"] = authorization_header
        await self._dispatch(
            create,
            operation_id=f"case:{case_id}:start",
            binding=binding,
            case_id=str(case_id),
            **options,
        )

    @staticmethod
    async def _conversation(
        create: Callable[..., ConversationBinding], **values: Any
    ) -> ConversationBinding:
        try:
            return await asyncio.to_thread(create, **values)
        except HostedRequestRejected as exc:
            error = HostedAuthenticationFailed if exc.status_code == 401 else HostedAccessDenied
            raise error(str(exc)) from exc
        except AmbiguousCreate as exc:
            raise HostedOutcomeUnknown(str(exc)) from exc
        except HostedPreviouslyRejected as exc:
            raise HostedOperationPreviouslyRejected(str(exc)) from exc

    async def _bind_resume(
        self, case_id: UUID, actor: Any, decision_command: Any
    ) -> tuple[ConversationBinding, dict[str, Any]]:
        _require_authenticated_actor(actor)
        existing = await asyncio.to_thread(self._authority_bindings.load_binding, case_id)
        if not isinstance(existing, ConversationBinding):
            raise TypeError("The hosted authority adapter returned an invalid binding.")
        binding = ConversationBinding(conversation_id=existing.conversation_id)
        payload = _decision_payload(case_id, decision_command, binding)
        await asyncio.to_thread(
            self._authority_bindings.bind_resume,
            case_id,
            actor,
            conversation_id=binding.conversation_id,
            channel=HOSTED_CHANNEL,
            decision_command=decision_command,
        )
        return binding, payload

    async def resume(self, case_id: UUID, actor: Any, decision_command: Any) -> None:
        handle = getattr(decision_command, "handle", None)
        if isinstance(handle, str) and handle.startswith(DELEGATED_APPROVAL_PREFIX):
            raise PermissionError("The approval requires a freshly authenticated reviewer.")
        binding, payload = await self._bind_resume(case_id, actor, decision_command)
        await self._dispatch(
            self._responses.resume,
            operation_id=f"case:{case_id}:decision:{payload['proposal_version']}",
            binding=binding,
            request_id=payload["handle"],
            decision=payload,
        )

    async def resume_review(
        self, case_id: UUID, identity: AuthenticatedRequest, decision_command: Any
    ) -> None:
        delegate = self._delegate_review
        handle = getattr(decision_command, "handle", None)
        if (
            delegate is None
            or not isinstance(identity, AuthenticatedRequest)
            or not identity.access_token
            or "workflow.approve" not in identity.principal.scopes
            or not isinstance(handle, str)
            or not handle.startswith(DELEGATED_APPROVAL_PREFIX)
        ):
            raise PermissionError("A delegated review request is required.")
        _, payload = await self._bind_resume(case_id, identity.principal, decision_command)
        await self._dispatch(
            self._responses.review,
            operation_id=f"case:{case_id}:decision:{payload['proposal_version']}",
            decision=payload,
            authorization_header=lambda: f"Bearer {delegate(identity)}",
        )


def build_workflow_host(
    settings: Any,
    store: Any,
    authority_bindings: HostedAuthorityBindings,
    operation_journal: OperationJournal,
    *,
    delegation: OnBehalfOf | None = None,
) -> ResponsesWorkflowHost:
    """Build the explicit generated API-to-Responses adapter."""

    if store is None:
        raise TypeError("The application-owned Order Resolution store is required.")
    scope = getattr(settings, "hosted_workflow_scope", None)
    client_id = getattr(settings, "api_managed_identity_client_id", None)
    if scope != FOUNDRY_SCOPE:
        raise ValueError(f"The hosted workflow scope must be {FOUNDRY_SCOPE}.")
    if not isinstance(client_id, str) or not client_id.strip():
        raise ValueError("The API managed identity client ID is required.")
    delegate_review = None
    if os.environ.get("ORDER_RESOLUTION_NATIVE_RESUME_REVIEW_ENABLED") == "true":
        scope = os.environ.get("ORDER_RESOLUTION_REVIEW_BLUEPRINT_SCOPE", "")
        try:
            blueprint_client_id = UUID(scope.removeprefix("api://").removesuffix("/access_agent"))
        except ValueError:
            raise ValueError(
                "Hosted review requires the exact blueprint access_agent scope."
            ) from None
        if (
            scope != f"api://{blueprint_client_id}/access_agent"
            or not getattr(settings, "obo_enabled", False)
            or not getattr(settings, "obo_managed_identity_client_id", None)
            or scope not in getattr(settings, "obo_allowed_scopes", ())
            or delegation is None
        ):
            raise ValueError("Hosted review requires federated OBO to the configured blueprint.")
        exchange = delegation.exchange

        def delegate_review(identity: AuthenticatedRequest) -> str:
            return exchange(identity, (scope,))

    credential = ManagedIdentityCredential(client_id=client_id)
    responses = ResponsesClient(
        getattr(settings, "hosted_workflow_endpoint", ""),
        operation_journal,
        conversation_endpoint=getattr(settings, "hosted_conversation_endpoint", ""),
        token_provider=TokenProvider(credential),
    )
    return ResponsesWorkflowHost(responses, authority_bindings, delegate_review=delegate_review)
