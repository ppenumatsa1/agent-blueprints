from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from typing import Any, Protocol
from uuid import UUID

from app.domain.errors import AccessDenied
from app.domain.models import Principal
from app.infrastructure.identity import AuthenticatedRequest
from app.order_resolution.durability import DecisionCommand
from app.order_resolution.persistence import (
    HOSTED_CHANNEL,
    HostedConversationBinding,
    OrderResolutionStore,
)


@dataclass(frozen=True)
class HostedToolBindingRequest:
    case_id: UUID
    conversation_id: str
    channel: str
    run_id: str
    purpose: str
    binding_proof: str = field(repr=False)


@dataclass(frozen=True)
class VerifiedHostedToolAuthority:
    principal: Principal
    case_id: UUID
    conversation_id: str
    channel: str
    run_id: str
    purpose: str
    issued_at: datetime
    expires_at: datetime


class HostedToolAuthorityResolver(Protocol):
    """Resolve on each call after independent workload authentication.

    An implementation must verify a server-owned, active start binding and its
    proof, including tenant, owner, case, conversation, channel, run, purpose,
    freshness and both binding and delegated-token expiry. A caller-supplied
    request, a workload principal, or an instance of the return type alone is
    not evidence. Resume/reviewer bindings must never supply tool authority.
    """

    def resolve(
        self, workload: AuthenticatedRequest, request: HostedToolBindingRequest
    ) -> VerifiedHostedToolAuthority: ...


class UnavailableHostedToolAuthority:
    """Deny until a verified run-bound start authority can be established."""

    def resolve(
        self, workload: AuthenticatedRequest, request: HostedToolBindingRequest
    ) -> VerifiedHostedToolAuthority:
        raise AccessDenied("Hosted tool authority is unavailable.")


class PostgresHostedAuthorityBindings:
    """Persist only authority established by an authenticated human API command."""

    def __init__(self, store: OrderResolutionStore) -> None:
        self._store = store

    def bind_start(
        self,
        case_id: UUID,
        principal: Principal,
        *,
        conversation_id: str,
        channel: str,
    ) -> None:
        self._bind(
            case_id,
            principal,
            conversation_id=conversation_id,
            channel=channel,
        )

    def bind_resume(
        self,
        case_id: UUID,
        principal: Principal,
        *,
        conversation_id: str,
        channel: str,
        decision_command: DecisionCommand,
    ) -> None:
        if channel != HOSTED_CHANNEL:
            raise AccessDenied("The hosted channel is not authorized.")
        self._store.bind_hosted_resume_authority(
            case_id,
            principal,
            conversation_id=conversation_id,
            channel=channel,
            decision_command=decision_command,
        )

    def load_binding(self, case_id: UUID) -> Any:
        binding: HostedConversationBinding = self._store.load_hosted_binding(case_id)
        from app.order_resolution.responses.client import ConversationBinding

        return ConversationBinding(conversation_id=binding.conversation_id)

    def _bind(
        self,
        case_id: UUID,
        principal: Principal,
        *,
        conversation_id: str,
        channel: str,
    ) -> None:
        if channel != HOSTED_CHANNEL:
            raise AccessDenied("The hosted channel is not authorized.")
        self._store.bind_hosted_principal(
            case_id,
            principal,
            conversation_id=conversation_id,
            principal_kind="owner",
        )
