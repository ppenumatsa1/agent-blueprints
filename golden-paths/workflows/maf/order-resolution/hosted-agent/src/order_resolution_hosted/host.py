from __future__ import annotations

import json
import os
import threading
from collections.abc import Mapping
from typing import TYPE_CHECKING, Any
from urllib.parse import urlsplit
from uuid import UUID

from agent_framework.observability import enable_instrumentation
from agent_framework_foundry_hosting import (
    CheckpointStoreProvider,
    ResponsesHostServer,
    WorkflowTurn,
)
from azure.ai.agentserver.core import configure_observability as configure_agentserver_observability
from azure.ai.agentserver.responses import ResponsesServerOptions
from azure.identity import AzureAuthorityHosts

from .application import CallerContext, HostedApplication, load_application
from .azure_core_tracing import (
    assert_agentserver_startup_log_privacy_installed,
    assert_azure_core_tracing_privacy_installed,
    assert_foundry_storage_log_privacy_installed,
    install_agentserver_startup_log_privacy,
    install_azure_core_tracing_privacy,
    install_foundry_storage_log_privacy,
)
from .client import FRESH_REVIEW_OPERATION, FRESH_START_OPERATION
from .httpx_logging import (
    assert_httpx_logging_privacy_installed,
    install_httpx_logging_privacy,
)
from .httpx_tracing import HttpxPrivacyMeterProvider, HttpxPrivacyTracerProvider
from .identity_logging import (
    assert_identity_logging_privacy_installed,
    install_identity_logging_privacy,
)
from .observability import InvokeAgentSpanHook

if TYPE_CHECKING:
    from agent_framework import WorkflowCheckpoint


_PRIVACY_ENVIRONMENT = {
    "ENABLE_SENSITIVE_DATA": "false",
    "ENABLE_MESSAGE_EVENTS": "false",
    "OTEL_INSTRUMENTATION_GENAI_CAPTURE_MESSAGE_CONTENT": "false",
    # The pinned Responses instrumentor exports exception text even with content disabled.
    "AZURE_TRACING_GEN_AI_INSTRUMENT_RESPONSES_API": "false",
    "OTEL_INSTRUMENTATION_HTTP_CAPTURE_HEADERS_CLIENT_REQUEST": "",
    "OTEL_INSTRUMENTATION_HTTP_CAPTURE_HEADERS_CLIENT_RESPONSE": "",
    "OTEL_INSTRUMENTATION_HTTP_CAPTURE_HEADERS_SERVER_REQUEST": "",
    "OTEL_INSTRUMENTATION_HTTP_CAPTURE_HEADERS_SERVER_RESPONSE": "",
}
_INSTRUMENTATION_OPTIONS = {
    "azure_sdk": {"enabled": True},
    "fastapi": {
        "excluded_urls": r"^https?://[^/?#]+/healthz$",
    },
    "httpx": {"enabled": True},
    "openai_agents": {"enabled": False},
    "urllib": {"enabled": False},
}
_CHECKPOINT_TYPES = ("app.order_resolution.workflow:OrderResolutionDecision",)
_OBSERVABILITY_LOCK = threading.RLock()


def _install_logging_privacy() -> None:
    install_agentserver_startup_log_privacy()
    install_httpx_logging_privacy()
    install_identity_logging_privacy()
    install_foundry_storage_log_privacy()


def _assert_privacy_controls() -> None:
    assert_agentserver_startup_log_privacy_installed()
    assert_httpx_logging_privacy_installed()
    assert_identity_logging_privacy_installed()
    assert_foundry_storage_log_privacy_installed()
    assert_azure_core_tracing_privacy_installed()


def _configured_azure_hosts() -> tuple[str, ...]:
    hosts = {"169.254.169.254"}
    if not os.environ.get("AZURE_AUTHORITY_HOST"):
        hosts.add(AzureAuthorityHosts.AZURE_PUBLIC_CLOUD)
    for name in (
        "FOUNDRY_PROJECT_ENDPOINT",
        "IDENTITY_ENDPOINT",
        "MSI_ENDPOINT",
        "IMDS_ENDPOINT",
        "AZURE_AUTHORITY_HOST",
    ):
        value = os.environ.get(name)
        if not value:
            continue
        parsed = urlsplit(value)
        if (
            parsed.scheme not in ("http", "https")
            or not parsed.hostname
            or parsed.username is not None
            or parsed.password is not None
            or parsed.fragment
        ):
            raise ValueError(f"{name} must be an HTTP(S) endpoint without credentials or fragment.")
        hosts.add(parsed.hostname)
    return tuple(sorted(hosts))


def _configure_host_observability(
    *,
    connection_string: str | None = None,
    log_level: str | None = None,
    enable_sensitive_data: bool = False,
) -> HttpxPrivacyTracerProvider:
    del enable_sensitive_data
    with _OBSERVABILITY_LOCK:
        os.environ.update(_PRIVACY_ENVIRONMENT)
        _install_logging_privacy()
        allowed_hosts = _configured_azure_hosts()
        project_endpoint = os.environ.get("FOUNDRY_PROJECT_ENDPOINT")
        httpx_provider = HttpxPrivacyTracerProvider(
            allowed_hosts=allowed_hosts,
            foundry_project_endpoint=project_endpoint,
        )
        httpx_meter_provider = HttpxPrivacyMeterProvider()
        options = {
            **_INSTRUMENTATION_OPTIONS,
            "httpx": {
                **_INSTRUMENTATION_OPTIONS["httpx"],
                "meter_provider": httpx_meter_provider,
                "tracer_provider": httpx_provider,
            },
        }
        configure_agentserver_observability(
            connection_string=connection_string,
            log_level=log_level,
            enable_sensitive_data=False,
            instrumentation_options=options,
        )
        enable_instrumentation(
            enable_sensitive_data=False,
            enable_message_events=False,
            force=True,
        )
        install_azure_core_tracing_privacy(
            allowed_hosts=allowed_hosts,
            foundry_project_endpoint=project_endpoint,
        )
        _assert_privacy_controls()
        httpx_provider.assert_installed()
        return httpx_provider


def _caller(request: Any) -> CallerContext:
    scope = request.scope
    return CallerContext(
        user_id=scope.user_id or "",
        session_id=scope.session_id or "",
        call_id=scope.call_id or "",
    )


def _conversation(request: Any) -> str:
    value = request.conversation_id
    if not isinstance(value, str) or not value.strip() or len(value) > 256:
        raise PermissionError("An explicit Foundry conversation ID is required.")
    return value


def _start_case(text: str | None) -> UUID:
    if not text:
        raise ValueError("A JSON start command is required.")
    try:
        payload = json.loads(text)
        if not isinstance(payload, dict) or set(payload) != {"case_id"}:
            raise ValueError
        return UUID(payload["case_id"])
    except (TypeError, ValueError, json.JSONDecodeError) as exc:
        raise ValueError("The start command must contain exactly one valid case_id.") from exc


def _item_type(item: Any) -> str | None:
    return item.get("type") if isinstance(item, dict) else getattr(item, "type", None)


def _fresh_review(request: Any) -> bool:
    payload = getattr(request, "request", None)
    metadata = payload.get("metadata") if isinstance(payload, Mapping) else None
    return isinstance(metadata, Mapping) and metadata.get("operation") == FRESH_REVIEW_OPERATION


def _fresh_start(request: Any) -> dict[str, str] | None:
    payload = getattr(request, "request", None)
    metadata = payload.get("metadata") if isinstance(payload, Mapping) else None
    if not isinstance(metadata, Mapping) or metadata.get("operation") != FRESH_START_OPERATION:
        return None
    if (
        payload.get("store") is not True
        or payload.get("background") is not False
        or payload.get("conversation") is not None
        or request.conversation_id is not None
        or payload.get("previous_response_id") is not None
        or not isinstance(payload.get("input"), str)
    ):
        raise PermissionError("A delegated start requires a fresh synchronous stored response.")
    command = json.loads(payload["input"])
    if not isinstance(command, dict) or set(command) != {"case_id", "conversation_id"}:
        raise ValueError("A bound delegated start command is required.")
    _start_case(json.dumps({"case_id": command["case_id"]}))
    conversation = command["conversation_id"]
    if not isinstance(conversation, str) or not conversation.strip() or len(conversation) > 256:
        raise ValueError("A bound conversation ID is required.")
    return command


async def parse_turn(
    application: HostedApplication,
    request: Any,
) -> WorkflowTurn[Any]:
    start = _fresh_start(request)
    if start is not None:
        return WorkflowTurn(
            input=application.authorize_start(
                _caller(request), start["conversation_id"], UUID(start["case_id"])
            )
        )
    if _fresh_review(request):
        payload = request.request
        if (
            payload.get("store") is not False
            or payload.get("background") is not False
            or payload.get("conversation") is not None
            or request.conversation_id is not None
            or payload.get("previous_response_id") is not None
            or not isinstance(payload.get("input"), str)
        ):
            raise PermissionError("A fresh review must be a stateless synchronous command.")
        command = json.loads(payload["input"])
        if not isinstance(command, dict):
            raise ValueError("A JSON review command is required.")
        return WorkflowTurn(input=command)

    caller = _caller(request)
    conversation_id = _conversation(request)
    items = await request.get_input_items()
    reply_items = [
        item
        for item in items
        if _item_type(item) in ("function_call_output", "mcp_approval_response")
    ]
    if reply_items:
        if any(_item_type(item) != "function_call_output" for item in reply_items):
            raise PermissionError("Only structured workflow decision replies are accepted.")
        responses = await request.get_workflow_responses()
        normalized = {
            request_id: application.authorize_resume(
                caller,
                conversation_id,
                request_id,
                value,
            )
            for request_id, value in responses.items()
        }
        return WorkflowTurn(responses=normalized)

    case_id = _start_case(await request.get_input_text())
    workflow_input = application.authorize_start(caller, conversation_id, case_id)
    return WorkflowTurn(input=workflow_input)


def create_responses_server(
    application: HostedApplication | None = None,
) -> ResponsesHostServer:
    os.environ.update(_PRIVACY_ENVIRONMENT)
    _install_logging_privacy()
    application_lock = threading.RLock()
    application_prepared = False
    privacy_ready = False
    httpx_provider: HttpxPrivacyTracerProvider | None = None

    def resolve_application() -> HostedApplication:
        nonlocal application
        if application is None:
            with application_lock:
                if application is None:
                    application = load_application()
        return application

    def configure_observability(
        *,
        connection_string: str | None = None,
        log_level: str | None = None,
        enable_sensitive_data: bool = False,
    ) -> None:
        nonlocal application_prepared, privacy_ready, httpx_provider
        privacy_ready = False
        configured_httpx = _configure_host_observability(
            connection_string=connection_string,
            log_level=log_level,
            enable_sensitive_data=enable_sensitive_data,
        )
        with application_lock:
            if application_prepared:
                configured_httpx.assert_installed()
                httpx_provider = configured_httpx
                privacy_ready = True
                return
            resolved = resolve_application()
            prewarm = getattr(resolved, "prewarm", None)
            if callable(prewarm):
                prewarm()
            application_prepared = True
        configured_httpx.assert_installed()
        httpx_provider = configured_httpx
        privacy_ready = True

    async def parse_response(request: Any) -> WorkflowTurn[Any]:
        return await parse_turn(resolve_application(), request)

    def build_workflow(request: Any) -> Any:
        if _fresh_review(request):
            return resolve_application().build_review_workflow(_caller(request))
        start = _fresh_start(request)
        return resolve_application().build_workflow(
            _caller(request),
            start["conversation_id"] if start is not None else _conversation(request),
        )

    checkpoint_types = list(
        application.checkpoint_types if application is not None else _CHECKPOINT_TYPES
    )
    if os.environ.get("ORDER_RESOLUTION_NATIVE_RESUME_REVIEW_ENABLED") == "true":
        from .checkpoint_store import HostedApprovalCheckpointProvider

        def publish_checkpoint(caller: CallerContext, checkpoint: WorkflowCheckpoint) -> None:
            resolve_application().publish_checkpoint_approval(caller, checkpoint)

        checkpoint_provider = HostedApprovalCheckpointProvider(
            publish_checkpoint, allowed_checkpoint_types=checkpoint_types
        )
    else:
        checkpoint_provider = CheckpointStoreProvider(allowed_checkpoint_types=checkpoint_types)

    server = ResponsesHostServer(
        workflow=build_workflow,
        parse_response=parse_response,
        checkpoint_store_provider=checkpoint_provider,
        options=ResponsesServerOptions(
            create_span_hook=InvokeAgentSpanHook(),
            resilient_background=True,
        ),
        configure_observability=configure_observability,
    )
    if not privacy_ready or httpx_provider is None:
        raise RuntimeError("Host observability privacy configuration did not complete.")
    _assert_privacy_controls()
    httpx_provider.assert_installed()
    return server


def run() -> None:
    create_responses_server().run()
