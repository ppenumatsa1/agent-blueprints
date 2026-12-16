"""Native Responses adapter for the application-owned LangGraph workflow."""

import asyncio
import json
import logging
import os
from contextlib import AsyncExitStack
from functools import partial

import httpx
from azure.ai.agentserver.core import get_request_context
from azure.ai.agentserver.responses import ResponsesAgentServerHost, ResponsesServerOptions, TextResponse
from azure.identity.aio import ManagedIdentityCredential

from .business import BusinessClient, Caller, validate_business_settings
from .checkpoints import CheckpointDatabase, open_checkpoint_saver
from .protocol import parse_turn
from .privacy import configure_privacy_observability, install_logging_privacy
from .recovery import RecoveryClient, RecoveryWorker
from .runtime import OrderResolutionRuntime
from .toolbox import (
    get_order_summary,
    get_payment_summary,
    validate_toolbox_configuration,
    verify_delegated_review,
)
from .tracing import SafeInvokeHook, TraceParentMiddleware, review_phase

logger = logging.getLogger(__name__)


def _environment(name: str) -> str:
    value = os.environ.get(name, "").strip()
    if not value:
        raise ValueError(f"{name} must be configured.")
    return value


def _host_mode() -> str:
    mode = os.environ.get("ORDER_RESOLUTION_HOST_MODE", "workflow")
    if mode not in ("workflow", "bootstrap"):
        raise ValueError("ORDER_RESOLUTION_HOST_MODE must be workflow or bootstrap.")
    return mode


def _database() -> CheckpointDatabase:
    return CheckpointDatabase(
        host=_environment("ORDER_RESOLUTION_CHECKPOINT_HOST"),
        database=_environment("ORDER_RESOLUTION_CHECKPOINT_DATABASE"),
        user=_environment("ORDER_RESOLUTION_CHECKPOINT_USER"),
        ca_file=_environment("ORDER_RESOLUTION_CHECKPOINT_CA_FILE"),
        client_id=os.environ.get("AZURE_CLIENT_ID") or None,
        port=int(os.environ.get("ORDER_RESOLUTION_CHECKPOINT_PORT", "5432")),
    )


def validate_environment() -> None:
    if _host_mode() == "bootstrap":
        return
    _database()
    validate_business_settings(
        _environment("ORDER_RESOLUTION_API_ENDPOINT"),
        _environment("ORDER_RESOLUTION_API_SCOPE"),
    )
    validate_toolbox_configuration()


class BootstrapBoundary:
    """Keep the bootstrap version inert before the SDK accepts request state."""

    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] == "websocket":
            await send({"type": "websocket.close", "code": 1008})
            return
        if scope["type"] == "http" and (
            scope["method"] != "GET" or scope["path"] != "/readiness"
        ):
            body = b'{"error":"Order Resolution bootstrap does not accept invocations."}'
            await send({
                "type": "http.response.start",
                "status": 503,
                "headers": [
                    (b"content-type", b"application/json"),
                    (b"content-length", str(len(body)).encode("ascii")),
                    (b"cache-control", b"no-store"),
                ],
            })
            await send({"type": "http.response.body", "body": body})
            return
        await self.app(scope, receive, send)


async def _run_recovery() -> None:
    async with ManagedIdentityCredential(client_id=os.environ.get("AZURE_CLIENT_ID") or None) as credential:
        async with httpx.AsyncClient(trust_env=False, follow_redirects=False) as client:
            worker = RecoveryWorker(
                RecoveryClient(
                    _environment("ORDER_RESOLUTION_API_ENDPOINT"),
                    _environment("ORDER_RESOLUTION_API_SCOPE"),
                    credential,
                    client,
                ),
                partial(open_checkpoint_saver, _database()),
            )
            await worker.run()


class RecoveryLifecycle:
    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] != "lifespan":
            await self.app(scope, receive, send)
            return
        task = None

        async def receive_with_shutdown():
            nonlocal task
            message = await receive()
            if message["type"] == "lifespan.shutdown" and task is not None:
                task.cancel()
                try:
                    await task
                except asyncio.CancelledError:
                    pass
                task = None
            return message

        async def send_with_startup(message):
            nonlocal task
            if message["type"] == "lifespan.startup.complete":
                task = asyncio.create_task(_run_recovery(), name="order-resolution-review-recovery")
                task.add_done_callback(_report_recovery_exit)
            await send(message)

        try:
            await self.app(scope, receive_with_shutdown, send_with_startup)
        finally:
            if task is not None:
                task.cancel()
                try:
                    await task
                except asyncio.CancelledError:
                    pass


def _report_recovery_exit(task) -> None:
    if not task.cancelled():
        error = task.exception()
        if error is not None:
            logger.error("Review recovery worker stopped (%s).", type(error).__name__)
        else:
            logger.error("Review recovery worker stopped unexpectedly.")


async def _run_turn(request, context):
    with review_phase("caller_context"):
        platform = get_request_context()
        caller = Caller(platform.user_id, platform.session_id, platform.call_id)
    with review_phase("parse"):
        operation, command = parse_turn(request, context.conversation_id)
    with review_phase("configuration"):
        database = _database()
    caller_args = {
        "caller_user_id": caller.user_id,
        "caller_session_id": caller.session_id,
        "caller_call_id": caller.call_id,
    }

    async def read_summary(case_id, conversation_id, order_id, intent):
        tool = {"order_summary": get_order_summary, "payment_summary": get_payment_summary}[intent]
        await tool(case_id=case_id, order_id=order_id, **caller_args)

    async def verify_review(decision):
        await verify_delegated_review(
            case_id=str(decision.case_id),
            handle=decision.handle,
            proposal_version=decision.proposal_version,
            decision=decision.decision,
            **caller_args,
        )

    async with AsyncExitStack() as stack:
        with review_phase("client_setup"):
            credential = await stack.enter_async_context(
                ManagedIdentityCredential(client_id=os.environ.get("AZURE_CLIENT_ID") or None)
            )
            client = await stack.enter_async_context(
                httpx.AsyncClient(trust_env=False, follow_redirects=False)
            )
            services = BusinessClient(
                _environment("ORDER_RESOLUTION_API_ENDPOINT"),
                _environment("ORDER_RESOLUTION_API_SCOPE"),
                credential,
                caller,
                client,
                read_summary,
            )
            runtime = OrderResolutionRuntime(
                services, partial(open_checkpoint_saver, database), verify_review, observe=True
            )
        if operation == "start":
            return await runtime.start(command["case_id"], command["conversation_id"])
        return await runtime.review(command)


def create_host() -> ResponsesAgentServerHost:
    mode = _host_mode()
    install_logging_privacy()
    privacy_ready = False

    def configure(**kwargs):
        nonlocal privacy_ready
        configure_privacy_observability(**kwargs)
        privacy_ready = True

    app = ResponsesAgentServerHost(
        options=ResponsesServerOptions(create_span_hook=SafeInvokeHook()),
        configure_observability=configure,
    )
    if not privacy_ready:
        raise RuntimeError("The required observability privacy controls are unavailable.")
    install_logging_privacy()
    app.add_middleware(TraceParentMiddleware)
    if mode == "bootstrap":
        app.add_middleware(BootstrapBoundary)
        logger.warning("Order Resolution bootstrap mode: invocations and recovery are disabled.")
    else:
        app.add_middleware(RecoveryLifecycle)

    @app.response_handler
    async def handle(request, context, cancellation_signal):
        try:
            outcome = await _run_turn(request, context)
        except Exception as exc:
            # The SDK boundary must not serialize callback, token, or handle details.
            logger.error("Order Resolution turn failed (%s).", type(exc).__name__)
            raise RuntimeError("The Order Resolution turn failed.") from None
        return TextResponse(context, request, text=json.dumps(outcome, separators=(",", ":")))

    return app
