"""Bounded, content-free summaries of native Foundry IQ MCP calls."""

from __future__ import annotations

import json
from collections.abc import Mapping, Sequence
from typing import Literal, TypedDict, TypeGuard

MAX_ITEMS = 32
MAX_JSON_LENGTH = 65536
MAX_ARGUMENTS_LENGTH = 4096
MAX_RECORDS = 128
MAX_BLOCKS = 16
MAX_STRUCTURE_ITEMS = 64
_MISSING = object()
Collection = Literal["finance", "hr", "operations"]
_COLLECTIONS: tuple[Collection, ...] = ("finance", "hr", "operations")
_SOURCE_FIELDS = (
    "ref_id",
    "title",
    "terms",
    "content",
    "id",
    "metadata_spo_item_name",
    "metadata_spo_item_weburi",
    "chunk_id",
    "chunk",
    "item_url",
    "page_from",
    "page_to",
)
_STRUCTURE_FIELDS = frozenset(
    (
        *_SOURCE_FIELDS,
        "result",
        "type",
        "text",
        "annotations",
        "_meta",
        "structuredContent",
        "response",
        "activity",
        "references",
        "role",
        "isError",
        "error",
        "code",
        "message",
        "activitySource",
        "docKey",
        "sourceData",
        "citationUrl",
        "knowledgeSourceName",
        "documents",
        "url",
        "metadata",
        "knowledgeSourceIndex",
    )
)
JsonType = Literal["missing", "null", "object", "array", "string", "other"]
PayloadPath = Literal[
    "direct",
    "result",
    "content_text",
    "structured_content",
    "result_content_text",
    "result_structured_content",
    "unknown",
]


class McpCallSummary(TypedDict):
    kind: Literal["mcp_call", "truncated"]
    status: Literal["completed", "in_progress", "failed", "unknown"]
    server_matches: bool | None
    tool_matches: bool | None
    error_present: bool | None
    arguments_schema: Literal["valid", "invalid", "unknown"]
    output_type: Literal["string", "other", "missing"]
    output_length: int | None
    output_whitespace_only: bool | None
    output_shape: Literal[
        "empty_array",
        "grounding_example_array",
        "semantic_grounding_array",
        "other_array",
        "non_array",
        "unknown",
    ]
    array_length: int | None
    root_type: JsonType
    result_type: JsonType
    content_type: JsonType
    structured_content_type: JsonType
    response_type: JsonType
    activity_type: JsonType
    references_type: JsonType
    root_is_exact_text_content: bool | None
    text_json_root_type: JsonType
    text_array_length: int | None
    text_array_object_count: int | None
    text_array_field_types: dict[str, dict[str, int]]
    output_structure: list[str]
    structure_truncated: bool
    payload_path: PayloadPath
    parsed_contract: Literal[
        "grounding_array", "retrieve_response", "named_agent_documents", "unknown"
    ]
    embedded_error_present: bool | None
    error_category: Literal["explicit_error", "tool_error", "activity_error", "unknown"]
    content_block_count: int | None
    grounding_record_count: int | None
    reference_count: int | None
    activity_count: int | None
    finance_title_matches: int | None
    hr_title_matches: int | None
    unmatched_title_records: int | None
    records_by_source_index: dict[str, int] | None
    records_by_title_group: dict[str, int] | None
    retrieve_url_field_presence: dict[str, int] | None
    inspection_truncated: bool


def _field(item: object, key: str) -> object:
    if isinstance(item, Mapping):
        return item.get(key, _MISSING)
    return getattr(item, key, _MISSING)


def _parse(text: str, limit: int) -> object:
    if len(text) > limit:
        return _MISSING
    try:
        return json.loads(text, object_pairs_hook=_unique_keys, parse_constant=_invalid_constant)
    except (ValueError, RecursionError):
        return _MISSING


def diagnostic_json_object(value: object) -> dict[str, object] | None:
    if not isinstance(value, str):
        return None
    parsed = _parse(value, MAX_JSON_LENGTH)
    return parsed if isinstance(parsed, dict) else None


def diagnostic_json_value(value: object, limit: int = MAX_JSON_LENGTH) -> tuple[bool, object]:
    if not isinstance(value, str):
        return False, None
    parsed = _parse(value, limit)
    return (False, None) if parsed is _MISSING else (True, parsed)


def _unique_keys(pairs: list[tuple[str, object]]) -> dict[str, object]:
    result: dict[str, object] = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("Duplicate JSON member")
        result[key] = value
    return result


def _invalid_constant(value: str) -> object:
    raise ValueError("Non-JSON constant")


def _json_type(value: object) -> JsonType:
    if value is _MISSING:
        return "missing"
    if value is None:
        return "null"
    if isinstance(value, dict):
        return "object"
    if isinstance(value, list):
        return "array"
    if isinstance(value, str):
        return "string"
    return "other"


def _is_grounding(value: object) -> TypeGuard[list[dict[str, str]]]:
    # Search emits ref_id plus the configured semantic/source fields, not always
    # the title/terms/content field names used in its documentation example.
    return (
        isinstance(value, list)
        and len(value) <= MAX_RECORDS
        and all(
            isinstance(record, dict)
            and "ref_id" in record
            and bool({"title", "content", "metadata_spo_item_name"} & set(record))
            and set(record)
            <= {"ref_id", "title", "terms", "content", "id", "metadata_spo_item_name"}
            and all(isinstance(field, str) for field in record.values())
            for record in value
        )
    )


def _text_payload(content: object) -> object:
    if (
        not isinstance(content, list)
        or len(content) != 1
        or not isinstance(content[0], dict)
        or content[0].get("type") != "text"
        or not isinstance(content[0].get("text"), str)
    ):
        return _MISSING
    return _parse(content[0]["text"], MAX_JSON_LENGTH)


def _observe_text_content(value: object, summary: McpCallSummary) -> None:
    if value is _MISSING:
        return
    exact = (
        isinstance(value, dict)
        and value.get("type") == "text"
        and isinstance(value.get("text"), str)
        and not set(value) - {"type", "text", "annotations", "_meta"}
        and all(isinstance(value[key], dict) for key in ("annotations", "_meta") if key in value)
    )
    summary["root_is_exact_text_content"] = exact
    if not exact or not isinstance(value, dict):
        return
    # Shape observation only: this must not normalize or admit a grounding payload.
    inner = _parse(value["text"], MAX_JSON_LENGTH)
    summary["text_json_root_type"] = _json_type(inner)
    if not isinstance(inner, list):
        return
    summary["text_array_length"] = len(inner)
    if len(inner) > MAX_RECORDS:
        summary["inspection_truncated"] = True
        return
    records = [record for record in inner if isinstance(record, dict)]
    summary["text_array_object_count"] = len(records)
    for field in _SOURCE_FIELDS:
        counts: dict[str, int] = {}
        for record in records:
            kind = _json_type(record.get(field, _MISSING))
            counts[kind] = counts.get(kind, 0) + 1
        summary["text_array_field_types"][field] = counts


def _observe_structure(value: object, summary: McpCallSummary) -> None:
    def visit(item: object, path: str, depth: int) -> None:
        if len(summary["output_structure"]) >= MAX_STRUCTURE_ITEMS:
            summary["structure_truncated"] = True
            return
        kind = _json_type(item)
        suffix = f"[{len(item)}]" if isinstance(item, list) else ""
        summary["output_structure"].append(f"{path}:{kind}{suffix}")
        if depth >= 4:
            if isinstance(item, (dict, list)) and item:
                summary["structure_truncated"] = True
            return
        if isinstance(item, dict):
            for index, (key, child) in enumerate(item.items()):
                if index >= MAX_BLOCKS:
                    summary["structure_truncated"] = True
                    break
                label = key if key in _STRUCTURE_FIELDS else "redacted_key"
                visit(child, f"{path}.{label}", depth + 1)
        elif isinstance(item, list):
            for child in item[:2]:
                visit(child, f"{path}[*]", depth + 1)
            if len(item) > 2:
                summary["structure_truncated"] = True

    if value is not _MISSING:
        visit(value, "$", 0)


def _embedded_error(value: object, summary: McpCallSummary, depth: int = 0) -> bool:
    if depth > 4 or not isinstance(value, dict):
        return False
    if value.get("error") is not None:
        summary["error_category"] = "explicit_error"
        return True
    if value.get("isError") is True:
        summary["error_category"] = "tool_error"
        return True
    activities = value.get("activity")
    if isinstance(activities, list):
        if len(activities) > MAX_RECORDS:
            summary["inspection_truncated"] = True
        for activity in activities[:MAX_RECORDS]:
            if isinstance(activity, dict) and activity.get("error") is not None:
                summary["error_category"] = "activity_error"
                return True
    for key in ("result", "structuredContent"):
        if _embedded_error(value.get(key), summary, depth + 1):
            return True
    content = value.get("content")
    if isinstance(content, list):
        if len(content) > MAX_BLOCKS:
            summary["inspection_truncated"] = True
        for block in content[:MAX_BLOCKS]:
            if (
                isinstance(block, dict)
                and block.get("type") == "text"
                and isinstance(block.get("text"), str)
                and _embedded_error(_parse(block["text"], MAX_JSON_LENGTH), summary, depth + 1)
            ):
                return True
    response = value.get("response")
    if isinstance(response, list):
        if len(response) > MAX_BLOCKS:
            summary["inspection_truncated"] = True
        for message in response[:MAX_BLOCKS]:
            if _embedded_error(message, summary, depth + 1):
                return True
    return False


def _normalize(value: object, summary: McpCallSummary) -> object:
    summary["root_type"] = _json_type(value)
    summary["payload_path"] = "direct"
    if not isinstance(value, dict):
        if isinstance(value, list) and len(value) > MAX_RECORDS:
            summary["inspection_truncated"] = True
        return value
    summary["result_type"] = _json_type(value.get("result", _MISSING))
    wrapped = "result" in value
    if wrapped:
        if not isinstance(value["result"], dict) or set(value) - {
            "result",
            "jsonrpc",
            "id",
            "_meta",
        }:
            return _MISSING
        value = value["result"]
        summary["payload_path"] = "result"
    if not isinstance(value, dict):
        return _MISSING
    summary["content_type"] = _json_type(value.get("content", _MISSING))
    summary["structured_content_type"] = _json_type(value.get("structuredContent", _MISSING))
    if "isError" in value and value["isError"] is not False:
        return _MISSING
    if "content" not in value and "structuredContent" not in value:
        return value
    if set(value) - {"content", "structuredContent", "isError", "_meta"}:
        return _MISSING
    content = value.get("content", _MISSING)
    if isinstance(content, list):
        summary["content_block_count"] = len(content)
        if len(content) > MAX_BLOCKS:
            summary["inspection_truncated"] = True
            return _MISSING
    text = _text_payload(content)
    if "structuredContent" in value:
        structured = value["structuredContent"]
        if not isinstance(structured, dict):
            return _MISSING
        if content is not _MISSING:
            try:
                if text != structured:
                    return _MISSING
            except RecursionError:
                return _MISSING
        summary["payload_path"] = "result_structured_content" if wrapped else "structured_content"
        return structured
    summary["payload_path"] = "result_content_text" if wrapped else "content_text"
    return text


def _retrieve_records(value: object, summary: McpCallSummary) -> object:
    if not isinstance(value, dict):
        return _MISSING
    summary["response_type"] = _json_type(value.get("response", _MISSING))
    summary["activity_type"] = _json_type(value.get("activity", _MISSING))
    summary["references_type"] = _json_type(value.get("references", _MISSING))
    if set(value) - {"response", "activity", "references"}:
        return _MISSING
    response = value.get("response")
    if not isinstance(response, list) or len(response) != 1:
        return _MISSING
    message = response[0]
    if not isinstance(message, dict) or message.get("role") != "assistant":
        return _MISSING
    records = _text_payload(message.get("content"))
    if not _is_grounding(records):
        return _MISSING
    activities = value.get("activity")
    references = value.get("references")
    if activities is not None:
        if (
            not isinstance(activities, list)
            or len(activities) > MAX_RECORDS
            or not all(
                isinstance(entry, dict)
                and type(entry.get("id")) is int
                and isinstance(entry.get("type"), str)
                and entry.get("error") is None
                for entry in activities
            )
        ):
            return _MISSING
        summary["activity_count"] = len(activities)
    if references is not None:
        if (
            not isinstance(references, list)
            or len(references) > MAX_RECORDS
            or not all(
                isinstance(entry, dict)
                and entry.get("type") == "searchIndex"
                and isinstance(entry.get("id"), str)
                and type(entry.get("activitySource")) is int
                and isinstance(entry.get("docKey"), str)
                and (entry.get("sourceData") is None or isinstance(entry["sourceData"], dict))
                and entry.get("error") is None
                for entry in references
            )
        ):
            return _MISSING
        summary["reference_count"] = len(references)
        summary["retrieve_url_field_presence"] = {
            "citationUrl": sum("citationUrl" in entry for entry in references),
            "sourceData.item_url": sum(
                isinstance(entry.get("sourceData"), dict) and "item_url" in entry["sourceData"]
                for entry in references
            ),
            "sourceData.metadata_spo_item_weburi": sum(
                isinstance(entry.get("sourceData"), dict)
                and "metadata_spo_item_weburi" in entry["sourceData"]
                for entry in references
            ),
        }
    summary["parsed_contract"] = "retrieve_response"
    return records


def _title_matches(
    records: list[dict[str, str]],
    expected: Mapping[str, Sequence[str]] | None,
    summary: McpCallSummary,
) -> None:
    if expected is None or len(expected) > 3 or not set(expected) <= set(_COLLECTIONS):
        return
    groups: dict[Collection, set[str]] = {}
    for collection in _COLLECTIONS:
        titles = expected.get(collection)
        if titles is None:
            continue
        if (
            isinstance(titles, str)
            or not 1 <= len(titles) <= MAX_ITEMS
            or not all(isinstance(title, str) and 0 < len(title) <= 512 for title in titles)
        ):
            return
        groups[collection] = set(titles)
    if any(groups[left] & groups[right] for left in groups for right in groups if left != right):
        return
    actual: list[str] = []
    for record in records:
        record_titles = {
            record[field] for field in ("title", "metadata_spo_item_name") if record.get(field)
        }
        if len(record_titles) != 1:
            return
        actual.append(next(iter(record_titles)))
    if "finance" in groups:
        summary["finance_title_matches"] = sum(title in groups["finance"] for title in actual)
    if "hr" in groups:
        summary["hr_title_matches"] = sum(title in groups["hr"] for title in actual)
    if "finance" in groups and "hr" in groups:
        summary["unmatched_title_records"] = sum(
            title not in set().union(*groups.values()) for title in actual
        )
    if set(groups) == set(_COLLECTIONS):
        counts: dict[str, int] = {
            category: sum(title in groups[category] for title in actual)
            for category in _COLLECTIONS
        }
        counts["other"] = len(actual) - sum(counts.values())
        summary["records_by_title_group"] = counts


def _observe_documents(
    payload: object,
    expected: Mapping[str, Sequence[str]] | None,
    summary: McpCallSummary,
) -> bool:
    if not isinstance(payload, dict) or "documents" not in payload:
        return False
    records = payload["documents"]
    if not isinstance(records, list) or len(records) > MAX_RECORDS:
        return False
    titles: list[dict[str, str]] = []
    indices = dict.fromkeys((*map(str, range(10)), "other"), 0)
    for record in records:
        if not isinstance(record, dict):
            return False
        if record.get("error") is not None or record.get("isError") is True:
            summary["embedded_error_present"] = True
            summary["error_category"] = "explicit_error"
            return False
        if any(
            not isinstance(record.get(field), str) or not record[field].strip()
            for field in ("id", "content")
        ):
            return False
        index = record.get("knowledgeSourceIndex")
        bucket = str(index) if type(index) is int and 0 <= index <= 9 else "other"
        indices[bucket] += 1
        title = record.get("title")
        titles.append({"title": title if isinstance(title, str) else ""})
    summary["parsed_contract"] = "named_agent_documents"
    summary["grounding_record_count"] = len(records)
    summary["embedded_error_present"] = False
    summary["records_by_source_index"] = indices
    # Missing titles cannot establish an exact configured source association.
    if all(record["title"] for record in titles):
        _title_matches(titles, expected, summary)
    return True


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


def native_query_matches(output_items: Sequence[object], question: str) -> bool | None:
    if len(output_items) > MAX_ITEMS:
        return None
    matches: list[bool] = []
    for item in output_items:
        if _field(item, "type") != "mcp_call":
            continue
        if (
            _field(item, "server_label") != "knowledge"
            or _field(item, "name") != "knowledge_base_retrieve"
            or _field(item, "status") != "completed"
            or _field(item, "error") is not None
        ):
            return None
        arguments = _field(item, "arguments")
        if _arguments(arguments) != "valid" or not isinstance(arguments, str):
            return None
        parsed = _parse(arguments, MAX_ARGUMENTS_LENGTH)
        if not isinstance(parsed, dict):
            return None
        variants = parsed.get("query_variants")
        if not isinstance(variants, list) or len(variants) != 1:
            return None
        matches.append(variants[0] == question)
    return all(matches) if matches else None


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
        "output_whitespace_only": None,
        "output_shape": "unknown",
        "array_length": None,
        "root_type": "missing",
        "result_type": "missing",
        "content_type": "missing",
        "structured_content_type": "missing",
        "response_type": "missing",
        "activity_type": "missing",
        "references_type": "missing",
        "root_is_exact_text_content": None,
        "text_json_root_type": "missing",
        "text_array_length": None,
        "text_array_object_count": None,
        "text_array_field_types": {},
        "output_structure": [],
        "structure_truncated": False,
        "payload_path": "unknown",
        "parsed_contract": "unknown",
        "embedded_error_present": None,
        "error_category": "unknown",
        "content_block_count": None,
        "grounding_record_count": None,
        "reference_count": None,
        "activity_count": None,
        "finance_title_matches": None,
        "hr_title_matches": None,
        "unmatched_title_records": None,
        "records_by_source_index": None,
        "records_by_title_group": None,
        "retrieve_url_field_presence": None,
        "inspection_truncated": kind == "truncated",
    }


def summarize_mcp_calls(
    output_items: Sequence[object],
    *,
    expected_titles: Mapping[str, Sequence[str]] | None = None,
) -> list[McpCallSummary]:
    """Summarize documented native payloads, never model answers or arbitrary wrappers.

    Counts are grounding records/references, not distinct documents or ACL proof.
    Expected titles come from fixed, verified source configuration, never a question.
    """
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
            summary["inspection_truncated"] = len(output) > MAX_JSON_LENGTH
            if not summary["inspection_truncated"]:
                summary["output_whitespace_only"] = not output.strip()
            if (
                summary["status"] == "completed"
                and summary["server_matches"] is True
                and summary["tool_matches"] is True
                and summary["error_present"] is False
            ):
                parsed = _parse(output, MAX_JSON_LENGTH)
                _observe_structure(parsed, summary)
                _observe_text_content(parsed, summary)
                payload = _normalize(parsed, summary)
                has_error = _embedded_error(parsed, summary)
                if has_error:
                    summary["embedded_error_present"] = True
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
                    elif _is_grounding(parsed):
                        summary["output_shape"] = "semantic_grounding_array"
                    else:
                        summary["output_shape"] = "other_array"
                elif parsed is not _MISSING:
                    summary["output_shape"] = "non_array"
                if (
                    not has_error
                    and not summary["inspection_truncated"]
                    and summary["arguments_schema"] == "valid"
                    and _observe_documents(payload, expected_titles, summary)
                ):
                    summaries.append(summary)
                    continue
                records = payload
                if not _is_grounding(records) and not has_error:
                    records = _retrieve_records(payload, summary)
                if (
                    not has_error
                    and not summary["inspection_truncated"]
                    and summary["arguments_schema"] == "valid"
                    and _is_grounding(records)
                ):
                    if summary["parsed_contract"] == "unknown":
                        summary["parsed_contract"] = "grounding_array"
                    summary["embedded_error_present"] = False
                    summary["grounding_record_count"] = len(records)
                    _title_matches(records, expected_titles, summary)
                else:
                    summary["parsed_contract"] = "unknown"
                    summary["reference_count"] = None
                    summary["retrieve_url_field_presence"] = None
        summaries.append(summary)
    if len(output_items) > MAX_ITEMS:
        summaries.append(_empty_summary("truncated"))
    return summaries


def native_mcp_error_present(output_items: Sequence[object]) -> bool | None:
    """True for known errors; None for uninspected/unsupported/truncated results.

    False is not evidence of grounding, source authorization, or distinct documents.
    """
    unknown = False
    for summary in summarize_mcp_calls(output_items):
        if summary["server_matches"] is False or summary["tool_matches"] is False:
            continue
        if summary["server_matches"] is not True or summary["tool_matches"] is not True:
            unknown = True
            continue
        if summary["error_present"] is True or summary["status"] == "failed":
            return True
        if summary["embedded_error_present"] is True:
            return True
        if summary["embedded_error_present"] is not False:
            unknown = True
    return None if unknown else False
