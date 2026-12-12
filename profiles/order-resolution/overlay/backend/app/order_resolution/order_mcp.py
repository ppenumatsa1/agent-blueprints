"""Profile-only MCP reads with separately authenticated human or workload authority."""

from __future__ import annotations

from collections.abc import Callable
from contextlib import asynccontextmanager
from datetime import datetime, timedelta, timezone
from functools import partial
from pathlib import Path
from typing import Protocol

import anyio
from fastmcp import FastMCP
from fastmcp.exceptions import ToolError
from fastmcp.server.dependencies import get_http_request
from fastmcp.server.middleware import Middleware, MiddlewareContext
from starlette.datastructures import Headers
from starlette.responses import JSONResponse

from app.domain.errors import AuthenticationFailed, AuthenticationUnavailable
from app.domain.models import Principal
from app.order_resolution import demo_data
from app.order_resolution.tool_contracts import (
    OrderSummary,
    PaymentSummary,
    ReadRequest,
    VerifiedReadBinding,
)
from app.order_resolution.tool_policy import load_policy_path


class ReadBindingResolver(Protocol):
    """Verify active start authority, channel and run against a server-owned binding."""

    def __call__(self, principal: Principal, binding_id: str) -> VerifiedReadBinding | None: ...


def _no_binding(principal: Principal, binding_id: str) -> None:
    return None


def validate_mcp_schema(store) -> None:
    from app.order_resolution.migrations import (
        validate_demo_connection,
        validate_hosted_tools_connection,
        validate_tool_events_connection,
    )
    from app.order_resolution.hosted_tools import enabled

    with store.connect() as connection:
        row = connection.execute("SELECT current_user AS current_role_name").fetchone()
        role = row["current_role_name"] if isinstance(row, dict) else row[0]
        validate_demo_connection(connection, runtime_role=role)
        validate_tool_events_connection(connection)
        if enabled():
            validate_hosted_tools_connection(connection, runtime_role=role)


class _StrictArguments(Middleware):
    async def on_call_tool(self, context: MiddlewareContext, call_next):
        if set(context.message.arguments or {}) != {"request"}:
            raise ToolError("Invalid tool arguments.")
        return await call_next(context)


class _AuthenticatedMCP:
    def __init__(self, app, identity, *, hosted=False):
        self.app = app
        self.identity = identity
        self.hosted = hosted

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return
        headers = Headers(scope=scope)
        values = headers.getlist("authorization")
        try:
            if len(values) != 1:
                raise AuthenticationFailed("Authentication required.")
            scheme, separator, token = values[0].partition(" ")
            if scheme.lower() != "bearer" or not separator or not token or " " in token:
                raise AuthenticationFailed("Authentication required.")
            authenticate = (
                self.identity.authenticate_service if self.hosted else self.identity.authenticate
            )
            authenticated = await anyio.to_thread.run_sync(authenticate, token)
        except AuthenticationFailed:
            await JSONResponse({"detail": "Authentication required."}, status_code=401)(
                scope, receive, send
            )
            return
        except AuthenticationUnavailable:
            await JSONResponse({"detail": "Authentication unavailable."}, status_code=503)(
                scope, receive, send
            )
            return
        scope.setdefault("state", {})["mcp_principal"] = authenticated.principal
        if scope["method"] == "POST":
            body = bytearray()
            while True:
                message = await receive()
                if message["type"] != "http.request":
                    return
                body.extend(message.get("body", b""))
                if len(body) > 16_384:
                    await JSONResponse({"detail": "Request too large."}, status_code=413)(
                        scope, receive, send
                    )
                    return
                if not message.get("more_body", False):
                    break

            original_receive = receive
            delivered = False

            async def buffered_receive():
                nonlocal delivered
                if delivered:
                    return await original_receive()
                delivered = True
                return {"type": "http.request", "body": bytes(body), "more_body": False}

            receive = buffered_receive
        await self.app(scope, receive, send)


def create_order_mcp(
    service,
    identity,
    *,
    binding_resolver: ReadBindingResolver = _no_binding,
    hosted_repository=None,
):
    """Return a mountable ASGI app and its lifespan; default resolver denies all reads."""
    snapshot = load_policy_path(Path(__file__).parent / "assets" / "order-tools.yaml")
    server = FastMCP("order-resolution-reads", middleware=[_StrictArguments()])

    def read(tool: str, request: ReadRequest):
        http = get_http_request()
        principal = http.state.mcp_principal
        headers = http.headers
        binding_headers = headers.getlist("x-order-read-binding")
        versions = headers.getlist("x-order-policy-version")
        digests = headers.getlist("x-order-policy-digest")
        if hosted_repository is not None:
            names = {
                "platform_user_id": "x-order-platform-user",
                "platform_session_id": "x-order-platform-session",
                "platform_call_id": "x-order-platform-call",
                "conversation_id": "x-order-conversation",
            }
            if (
                len(binding_headers) != 1
                or len(versions) != 1
                or len(digests) != 1
                or not snapshot.matches(versions[0], digests[0])
                or any(len(headers.getlist(name)) != 1 for name in names.values())
            ):
                raise ToolError("Read not authorized.")
            body = {key: headers[name] for key, name in names.items()}
            body["channel"] = "foundry-responses"
            try:
                return hosted_repository.read(
                    request.case_id,
                    body,
                    tool,
                    request=request,
                    binding_id=binding_headers[0],
                )
            except Exception as exc:
                raise ToolError("Read not authorized.") from exc
        now = datetime.now(timezone.utc)
        if (
            len(binding_headers) != 1
            or not 1 <= len(binding_headers[0]) <= 256
            or len(versions) != 1
            or len(digests) != 1
            or "Workflow.User" not in principal.roles
            or "workflow.read" not in principal.scopes
            or not isinstance(principal.token_expires_at, datetime)
            or principal.token_expires_at.tzinfo is None
            or principal.token_expires_at <= now
            or not snapshot.matches(versions[0], digests[0])
            or not snapshot.authorize(tool, principal.roles)
        ):
            raise ToolError("Read not authorized.")
        try:
            binding = binding_resolver(principal, binding_headers[0])
        except Exception as exc:
            raise ToolError("Read not authorized.") from exc
        now = datetime.now(timezone.utc)
        if (
            not isinstance(binding, VerifiedReadBinding)
            or binding.tenant_id != principal.tenant_id
            or binding.subject != principal.subject
            or binding.case_id != request.case_id
            or binding.order_id != request.order_id
            or not isinstance(binding.conversation_id, str)
            or not 1 <= len(binding.conversation_id) <= 256
            or not isinstance(binding.channel, str)
            or not 1 <= len(binding.channel) <= 128
            or not isinstance(binding.run_id, str)
            or not 1 <= len(binding.run_id) <= 256
            or binding.run_id != request.run_id
            or binding.purpose != "order-tool-read"
            or binding.issued_at.tzinfo is None
            or binding.expires_at.tzinfo is None
            or not binding.issued_at <= now < binding.expires_at
            or principal.token_expires_at <= now
            or binding.expires_at - binding.issued_at > timedelta(minutes=5)
        ):
            raise ToolError("Read not authorized.")
        try:
            service.read(principal, request.case_id)
            with service.store.connect() as connection:
                result = getattr(demo_data, tool)(
                    connection,
                    tenant_id=principal.tenant_id,
                    case_id=request.case_id,
                    order_id=request.order_id,
                )
            if result is None:
                raise ToolError("Read not authorized.")
            result_type = OrderSummary if tool == "get_order_summary" else PaymentSummary
            validated = result_type.model_validate(result)
            if validated.order_id != request.order_id:
                raise ToolError("Read unavailable or not authorized.")
            return validated.model_dump()
        except ToolError:
            raise
        except Exception as exc:
            raise ToolError("Read unavailable or not authorized.") from exc

    @server.tool
    async def get_order_summary(request: ReadRequest) -> dict:
        return await anyio.to_thread.run_sync(partial(read, "get_order_summary", request))

    @server.tool
    async def get_payment_summary(request: ReadRequest) -> dict:
        return await anyio.to_thread.run_sync(partial(read, "get_payment_summary", request))

    app = server.http_app(path="/", stateless_http=True, json_response=True)
    return _AuthenticatedMCP(app, identity, hosted=hosted_repository is not None), app.lifespan


def with_mcp_lifespan(parent_lifespan: Callable, mcp_lifespan: Callable):
    @asynccontextmanager
    async def lifespan(app):
        async with parent_lifespan(app):
            async with mcp_lifespan(app):
                yield

    return lifespan
