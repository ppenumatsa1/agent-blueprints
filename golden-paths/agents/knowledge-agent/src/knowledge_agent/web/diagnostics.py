from __future__ import annotations

import json
import logging
import re
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from typing import Literal, TypedDict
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


class AnswerSummary(TypedDict):
    inspected: bool
    text_length: int
    finance_filename_matches: int | None
    hr_filename_matches: int | None
    native_citation_marker_count: int | None
    rendered_url_citation_count: int


def summarize_answer(
    text: str, rendered_citations: int, expected_titles: Mapping[str, Sequence[str]]
) -> AnswerSummary:
    inspected = len(text) <= 64 * 1024

    def matches(category: str) -> int | None:
        titles = expected_titles.get(category, ())
        if not inspected or not titles:
            return None
        return sum(
            bool(re.search(rf"(?<![\w.-]){re.escape(title)}(?![\w.-])", text, re.IGNORECASE))
            for title in set(titles)
        )

    return {
        "inspected": inspected,
        "text_length": len(text),
        "finance_filename_matches": matches("finance"),
        "hr_filename_matches": matches("hr"),
        "native_citation_marker_count": (
            len(re.findall(r"\u3010[0-9]+:[0-9]+\u2020[^\u3011\r\n]{1,256}\u3011", text))
            if inspected
            else None
        ),
        "rendered_url_citation_count": rendered_citations,
    }


@dataclass
class NativeDiagnostic:
    stage: NativeStage = "not_started"
    status: int | None = None
    required_action: str = "unknown"
    mcp_calls: list[McpCallSummary] | None = None
    answer: AnswerSummary | None = None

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
        "answer": diagnostic.answer if diagnostic else None,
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
