"""Standalone ASGI composition. Nothing imports or mounts the existing backend."""

import os
from collections.abc import AsyncIterator, Mapping
from contextlib import asynccontextmanager

from starlette.applications import Starlette
from starlette.middleware import Middleware
from starlette.middleware.trustedhost import TrustedHostMiddleware
from starlette.responses import JSONResponse
from starlette.routing import Mount
from starlette.types import ASGIApp, Message, Receive, Scope, Send

from business_service.auth import AuthSettings, BusinessTokenVerifier
from business_service.business_api import BusinessAPI
from business_service.database import Database, DatabaseSettings
from business_service.mcp_server import create_mcp
from business_service.rest_api import create_routes


class RequestBounds:
    """Bound requests before decoding; reject duplicate credentials and untrusted Origins."""

    def __init__(self, app: ASGIApp, allowed_origins: tuple[str, ...]) -> None:
        self.app = app
        self.allowed_origins = allowed_origins

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return
        headers = scope.get("headers", [])
        origins = [v.decode("latin-1") for k, v in headers if k.lower() == b"origin"]
        authorizations = [v for k, v in headers if k.lower() == b"authorization"]
        if origins and (len(origins) != 1 or origins[0] not in self.allowed_origins):
            await JSONResponse({"detail": "Origin not allowed."}, status_code=403)(
                scope, receive, send
            )
            return
        if len(authorizations) > 1:
            await JSONResponse(
                {"detail": "Authentication required."},
                status_code=401,
                headers={"WWW-Authenticate": "Bearer"},
            )(scope, receive, send)
            return
        body = bytearray()
        if scope["method"] == "POST":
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
            delivered = False

            async def buffered_receive() -> Message:
                nonlocal delivered
                if delivered:
                    return await receive()
                delivered = True
                return {"type": "http.request", "body": bytes(body), "more_body": False}

            await self.app(scope, buffered_receive, send)
            return
        await self.app(scope, receive, send)


def create_app(
    *,
    verifier: BusinessTokenVerifier | None = None,
    database: Database | None = None,
    environ: Mapping[str, str] | None = None,
) -> Starlette:
    """Create the resource API; construction performs no token or database requests."""
    env = os.environ if environ is None else environ
    if verifier is None:
        verifier = BusinessTokenVerifier(
            AuthSettings(
                tenant_id=env["BUSINESS_TENANT_ID"],
                audience=env["BUSINESS_AUDIENCE"],
                allowed_client_ids=frozenset(env["BUSINESS_ALLOWED_CLIENT_IDS"].split(",")),
                resource_url=env["BUSINESS_RESOURCE_URL"],
            )
        )
    db = database or Database(
        DatabaseSettings(
            dsn=env["BUSINESS_DATABASE_DSN"],
            managed_identity_client_id=env.get("BUSINESS_DATABASE_MI_CLIENT_ID") or None,
        )
    )
    api = BusinessAPI(db)
    resume_review_enabled = env.get("ORDER_RESOLUTION_NATIVE_RESUME_REVIEW_ENABLED", "false")
    if resume_review_enabled not in ("true", "false"):
        raise ValueError("Invalid native resume review configuration.")
    mcp = create_mcp(api, verifier, resume_review_enabled=resume_review_enabled == "true")
    hosts = [
        host.strip() for host in env.get("BUSINESS_ALLOWED_HOSTS", "localhost,127.0.0.1").split(",")
    ]
    origins = tuple(filter(None, env.get("BUSINESS_ALLOWED_ORIGINS", "").split(",")))
    if "*" in hosts or "*" in origins:
        raise ValueError("Explicit host/origin allowlists are required.")
    mcp_app = mcp.http_app(
        path="/mcp",
        json_response=True,
        stateless_http=True,
        allowed_hosts=hosts,
        allowed_origins=list(origins),
    )
    mcp_app.router.redirect_slashes = False

    @asynccontextmanager
    async def lifespan(app: Starlette) -> AsyncIterator[None]:
        try:
            async with mcp_app.lifespan(mcp_app):
                yield
        finally:
            db.close()

    app = Starlette(
        routes=[*create_routes(api, verifier), Mount("/", app=mcp_app)],
        middleware=[
            Middleware(TrustedHostMiddleware, allowed_hosts=hosts, www_redirect=False),
            Middleware(RequestBounds, allowed_origins=origins),
        ],
        lifespan=lifespan,
    )
    app.router.redirect_slashes = False
    return app
