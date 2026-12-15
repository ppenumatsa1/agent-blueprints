"""Native authenticated MCP adapter. No database or query imports are permitted."""

import logging
from collections.abc import Awaitable, Callable
from typing import Any

import anyio
from fastmcp import FastMCP
from fastmcp.exceptions import ToolError
from fastmcp.server.auth import RemoteAuthProvider
from fastmcp.server.dependencies import get_access_token
from fastmcp.server.middleware import Middleware, MiddlewareContext
from mcp.types import ToolAnnotations
from opentelemetry import trace
from pydantic import AnyHttpUrl

from business_service.auth import AccessDenied, AuthenticationRequired, BusinessTokenVerifier
from business_service.business_api import BusinessAPI
from business_service.contracts import (
    OrderSummary,
    PaymentSummary,
    ReadRequest,
    ResumeReviewRequest,
    ResumeReviewResult,
)

logger = logging.getLogger(__name__)


class StrictArguments(Middleware):
    async def on_call_tool(
        self,
        context: MiddlewareContext[Any],
        call_next: Callable[[MiddlewareContext[Any]], Awaitable[Any]],
    ) -> Any:
        if set(context.message.arguments or {}) != {"request"}:
            raise ToolError("Invalid tool arguments.")
        return await call_next(context)


def create_mcp(
    api: BusinessAPI, verifier: BusinessTokenVerifier, *, resume_review_enabled: bool = False
) -> FastMCP:
    settings = verifier.settings
    scopes = ["Orders.Read", "Payments.Read"]
    if resume_review_enabled:
        scopes.append("workflow.approve")
    auth = RemoteAuthProvider(
        token_verifier=verifier,
        authorization_servers=[AnyHttpUrl(settings.issuer)],
        base_url=settings.resource_url,
        scopes_supported=scopes,
        resource_name="Order Resolution Business Reads",
    )
    server = FastMCP(
        "order-resolution-business-reads",
        version="0.1.0",
        auth=auth,
        middleware=[StrictArguments()],
        mask_error_details=True,
        strict_input_validation=True,
    )

    async def read(request: ReadRequest, *, payment: bool) -> OrderSummary | PaymentSummary:
        tool_name = "get_payment_summary" if payment else "get_order_summary"

        def record_outcome(outcome: str) -> None:
            trace.get_current_span().add_event(
                "business.read",
                {"blueprint.tool.name": tool_name, "blueprint.business.read.outcome": outcome},
            )

        access = get_access_token()
        if access is None:
            record_outcome("authentication_required")
            raise ToolError("Authentication required.")
        try:
            principal = verifier.principal(access)
            result: OrderSummary | PaymentSummary
            if payment:
                result = await anyio.to_thread.run_sync(api.get_payment_summary, principal, request)
            else:
                result = await anyio.to_thread.run_sync(api.get_order_summary, principal, request)
            if not isinstance(result, PaymentSummary if payment else OrderSummary):
                raise TypeError("Unexpected business read result type.")
            record_outcome("succeeded")
            return result
        except AuthenticationRequired:
            record_outcome("authentication_required")
            raise ToolError("Authentication required; obtain a fresh business token.") from None
        except AccessDenied:
            record_outcome("denied")
            logger.warning(
                "business_read_denied",
                extra={"tool_name": tool_name},
            )
            raise ToolError("Read not authorized.") from None
        except Exception as exc:
            record_outcome("failed")
            logger.error("business_read_failed", extra={"error_type": type(exc).__name__})
            raise ToolError("Business read unavailable.") from None

    @server.tool(annotations=ToolAnnotations(read_only_hint=True, destructive_hint=False))
    async def get_order_summary(request: ReadRequest) -> OrderSummary:
        """Read the authorized, case-associated order summary."""
        result = await read(request, payment=False)
        assert isinstance(result, OrderSummary)
        return result

    @server.tool(annotations=ToolAnnotations(read_only_hint=True, destructive_hint=False))
    async def get_payment_summary(request: ReadRequest) -> PaymentSummary:
        """Read the authorized, case-associated payment summary."""
        result = await read(request, payment=True)
        assert isinstance(result, PaymentSummary)
        return result

    if resume_review_enabled:

        @server.tool(annotations=ToolAnnotations(read_only_hint=True, destructive_hint=False))
        async def verify_resume_review(request: ResumeReviewRequest) -> ResumeReviewResult:
            """Verify the current delegated reviewer can resume this exact pending decision."""
            access = get_access_token()
            if access is None:
                raise ToolError("Authentication required.")
            try:
                principal = verifier.principal(access)
                return await anyio.to_thread.run_sync(api.verify_resume_review, principal, request)
            except AuthenticationRequired:
                raise ToolError("Authentication required; obtain a fresh business token.") from None
            except AccessDenied:
                raise ToolError("Review not authorized.") from None
            except Exception as exc:
                logger.error("business_review_failed", extra={"error_type": type(exc).__name__})
                raise ToolError("Review verification unavailable.") from None

    return server
