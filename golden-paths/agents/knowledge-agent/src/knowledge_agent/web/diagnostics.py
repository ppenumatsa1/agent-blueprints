from __future__ import annotations

import json
import logging
import re
from dataclasses import dataclass
from typing import Literal
from uuid import uuid4

from django.conf import settings
from openai import APIStatusError

from knowledge_agent.iq_diagnostics import McpCallSummary

logger = logging.getLogger(__name__)

NativeStage = Literal["not_started", "conversations_create", "responses_create"]
_STAGES = {"not_started", "conversations_create", "responses_create"}
_ACTIONS = {
    "Microsoft.CognitiveServices/accounts/AIServices/agents/read",
    "Microsoft.CognitiveServices/accounts/AIServices/agents/write",
    "Microsoft.CognitiveServices/accounts/AIServices/endpoints/interact/action",
    "Microsoft.CognitiveServices/accounts/OpenAI/responses/read",
    "Microsoft.CognitiveServices/accounts/OpenAI/responses/write",
}


@dataclass
class NativeDiagnostic:
    stage: NativeStage = "not_started"
    status: int | None = None
    required_action: str = "unknown"
    mcp_calls: list[McpCallSummary] | None = None

    def capture(self, error: APIStatusError) -> None:
        status = error.status_code
        self.status = status if type(status) is int and 400 <= status <= 599 else None
        body = error.body
        if not isinstance(body, dict):
            return
        messages = [body.get("message")]
        nested = body.get("error")
        if isinstance(nested, dict):
            messages.append(nested.get("message"))
        matched = {
            action
            for action in _ACTIONS
            if any(
                isinstance(message, str)
                and re.search(rf"(?<![a-zA-Z0-9_./]){re.escape(action)}(?![a-zA-Z0-9_./])", message)
                for message in messages
            )
        }
        self.required_action = next(iter(matched)) if len(matched) == 1 else "unknown"


def new_correlation() -> str:
    return uuid4().hex


def record_unverified(correlation: str, diagnostic: NativeDiagnostic | None = None) -> None:
    revision = settings.MCP_DIAGNOSTIC_REVISION
    if not isinstance(revision, str) or not re.fullmatch(r"[a-zA-Z0-9._-]{1,128}", revision):
        revision = "unknown"
    status = diagnostic.status if diagnostic else None
    if type(status) is not int or not 400 <= status <= 599:
        status = None
    record = {
        "event": "mcp_diagnostic",
        "correlation": correlation,
        "revision": revision,
        "tool_type": "unknown",
        "tool_status": "unknown",
        "parse_valid": False,
        "result_count": None,
        "reference_count": None,
        "error_category": "not_inspected",
        "mcp_calls": diagnostic.mcp_calls if diagnostic else None,
        "native_stage": (
            diagnostic.stage if diagnostic and diagnostic.stage in _STAGES else "not_started"
        ),
        "upstream_status": status,
        "required_action": (
            diagnostic.required_action
            if diagnostic and diagnostic.required_action in _ACTIONS
            else "unknown"
        ),
    }
    if status is not None:
        record["error_category"] = {
            401: "authentication",
            403: "permission_denied",
            404: "not_found",
            429: "rate_limited",
        }.get(status, "upstream_error")
    logger.info("%s", json.dumps(record, separators=(",", ":")))
