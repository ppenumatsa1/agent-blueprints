"""Call allowlisted business tools in the current delegated Foundry invocation."""

from __future__ import annotations

import asyncio
import json
import os
import re
import ssl
from builtins import ExceptionGroup
from contextlib import AsyncExitStack, nullcontext
from typing import Annotated
from urllib.parse import parse_qsl, urlsplit
from uuid import UUID, uuid4

from anyio import BrokenResourceError, EndOfStream
from pydantic import BaseModel, ConfigDict, Field, ValidationError

from .tracing import record_toolbox_failure, review_phase

_NAME = re.compile(r"[A-Za-z0-9._-]{1,128}")
_LABEL = re.compile(r"[A-Za-z0-9_-]{1,128}")
_ORDER = re.compile(r"[A-Za-z0-9._:-]{1,128}")
_SCOPE = "https://ai.azure.com/.default"
_MAX_RESPONSE_BYTES = 8192
_TOOLS = frozenset({"verify_resume_review", "get_order_summary", "get_payment_summary"})


class _OrderSummary(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    order_id: Annotated[str, Field(min_length=1, max_length=128)]
    status: Annotated[str, Field(min_length=1, max_length=128)]
    customer_name: Annotated[str, Field(min_length=1, max_length=256)]


class _PaymentSummary(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    order_id: Annotated[str, Field(min_length=1, max_length=128)]
    status: Annotated[str, Field(min_length=1, max_length=128)]
    captured_minor: Annotated[int, Field(ge=0)]
    refunded_minor: Annotated[int, Field(ge=0)]
    currency: Annotated[str, Field(pattern=r"^[A-Z]{3}$")]
    fake_reference: Annotated[str, Field(min_length=1, max_length=256)]


def _case_id(value: str) -> str:
    try:
        return str(UUID(value))
    except (ValueError, TypeError, AttributeError):
        raise ValueError("The case ID is invalid.") from None


def _endpoint(tool: str = "verify_resume_review") -> str:
    project = urlsplit(os.environ.get("FOUNDRY_PROJECT_ENDPOINT", "").strip())
    endpoint = os.environ.get("TOOLBOX_ENDPOINT", "").strip()
    if tool == "get_order_summary":
        endpoint = os.environ.get("TOOLBOX_ORDER_ENDPOINT", endpoint).strip()
    target = urlsplit(endpoint)
    project_segments = project.path.strip("/").split("/")
    prefix = project.path.rstrip("/") + "/toolboxes/"
    suffix = target.path.removeprefix(prefix).split("/")
    try:
        port = project.port
    except ValueError:
        raise ValueError("The Foundry project endpoint is invalid.") from None
    if (
        project.scheme != "https"
        or not project.hostname
        or re.fullmatch(r"[A-Za-z0-9.-]+", project.hostname) is None
        or port not in (None, 443)
        or len(endpoint) > 2048
        or project.username is not None
        or project.password is not None
        or project.query
        or project.fragment
        or len(project_segments) != 3
        or project_segments[:2] != ["api", "projects"]
        or _NAME.fullmatch(project_segments[2]) is None
        or project_segments[2] in {".", ".."}
        or project.path
        not in {
            "/" + "/".join(project_segments),
            "/" + "/".join(project_segments) + "/",
        }
        or target.scheme != "https"
        or target.netloc != project.netloc
        or target.username is not None
        or target.password is not None
        or target.fragment
        or not target.path.startswith(prefix)
        or len(suffix) not in (2, 4)
        or suffix[-1] != "mcp"
        or _NAME.fullmatch(suffix[0]) is None
        or suffix[0] in {".", ".."}
        or (
            len(suffix) == 4
            and (
                suffix[1] != "versions"
                or _NAME.fullmatch(suffix[2]) is None
                or suffix[2] in {".", ".."}
            )
        )
    ):
        raise ValueError(
            "The Toolbox endpoint must belong to the configured Foundry project."
        )
    try:
        query = parse_qsl(target.query, keep_blank_values=True, strict_parsing=True)
    except ValueError:
        raise ValueError("The Toolbox endpoint query is invalid.") from None
    if query != [("api-version", "v1")]:
        raise ValueError("The Toolbox endpoint query is invalid.")
    return endpoint


def _server_label(tool: str) -> str:
    label = os.environ.get("TOOLBOX_BUSINESS_SERVER_LABEL", "")
    if tool == "get_order_summary":
        label = os.environ.get("TOOLBOX_ORDER_SERVER_LABEL", label)
    if _LABEL.fullmatch(label) is None:
        raise ValueError("The Toolbox business server label is required and must be valid.")
    return label


def validate_toolbox_configuration() -> None:
    _endpoint()
    _endpoint("get_order_summary")
    _server_label("verify_resume_review")
    _server_label("get_order_summary")


async def _call_tool(tool: str, request: dict, caller: tuple[str, str, str]):
    from azure.ai.agentserver.core import get_request_context
    from azure.core.exceptions import AzureError
    from azure.identity import ManagedIdentityCredential, get_bearer_token_provider
    import httpx
    from mcp import ClientSession
    from mcp.client.streamable_http import streamable_http_client
    from mcp.shared.exceptions import McpError

    phase = review_phase if tool == "verify_resume_review" else lambda _name: nullcontext()
    if tool not in _TOOLS:
        raise ValueError("The requested Toolbox tool is not allowed.")
    endpoint = _endpoint(tool)
    label = _server_label(tool)

    def platform_headers():
        context = get_request_context()
        if (
            any(not isinstance(value, str) or not value for value in caller)
            or (context.user_id, context.session_id, context.call_id) != caller
        ):
            raise PermissionError(
                "The current Foundry request context does not match the caller."
            )
        headers = context.platform_headers()
        if headers != {"x-agent-foundry-call-id": caller[2]}:
            raise PermissionError(
                "The current Foundry request has no delegated call context."
            )
        return headers

    with phase("toolbox_context"):
        headers = platform_headers()
    headers["Foundry-Features"] = "Toolboxes=V1Preview"
    credential = ManagedIdentityCredential(client_id=os.environ.get("AZURE_CLIENT_ID"))
    token_provider = get_bearer_token_provider(credential, _SCOPE)

    class _BearerAuth(httpx.Auth):
        async def async_auth_flow(self, request):
            with phase("toolbox_token"):
                token = await asyncio.to_thread(token_provider)
            request.headers["Authorization"] = f"Bearer {token}"
            yield request

    expected_errors = (
        AzureError,
        httpx.HTTPError,
        McpError,
        BrokenResourceError,
        EndOfStream,
        json.JSONDecodeError,
        ValidationError,
        OSError,
        RuntimeError,
        TimeoutError,
    )
    error_message = (
        "The delegated review verification failed."
        if tool == "verify_resume_review"
        else "The delegated business read failed."
    )
    try:
        async with asyncio.timeout(30):
            async with httpx.AsyncClient(
                auth=_BearerAuth(),
                headers=headers,
                timeout=10,
                trust_env=False,
                verify=ssl.create_default_context(
                    cafile=os.environ.get("SSL_CERT_FILE") or None,
                ),
            ) as http_client:
                async with AsyncExitStack() as stack:
                    with phase("toolbox_transport"):
                        streams = await stack.enter_async_context(
                            streamable_http_client(endpoint, http_client=http_client)
                        )
                        session = await stack.enter_async_context(
                            ClientSession(streams[0], streams[1])
                        )
                    with phase("toolbox_initialize"):
                        await session.initialize()
                    with phase("toolbox_call"):
                        result = await session.call_tool(
                            f"{label}___{tool}", {"request": request}
                        )
    except ExceptionGroup as group:
        if tool == "verify_resume_review":
            record_toolbox_failure(group)
        _, unexpected = group.split(expected_errors)
        if unexpected is not None:
            raise unexpected from None
        raise RuntimeError(error_message) from None
    except expected_errors as error:
        if tool == "verify_resume_review":
            record_toolbox_failure(error)
        raise RuntimeError(error_message) from None
    finally:
        credential.close()
    with phase("toolbox_context_after"):
        platform_headers()
    return result


async def verify_delegated_review(
    *,
    case_id: str,
    handle: str,
    proposal_version: int,
    decision: str,
    caller_user_id: str,
    caller_session_id: str,
    caller_call_id: str,
) -> None:
    """Verify this exact decision; this operation never claims or resumes it."""
    case = _case_id(case_id)
    if (
        not isinstance(handle, str)
        or not 1 <= len(handle) <= 256
        or type(proposal_version) is not int
        or not 1 <= proposal_version <= 2_147_483_647
        or decision not in ("approved", "rejected")
    ):
        raise ValueError("The review decision is invalid.")
    result = await _call_tool(
        "verify_resume_review",
        {
            "case_id": case,
            "handle": handle,
            "proposal_version": proposal_version,
            "decision": decision,
        },
        (caller_user_id, caller_session_id, caller_call_id),
    )
    with review_phase("toolbox_result"):
        content = result.structuredContent
        if (
            result.isError is not False
            or type(content) is not dict
            or set(content) != {"authorized"}
            or content["authorized"] is not True
        ):
            raise PermissionError("The delegated review was not authorized.")


async def _read_summary(
    tool: str,
    *,
    case_id: str,
    order_id: str,
    caller_user_id: str,
    caller_session_id: str,
    caller_call_id: str,
) -> dict:
    case = _case_id(case_id)
    if not isinstance(order_id, str) or _ORDER.fullmatch(order_id) is None:
        raise ValueError("The order ID is invalid.")
    result = await _call_tool(
        tool,
        {"case_id": case, "order_id": order_id, "run_id": uuid4().hex},
        (caller_user_id, caller_session_id, caller_call_id),
    )
    if result.isError is not False or type(result.structuredContent) is not dict:
        raise PermissionError("The delegated business read was not authorized.")
    content = result.structuredContent
    try:
        size = len(
            json.dumps(content, allow_nan=False, separators=(",", ":")).encode("utf-8")
        )
    except (TypeError, ValueError, UnicodeEncodeError):
        raise ValueError("The delegated business response is invalid.") from None
    if size > _MAX_RESPONSE_BYTES:
        raise ValueError("The delegated business response exceeds the size limit.")
    response_type = _OrderSummary if tool == "get_order_summary" else _PaymentSummary
    try:
        summary = response_type.model_validate(content)
    except ValidationError:
        raise ValueError("The delegated business response is invalid.") from None
    if summary.order_id != order_id:
        raise ValueError("The delegated business response has a different order.")
    return summary.model_dump()


async def get_order_summary(
    *,
    case_id: str,
    order_id: str,
    caller_user_id: str,
    caller_session_id: str,
    caller_call_id: str,
) -> dict:
    """Read the order for an independently authorized case and order binding."""
    return await _read_summary(
        "get_order_summary",
        case_id=case_id,
        order_id=order_id,
        caller_user_id=caller_user_id,
        caller_session_id=caller_session_id,
        caller_call_id=caller_call_id,
    )


async def get_payment_summary(
    *,
    case_id: str,
    order_id: str,
    caller_user_id: str,
    caller_session_id: str,
    caller_call_id: str,
) -> dict:
    """Read payment for an independently authorized case and order binding."""
    return await _read_summary(
        "get_payment_summary",
        case_id=case_id,
        order_id=order_id,
        caller_user_id=caller_user_id,
        caller_session_id=caller_session_id,
        caller_call_id=caller_call_id,
    )
