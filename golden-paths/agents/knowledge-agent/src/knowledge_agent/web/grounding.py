from __future__ import annotations

import json
import logging
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass

from knowledge_agent.iq_diagnostics import MAX_ITEMS, MAX_JSON_LENGTH, MAX_RECORDS
from knowledge_agent.preflight import ReadFailure

logger = logging.getLogger(__name__)
_URI_FIELDS = ("metadata_spo_item_weburi", "item_url")


@dataclass(frozen=True)
class NativeGrounding:
    record_count: int
    sources: tuple[tuple[str, str], ...]


def _unique_object(pairs: list[tuple[str, object]]) -> dict[str, object]:
    result: dict[str, object] = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("Duplicate native JSON member.")
        result[key] = value
    return result


def _invalid_constant(value: str) -> object:
    raise ValueError("Invalid native JSON constant.")


def _json(value: str) -> object:
    if len(value) > MAX_JSON_LENGTH:
        raise ReadFailure(None, "NativeGroundingTooLarge")
    try:
        result: object = json.loads(
            value, object_pairs_hook=_unique_object, parse_constant=_invalid_constant
        )
    except (ValueError, RecursionError):
        raise ReadFailure(None, "InvalidNativeGrounding") from None
    return result


def _source(
    record: Mapping[str, object], allowed_url: Callable[[object], str | None]
) -> tuple[str, str, str]:
    candidates: dict[str, str] = {}
    if direct := allowed_url(record.get("url")):
        candidates["document_url"] = direct
    metadata: object = {}
    raw_metadata = record.get("metadata")
    # Opaque metadata is not a URI source; object-shaped metadata must parse strictly.
    if isinstance(raw_metadata, str) and raw_metadata.lstrip().startswith("{"):
        metadata = _json(raw_metadata)
    if isinstance(metadata, dict):
        source_data = metadata.get("sourceData")
        for prefix, fields in (
            ("metadata", metadata),
            ("metadata_source_data", source_data if isinstance(source_data, dict) else {}),
        ):
            for key in _URI_FIELDS:
                if uri := allowed_url(fields.get(key)):
                    candidates[f"{prefix}_{key}"] = uri
    if len(set(candidates.values())) != 1:
        logger.warning(
            "%s",
            json.dumps(
                {
                    "event": "native_source_binding_rejected",
                    "candidate_count": len(set(candidates.values())),
                    "direct_url_allowed": "document_url" in candidates,
                    "metadata_object": isinstance(metadata, dict),
                    "metadata_source_data_object": isinstance(
                        metadata.get("sourceData") if isinstance(metadata, dict) else None,
                        dict,
                    ),
                    "metadata_uri_string_count": sum(
                        isinstance(metadata.get(key), str) for key in _URI_FIELDS
                    )
                    if isinstance(metadata, dict)
                    else 0,
                    "source_data_uri_string_count": sum(
                        isinstance(source_data.get(key), str) for key in _URI_FIELDS
                    )
                    if isinstance(metadata, dict) and isinstance(source_data, dict)
                    else 0,
                },
                separators=(",", ":"),
            ),
        )
        raise ReadFailure(None, "NativeSourceUriUnavailable")
    path = next(iter(candidates))
    title = record.get("title")
    if not isinstance(title, str) or not title.strip():
        title = metadata.get("metadata_spo_item_name") if isinstance(metadata, dict) else None
    label = title.strip() if isinstance(title, str) and title.strip() else "Source document"
    return label[:512], candidates[path], path


def native_grounding(
    output: Sequence[Mapping[str, object]],
    allowed_url: Callable[[object], str | None],
) -> NativeGrounding | None:
    if len(output) > MAX_ITEMS:
        raise ReadFailure(None, "NativeGroundingTooLarge")
    found = False
    count = 0
    calls = 0
    sources: dict[str, str] = {}
    paths: dict[str, int] = {}
    for call in output:
        if (
            call.get("type") != "mcp_call"
            or call.get("server_label") != "knowledge"
            or call.get("name") != "knowledge_base_retrieve"
        ):
            continue
        found = True
        calls += 1
        if call.get("status") != "completed" or call.get("error") is not None:
            raise ReadFailure(None, "UnsuccessfulNativeToolCall")
        raw = call.get("output")
        if not isinstance(raw, str):
            raise ReadFailure(None, "InvalidNativeGrounding")
        # The deployed named-agent adapter emits whitespace for no accessible results.
        if not raw.strip():
            continue
        payload = _json(raw)
        if payload == []:
            continue
        if not isinstance(payload, dict) or set(payload) != {"documents"}:
            raise ReadFailure(None, "UnsupportedNativeGrounding")
        records = payload["documents"]
        if not isinstance(records, list) or len(records) > MAX_RECORDS:
            raise ReadFailure(None, "InvalidNativeGrounding")
        identities: dict[str, tuple[str, str, str]] = {}
        for record in records:
            if not isinstance(record, dict):
                raise ReadFailure(None, "InvalidNativeGrounding")
            identity, content = record.get("id"), record.get("content")
            if (
                not isinstance(identity, str)
                or not identity.strip()
                or not isinstance(content, str)
                or not content.strip()
                or record.get("error") is not None
                or record.get("isError") is True
            ):
                raise ReadFailure(None, "InvalidNativeGrounding")
            label, url, path = _source(record, allowed_url)
            binding = (content, label, url)
            if identity in identities and identities[identity] != binding:
                raise ReadFailure(None, "ConflictingNativeSource")
            identities[identity] = binding
            sources.setdefault(url, label)
            paths[path] = paths.get(path, 0) + 1
            count += 1
    if not found:
        return None
    logger.info(
        "%s",
        json.dumps(
            {
                "event": "native_grounding",
                "completed_calls": calls,
                "record_count": count,
                "source_link_count": len(sources),
                "allowed_source_uri_paths": paths,
            },
            separators=(",", ":"),
        ),
    )
    return NativeGrounding(count, tuple((label, url) for url, label in sources.items()))
