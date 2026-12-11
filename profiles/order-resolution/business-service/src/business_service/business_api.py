"""Resource-scoped authorization and case-bound reads shared by REST and MCP."""

import hashlib
import time
from typing import Literal

from business_service.auth import AccessDenied, AuthenticationRequired, Principal
from business_service.contracts import (
    OrderSummary,
    PaymentSummary,
    ReadRequest,
    ResumeReviewRequest,
    ResumeReviewResult,
)
from business_service.database import Database, Row

_REVIEW_ROLES = {"assigned_reviewer": "Workflow.Approver", "app_users": "Workflow.User"}


class BusinessAPI:
    def __init__(self, database: Database) -> None:
        self.database = database

    def _authorize_operation(self, principal: Principal, *, payment: bool) -> None:
        if principal.expires_at <= time.time():
            raise AuthenticationRequired
        scope = "Payments.Read" if payment else "Orders.Read"
        roles = {"Order.Supervisor"} if payment else {"Order.Support", "Order.Supervisor"}
        if scope not in principal.scopes:
            raise AccessDenied(required_scope=scope)
        if not roles.intersection(principal.roles):
            raise AccessDenied

    @staticmethod
    def _authorize_case(principal: Principal, request: ReadRequest, case: Row | None) -> None:
        if (
            case is None
            or case["tenant_id"] != principal.tenant_id
            or case["id"] != request.case_id
            or case["approval_policy_version"] != 1
        ):
            raise AccessDenied
        if case["approval_mode"] == "assigned_reviewer" and case["reviewer_id"]:
            if principal.subject in (case["owner_id"], case["reviewer_id"]):
                return
        elif case["approval_mode"] == "app_users" and case["reviewer_id"] is None:
            # The cohosted API uses one Entra resource. Business scopes permit only
            # these reads; workflow submission/decision scopes stay on their routes.
            if "Workflow.User" in principal.roles:
                return
        raise AccessDenied

    def _read(
        self, principal: Principal, request: ReadRequest, kind: Literal["order", "payment"]
    ) -> OrderSummary | PaymentSummary:
        payment = kind == "payment"
        self._authorize_operation(principal, payment=payment)
        with self.database.open_read() as connection:
            case = self.database.get_case(connection, principal.tenant_id, request.case_id)
            self._authorize_case(principal, request, case)
            # Recheck after potentially delayed context/DB work, before sensitive projection.
            self._authorize_operation(principal, payment=payment)
            query = (
                self.database.get_payment_summary if payment else self.database.get_order_summary
            )
            row = query(connection, principal.tenant_id, request.case_id, request.order_id)
            if row is None:
                # Do not distinguish missing association from inaccessible records.
                raise AccessDenied
            result = (
                PaymentSummary.model_validate(row) if payment else OrderSummary.model_validate(row)
            )
            self._authorize_operation(principal, payment=payment)
            return result

    def get_order_summary(self, principal: Principal, request: ReadRequest) -> OrderSummary:
        result = self._read(principal, request, "order")
        assert isinstance(result, OrderSummary)
        return result

    def get_payment_summary(self, principal: Principal, request: ReadRequest) -> PaymentSummary:
        result = self._read(principal, request, "payment")
        assert isinstance(result, PaymentSummary)
        return result

    def verify_resume_review(
        self, principal: Principal, request: ResumeReviewRequest
    ) -> ResumeReviewResult:
        if principal.expires_at <= time.time():
            raise AuthenticationRequired
        if "workflow.approve" not in principal.scopes:
            raise AccessDenied(required_scope="workflow.approve")
        if not principal.roles.intersection(_REVIEW_ROLES.values()):
            raise AccessDenied
        approved = request.decision == "approved"
        if approved:
            self._authorize_operation(principal, payment=True)
        with self.database.open_read() as connection:
            review = self.database.get_pending_hosted_review(
                connection,
                tenant_id=principal.tenant_id,
                case_id=request.case_id,
                subject_id=principal.subject,
                handle=request.handle,
                handle_digest=hashlib.sha256(request.handle.encode("utf-8")).hexdigest(),
                proposal_version=request.proposal_version,
                decision=request.decision,
            )
            if review is None or _REVIEW_ROLES.get(review["approval_mode"]) not in principal.roles:
                raise AccessDenied
            if approved:
                order_id = review["order_id"]
                if not order_id:
                    raise AccessDenied
                self._authorize_operation(principal, payment=True)
                payment = self.database.get_payment_summary(
                    connection, principal.tenant_id, request.case_id, order_id
                )
                if payment is None:
                    raise AccessDenied
                PaymentSummary.model_validate(payment)
                self._authorize_operation(principal, payment=True)
            elif principal.expires_at <= time.time():
                raise AuthenticationRequired
        return ResumeReviewResult(authorized=True)
