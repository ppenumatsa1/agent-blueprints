"""Bounded, content-free summaries of native Foundry IQ MCP calls."""

from __future__ import annotations

import json
from collections.abc import Mapping, Sequence
from typing import Literal, TypedDict

MAX_ITEMS = 32
MAX_JSON_LENGTH = 65536
MAX_ARGUMENTS_LENGTH = 4096
_MISSING = object()


class McpCallSummary(TypedDict):
    kind: Literal["mcp_call", "truncated"]
    status: Literal["completed", "in_progress", "failed", "unknown"]
    server_matches: bool | None
    tool_matches: bool | None
    error_present: bool | None
    arguments_schema: Literal["valid", "invalid", "unknown"]
    output_type: Literal["string", "other", "missing"]
    output_length: int | None
    output_shape: Literal[
        "empty_array", "grounding_example_array", "other_array", "non_array", "unknown"
    ]
    array_length: int | None


def _field(item: object, key: str) -> object:
    if isinstance(item, Mapping):
        return item.get(key, _MISSING)
    return getattr(item, key, _MISSING)


def _parse(text: str, limit: int) -> object:
    if len(text) > limit:
        return _MISSING
    try:
        return json.loads(text)
    except (ValueError, RecursionError):
        return _MISSING


def _arguments(value: object) -> Literal["valid", "invalid", "unknown"]:
    if not isinstance(value, str):
        return "unknown"
    parsed = _parse(value, MAX_ARGUMENTS_LENGTH)
    if parsed is _MISSING:
        return "unknown"
    if not isinstance(parsed, dict) or set(parsed) != {"query_variants"}:
        return "invalid"
    variants = parsed["query_variants"]
    if (
        not isinstance(variants, list)
        or len(variants) != 1
        or not isinstance(variants[0], str)
        or len(variants[0]) > 400
    ):
        return "invalid"
    return "valid"


def _empty_summary(kind: Literal["mcp_call", "truncated"]) -> McpCallSummary:
    return {
        "kind": kind,
        "status": "unknown",
        "server_matches": None,
        "tool_matches": None,
        "error_present": None,
        "arguments_schema": "unknown",
        "output_type": "missing",
        "output_length": None,
        "output_shape": "unknown",
        "array_length": None,
    }


def summarize_mcp_calls(output_items: Sequence[object]) -> list[McpCallSummary]:
    """Return bounded metadata; never return tool output, arguments, or identifiers."""
    summaries: list[McpCallSummary] = []
    for item in output_items[:MAX_ITEMS]:
        if _field(item, "type") != "mcp_call":
            continue
        summary = _empty_summary("mcp_call")
        status = _field(item, "status")
        if status == "completed":
            summary["status"] = "completed"
        elif status == "in_progress":
            summary["status"] = "in_progress"
        elif status == "failed":
            summary["status"] = "failed"
        server = _field(item, "server_label")
        name = _field(item, "name")
        summary["server_matches"] = server == "knowledge" if isinstance(server, str) else None
        summary["tool_matches"] = (
            name == "knowledge_base_retrieve" if isinstance(name, str) else None
        )
        error = _field(item, "error")
        summary["error_present"] = None if error is _MISSING else error is not None
        summary["arguments_schema"] = _arguments(_field(item, "arguments"))
        output = _field(item, "output")
        if output is not _MISSING:
            summary["output_type"] = "string" if isinstance(output, str) else "other"
        if isinstance(output, str):
            summary["output_length"] = len(output)
            if (
                summary["status"] == "completed"
                and summary["server_matches"] is True
                and summary["tool_matches"] is True
                and summary["error_present"] is False
            ):
                parsed = _parse(output, MAX_JSON_LENGTH)
                if isinstance(parsed, list):
                    summary["array_length"] = len(parsed)
                    if not parsed:
                        summary["output_shape"] = "empty_array"
                    elif all(
                        isinstance(record, dict)
                        and set(record) == {"ref_id", "title", "terms", "content"}
                        and all(isinstance(value, str) for value in record.values())
                        for record in parsed
                    ):
                        summary["output_shape"] = "grounding_example_array"
                    else:
                        summary["output_shape"] = "other_array"
                elif parsed is not _MISSING:
                    summary["output_shape"] = "non_array"
        summaries.append(summary)
    if len(output_items) > MAX_ITEMS:
        summaries.append(_empty_summary("truncated"))
    return summaries
