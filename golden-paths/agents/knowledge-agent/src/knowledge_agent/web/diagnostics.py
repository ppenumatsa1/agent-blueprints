from __future__ import annotations

import json
import logging
import re
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from typing import Literal, TypedDict
from uuid import uuid4

from django.conf import settings
from openai import APIStatusError

from knowledge_agent.iq_diagnostics import (
    MAX_ITEMS,
    MAX_JSON_LENGTH,
    MAX_RECORDS,
    McpCallSummary,
    diagnostic_json_object,
    diagnostic_json_value,
)

logger = logging.getLogger(__name__)

NativeStage = Literal["not_started", "conversations_create", "responses_create"]
_STAGES = {"not_started", "conversations_create", "responses_create"}
_CITATION_MARKER = re.compile(r"\u3010[0-9]+:[0-9]+\u2020[^\u3011\r\n]{1,256}\u3011")
_RATE_CODES = {
    "429",
    "RateLimitExceeded",
    "RateLimitReached",
    "TooManyRequests",
    "rate_limit_exceeded",
}
_BAD_REQUEST_CODES = {"content_filter", "ResponsibleAIPolicyViolation", "invalid_request_error"}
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


UrlHostClass = Literal[
    "sharepoint_allowlisted",
    "kb_mcp_endpoint_exact",
    "search_service_https_other",
    "other_https",
    "invalid_or_non_https",
]
_URL_HOST_CLASSES = (
    "sharepoint_allowlisted",
    "kb_mcp_endpoint_exact",
    "search_service_https_other",
    "other_https",
    "invalid_or_non_https",
)


class AnnotationSummary(TypedDict):
    inspected: bool
    completed_text_blocks: int | None
    annotation_type_counts: dict[str, int] | None
    url_host_class_counts: dict[str, int] | None
    url_policy_accepted_count: int | None
    title_present_count: int | None
    policy_accepted_with_title_count: int | None
    span_valid_count: int | None
    span_marker_count: int | None
    kb_endpoint_configured: bool


def summarize_native_annotations(
    output: Sequence[Mapping[str, object]],
    *,
    classify_url: Callable[[object], tuple[UrlHostClass, bool]],
    kb_endpoint_configured: bool,
) -> AnnotationSummary:
    summary: AnnotationSummary = {
        "inspected": False,
        "completed_text_blocks": None,
        "annotation_type_counts": None,
        "url_host_class_counts": None,
        "url_policy_accepted_count": None,
        "title_present_count": None,
        "policy_accepted_with_title_count": None,
        "span_valid_count": None,
        "span_marker_count": None,
        "kb_endpoint_configured": kb_endpoint_configured,
    }
    if len(output) > MAX_ITEMS:
        return summary
    types = dict.fromkeys(
        ("url_citation", "file_citation", "container_file_citation", "file_path", "other"), 0
    )
    hosts = dict.fromkeys(_URL_HOST_CLASSES, 0)
    blocks = annotations_seen = policy_accepted = titles = renderable = valid = markers = 0
    for item in output:
        if item.get("type") != "message" or item.get("status") != "completed":
            continue
        content = item.get("content")
        if not isinstance(content, list) or len(content) > MAX_RECORDS:
            return summary
        for block in content:
            if not isinstance(block, Mapping):
                return summary
            if block.get("type") != "output_text":
                continue
            blocks += 1
            text, annotations = block.get("text"), block.get("annotations")
            if (
                blocks > MAX_RECORDS
                or not isinstance(text, str)
                or len(text) > MAX_JSON_LENGTH
                or not isinstance(annotations, list)
                or len(annotations) > MAX_RECORDS - annotations_seen
            ):
                return summary
            annotations_seen += len(annotations)
            for annotation in annotations:
                if not isinstance(annotation, Mapping):
                    return summary
                kind = annotation.get("type")
                types[kind if isinstance(kind, str) and kind in types else "other"] += 1
                if kind != "url_citation":
                    continue
                url, title = annotation.get("url"), annotation.get("title")
                if any(
                    isinstance(value, str) and len(value) > MAX_JSON_LENGTH
                    for value in (url, title)
                ):
                    return summary
                host, accepted = classify_url(url)
                hosts[host] += 1
                present = isinstance(title, str) and bool(title.strip())
                policy_accepted += accepted
                titles += present
                renderable += accepted and present
                start, end = annotation.get("start_index"), annotation.get("end_index")
                if type(start) is int and type(end) is int and 0 <= start < end <= len(text):
                    valid += 1
                    markers += _CITATION_MARKER.fullmatch(text[start:end]) is not None
    return {
        "inspected": True,
        "completed_text_blocks": blocks,
        "annotation_type_counts": types,
        "url_host_class_counts": hosts,
        "url_policy_accepted_count": policy_accepted,
        "title_present_count": titles,
        "policy_accepted_with_title_count": renderable,
        "span_valid_count": valid,
        "span_marker_count": markers,
        "kb_endpoint_configured": kb_endpoint_configured,
    }


class SourceReferenceSummary(TypedDict):
    inspected: bool
    counts: dict[str, int] | None
    known_metadata_fields: dict[str, int] | None
    original_url_fields: dict[str, int] | None
    url_host_class_counts: dict[str, int] | None
    metadata_shape: dict[str, int] | None


def _metadata_shape(value: object, present: bool, counts: dict[str, int]) -> None:
    if not present:
        counts["missing"] += 1
        return
    if not isinstance(value, str):
        counts["null" if value is None else "nonstring"] += 1
        return
    length = len(value)
    if not length:
        counts["empty"] += 1
        counts["length_zero"] += 1
    else:
        counts["whitespace" if not value.strip() else "nonempty"] += 1
        for maximum, bucket in (
            (64, "length_1_64"),
            (1024, "length_65_1024"),
            (4096, "length_1025_4096"),
            (MAX_JSON_LENGTH, "length_4097_65536"),
        ):
            if length <= maximum:
                counts[bucket] += 1
                break
        else:
            counts["length_over_limit"] += 1
    valid, parsed = diagnostic_json_value(value)
    if not valid:
        counts["decode_rejected"] += 1
        return
    kind = (
        "null"
        if parsed is None
        else "object"
        if isinstance(parsed, dict)
        else "array"
        if isinstance(parsed, list)
        else "string"
        if isinstance(parsed, str)
        else "other"
    )
    counts["root_" + kind] += 1
    if isinstance(parsed, str):
        second_valid, second = diagnostic_json_value(parsed)
        second_kind = (
            "rejected"
            if not second_valid
            else "null"
            if second is None
            else "object"
            if isinstance(second, dict)
            else "array"
            if isinstance(second, list)
            else "string"
            if isinstance(second, str)
            else "other"
        )
        counts["second_root_" + second_kind] += 1
    pending = [(parsed, 0)]
    seen = maximum_depth = 0
    while pending:
        node, depth = pending.pop()
        seen += 1
        maximum_depth = max(maximum_depth, depth)
        if seen > MAX_RECORDS or depth > 8:
            counts["depth_limit"] += 1
            return
        children = (
            list(node.values())
            if isinstance(node, dict)
            else node
            if isinstance(node, list)
            else ()
        )
        if len(children) > MAX_RECORDS or len(pending) + len(children) > MAX_RECORDS:
            counts["depth_limit"] += 1
            return
        pending.extend((child, depth + 1) for child in children)
    bucket = (
        "0"
        if maximum_depth == 0
        else "1"
        if maximum_depth == 1
        else "2_4"
        if maximum_depth <= 4
        else "5_8"
    )
    counts["depth_" + bucket] += 1


def summarize_native_source_references(
    output: Sequence[Mapping[str, object]],
    *,
    original_url: Callable[[object], str | None],
    classify_url: Callable[[object], tuple[UrlHostClass, bool]],
) -> SourceReferenceSummary:
    unknown: SourceReferenceSummary = {
        "inspected": False,
        "counts": None,
        "known_metadata_fields": None,
        "original_url_fields": None,
        "url_host_class_counts": None,
        "metadata_shape": None,
    }
    if len(output) > MAX_ITEMS:
        return unknown
    marker_ids: set[str] = set()
    file_ids: set[str] = set()
    marker_occurrences = 0
    blocks = annotations_seen = 0
    for item in output:
        if item.get("type") != "message" or item.get("status") != "completed":
            continue
        content = item.get("content")
        if not isinstance(content, list) or len(content) > MAX_RECORDS:
            return unknown
        for block in content:
            if not isinstance(block, Mapping):
                return unknown
            if block.get("type") != "output_text":
                continue
            blocks += 1
            text, annotations = block.get("text"), block.get("annotations")
            if not isinstance(text, str) or len(text) > MAX_JSON_LENGTH:
                return unknown
            references = [
                match.group()[1:].split("\u2020", 1)[0] for match in _CITATION_MARKER.finditer(text)
            ]
            marker_occurrences += len(references)
            marker_ids.update(references)
            if (
                blocks > MAX_RECORDS
                or not isinstance(annotations, list)
                or len(annotations) > MAX_RECORDS - annotations_seen
            ):
                return unknown
            annotations_seen += len(annotations)
            for annotation in annotations:
                if not isinstance(annotation, Mapping):
                    return unknown
                if annotation.get("type") == "file_citation":
                    identity = annotation.get("file_id")
                    if isinstance(identity, str) and 0 < len(identity) <= MAX_JSON_LENGTH:
                        file_ids.add(identity)
                    else:
                        return unknown
    counts = dict.fromkeys(
        (
            "completed_mcp_calls",
            "documents",
            "metadata_json_objects",
            "metadata_unparsed",
            "document_id_marker_exact",
            "metadata_ref_id_marker_exact",
            "document_id_sdk_file_exact",
            "document_id_marker_original_url",
            "metadata_ref_id_marker_original_url",
            "document_id_sdk_file_original_url",
            "ambiguous_original_url_records",
            "duplicate_document_ids",
            "duplicate_metadata_ref_ids",
            "document_id_marker_left_exact",
            "document_id_marker_right_exact",
            "document_id_empty",
            "document_id_ascii_decimal",
            "document_id_decimal_pair",
            "document_id_other",
        ),
        0,
    )
    fields = dict.fromkeys(("item_url", "metadata_spo_item_weburi", "citationUrl", "ref_id"), 0)
    urls = dict.fromkeys(("document_url", "item_url", "metadata_spo_item_weburi", "citationUrl"), 0)
    hosts = dict.fromkeys(_URL_HOST_CLASSES, 0)
    shape = dict.fromkeys(
        (
            "missing",
            "null",
            "nonstring",
            "empty",
            "whitespace",
            "nonempty",
            "length_zero",
            "length_1_64",
            "length_65_1024",
            "length_1025_4096",
            "length_4097_65536",
            "length_over_limit",
            "decode_rejected",
            "root_null",
            "root_object",
            "root_array",
            "root_string",
            "root_other",
            "second_root_rejected",
            "second_root_null",
            "second_root_object",
            "second_root_array",
            "second_root_string",
            "second_root_other",
            "depth_0",
            "depth_1",
            "depth_2_4",
            "depth_5_8",
            "depth_limit",
        ),
        0,
    )
    left_ids = {reference.split(":", 1)[0] for reference in marker_ids}
    right_ids = {reference.split(":", 1)[1] for reference in marker_ids}
    document_ids: set[str] = set()
    metadata_reference_ids: set[str] = set()
    for item in output:
        if item.get("type") != "mcp_call":
            continue
        if not (
            item.get("server_label") == "knowledge"
            and item.get("name") == "knowledge_base_retrieve"
            and item.get("status") == "completed"
            and item.get("error") is None
        ):
            return unknown
        payload = diagnostic_json_object(item.get("output"))
        if payload is None or payload.get("error") is not None or payload.get("isError") is True:
            return unknown
        records = payload.get("documents")
        if not isinstance(records, list) or len(records) > MAX_RECORDS - counts["documents"]:
            return unknown
        counts["completed_mcp_calls"] += 1
        for record in records:
            if not isinstance(record, Mapping) or not isinstance(record.get("id"), str):
                return unknown
            counts["documents"] += 1
            _metadata_shape(record.get("metadata"), "metadata" in record, shape)
            metadata = diagnostic_json_object(record.get("metadata"))
            if metadata is None:
                counts["metadata_unparsed"] += 1
                metadata = {}
            else:
                counts["metadata_json_objects"] += 1
            for key in fields:
                fields[key] += key in metadata
            candidates = {"document_url": record.get("url")}
            candidates.update({key: metadata.get(key) for key in urls if key != "document_url"})
            allowed = {key: original_url(value) for key, value in candidates.items()}
            for value in candidates.values():
                if value is not None:
                    host, _ = classify_url(value)
                    hosts[host] += 1
            for key, value in allowed.items():
                urls[key] += value is not None
            originals = {value for value in allowed.values() if value is not None}
            counts["ambiguous_original_url_records"] += len(originals) > 1
            document_id, reference_id = record["id"], metadata.get("ref_id")
            counts["document_id_marker_left_exact"] += document_id in left_ids
            counts["document_id_marker_right_exact"] += document_id in right_ids
            id_class = (
                "empty"
                if not document_id
                else "ascii_decimal"
                if re.fullmatch(r"[0-9]+", document_id)
                else "decimal_pair"
                if re.fullmatch(r"[0-9]+:[0-9]+", document_id)
                else "other"
            )
            counts["document_id_" + id_class] += 1
            counts["duplicate_document_ids"] += document_id in document_ids
            document_ids.add(document_id)
            if isinstance(reference_id, str):
                counts["duplicate_metadata_ref_ids"] += reference_id in metadata_reference_ids
                metadata_reference_ids.add(reference_id)
            equalities = {
                "document_id_marker": document_id in marker_ids,
                "metadata_ref_id_marker": isinstance(reference_id, str)
                and reference_id in marker_ids,
                "document_id_sdk_file": document_id in file_ids,
            }
            for key, matched in equalities.items():
                counts[key + "_exact"] += matched
                counts[key + "_original_url"] += matched and len(originals) == 1
    counts.update(
        marker_reference_occurrences=marker_occurrences,
        distinct_marker_references=len(marker_ids),
        distinct_sdk_file_references=len(file_ids),
        distinct_document_ids=len(document_ids),
        distinct_metadata_ref_ids=len(metadata_reference_ids),
    )
    return {
        "inspected": True,
        "counts": counts,
        "known_metadata_fields": fields,
        "original_url_fields": urls,
        "url_host_class_counts": hosts,
        "metadata_shape": shape,
    }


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
            len(_CITATION_MARKER.findall(text)) if inspected else None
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
    annotations: AnnotationSummary | None = None
    source_references: SourceReferenceSummary | None = None
    provider_error_code: str | None = None
    retry_after_seconds: float | None = None
    query_matches: bool | None = None
    conversation_reused: bool | None = None
    native_answer_text_length: int | None = None
    zero_grounding_suppression_applied: bool | None = None

    def capture(self, error: APIStatusError) -> None:
        status = error.status_code
        self.status = status if type(status) is int and 400 <= status <= 599 else None
        self.provider_error_code = None
        self.retry_after_seconds = None
        body = error.body
        if status in (400, 429):
            self.provider_error_code = "unknown"
            allowed = _RATE_CODES if status == 429 else _BAD_REQUEST_CODES
            if isinstance(body, dict):
                nested_error = body.get("error")
                codes = [body.get("code")]
                if isinstance(nested_error, dict):
                    codes.append(nested_error.get("code"))
                accepted = {code for code in codes if isinstance(code, str) and code in allowed}
                if len(accepted) == 1:
                    self.provider_error_code = accepted.pop()
        if status == 429:
            retry = error.response.headers.get("retry-after", "")
            if re.fullmatch(r"[0-9]{1,6}(?:\.[0-9]{1,3})?", retry) and float(retry) <= 86400:
                self.retry_after_seconds = float(retry)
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
        "annotations": diagnostic.annotations if diagnostic else None,
        "source_references": diagnostic.source_references if diagnostic else None,
        "query_matches": diagnostic.query_matches if diagnostic else None,
        "conversation_reused": (
            diagnostic.conversation_reused
            if diagnostic and type(diagnostic.conversation_reused) is bool
            else None
        ),
        "native_answer_text_length": (
            diagnostic.native_answer_text_length
            if diagnostic
            and type(diagnostic.native_answer_text_length) is int
            and 0 <= diagnostic.native_answer_text_length <= 64 * 1024
            else None
        ),
        "zero_grounding_suppression_applied": (
            diagnostic.zero_grounding_suppression_applied
            if diagnostic and type(diagnostic.zero_grounding_suppression_applied) is bool
            else None
        ),
        "provider_error_code": (
            diagnostic.provider_error_code
            if diagnostic
            and diagnostic.provider_error_code in _RATE_CODES | _BAD_REQUEST_CODES | {"unknown"}
            else None
        ),
        "retry_after_seconds": (
            diagnostic.retry_after_seconds
            if diagnostic
            and diagnostic.retry_after_seconds is not None
            and type(diagnostic.retry_after_seconds) in (float, int)
            and 0 <= diagnostic.retry_after_seconds <= 86400
            else None
        ),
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
