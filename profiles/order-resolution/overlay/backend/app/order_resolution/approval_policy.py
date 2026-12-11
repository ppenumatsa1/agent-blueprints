import os
from collections.abc import Mapping

from app.domain.errors import AccessDenied
from app.domain.models import Case, Principal
from app.domain.policy import CaseAccessPolicy

SHARED_SCOPES = frozenset({"workflow.read", "workflow.write", "workflow.approve"})
DELEGATED_APPROVAL_PREFIX = "ordr-delegated-"


def approval_mode(environ: Mapping[str, str] | None = None) -> str:
    values = os.environ if environ is None else environ
    mode = values.get("ORDER_RESOLUTION_APPROVAL_MODE", "assigned_reviewer")
    if mode not in ("assigned_reviewer", "app_users"):
        raise ValueError("Invalid Order Resolution approval mode.")
    if mode == "app_users" and (
        values.get("ORDER_RESOLUTION_POC_SCOPE") != "isolated-development"
        or values.get("ORDER_RESOLUTION_POC_SELF_DECISION", "false") != "false"
    ):
        raise ValueError("Shared approval requires isolated development and no POC self-decision.")
    return mode


def admitted(actor: Principal) -> bool:
    return bool(
        actor.tenant_id
        and actor.subject
        and "Workflow.User" in actor.roles
        and SHARED_SCOPES <= actor.scopes
    )


def valid_case_policy(case: Case) -> bool:
    return case.approval_policy_version == 1 and (
        (case.approval_mode == "assigned_reviewer" and bool(case.reviewer_id))
        or (case.approval_mode == "app_users" and case.reviewer_id is None)
    )


class OrderResolutionAccessPolicy(CaseAccessPolicy):
    def __init__(self, mode: str = "assigned_reviewer") -> None:
        if mode not in ("assigned_reviewer", "app_users"):
            raise ValueError("Invalid Order Resolution approval mode.")
        self.mode = mode

    def authorize_submission(self, actor: Principal, reviewer_id: str | None) -> None:
        if self.mode == "app_users":
            if reviewer_id is not None or not admitted(actor):
                raise AccessDenied("Submission is not authorized.")
            return
        if reviewer_id is None:
            raise AccessDenied("Submission is not authorized.")
        super().authorize_submission(actor, reviewer_id)

    def authorize_read(self, actor: Principal, case: Case) -> None:
        if not valid_case_policy(case):
            raise AccessDenied("Record access is not authorized.")
        if case.approval_mode == "app_users":
            if actor.tenant_id != case.tenant_id or not admitted(actor):
                raise AccessDenied("Record access is not authorized.")
            return
        super().authorize_read(actor, case)

    def authorize_decision(self, actor: Principal, case: Case) -> None:
        if not valid_case_policy(case):
            raise AccessDenied("Decision is not authorized.")
        if case.approval_mode == "app_users":
            if actor.tenant_id != case.tenant_id or not admitted(actor):
                raise AccessDenied("Decision is not authorized.")
            return
        super().authorize_decision(actor, case)
