from __future__ import annotations

import json
import logging
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field

from knowledge_agent.iq_diagnostics import MAX_ITEMS, MAX_JSON_LENGTH, MAX_RECORDS
from knowledge_agent.preflight import ReadFailure

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class NativeGrounding:
    record_count: int
    records: tuple[Mapping[str, object], ...] = field(repr=False)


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


def native_grounding(
    output: Sequence[Mapping[str, object]],
) -> NativeGrounding | None:
    if len(output) > MAX_ITEMS:
        raise ReadFailure(None, "NativeGroundingTooLarge")
    found = False
    count = 0
    calls = 0
    documents: list[Mapping[str, object]] = []
    for call in output:
        if call.get("type") != "mcp_call":
            continue
        if call.get("server_label") != "knowledge" or call.get("name") != "knowledge_base_retrieve":
            raise ReadFailure(None, "UnsupportedNativeGrounding")
        found = True
        calls += 1
        if call.get("status") != "completed" or call.get("error") is not None:
            raise ReadFailure(None, "UnsuccessfulNativeToolCall")
        raw = call.get("output")
        if not isinstance(raw, str):
            raise ReadFailure(None, "InvalidNativeGrounding")
        # A completed whitespace output contains no grounding text.
        if not raw.strip():
            continue
        payload = _json(raw)
        if payload == []:
            continue
        if not isinstance(payload, dict) or "documents" not in payload:
            raise ReadFailure(None, "UnsupportedNativeGrounding")
        if payload.get("error") is not None or payload.get("isError") is True:
            raise ReadFailure(None, "UnsuccessfulNativeToolCall")
        records = payload["documents"]
        if not isinstance(records, list) or len(records) > MAX_RECORDS:
            raise ReadFailure(None, "InvalidNativeGrounding")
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
            count += 1
            documents.append(record)
    if not found:
        return None
    logger.info(
        "%s",
        json.dumps(
            {
                "event": "native_grounding",
                "completed_calls": calls,
                "record_count": count,
            },
            separators=(",", ":"),
        ),
    )
    return NativeGrounding(count, tuple(documents))


def native_citation_sources(
    grounding: NativeGrounding, annotation_url: str
) -> tuple[Mapping[str, object], ...]:
    matches = [record for record in grounding.records if record.get("url") == annotation_url]
    sources: list[Mapping[str, object]] = []
    for record in matches:
        raw = record.get("content")
        if not isinstance(raw, str):
            return ()
        try:
            source = _json(raw)
        except ReadFailure as error:
            logger.warning("Native citation source rejected: %s.", error.code)
            return ()
        if not isinstance(source, dict):
            logger.warning("Native citation source rejected: invalid source-data wrapper.")
            return ()
        if not any(
            all(
                isinstance(value, str) and value.strip()
                for value in (source.get(key), source.get(body))
            )
            for key, body in (("id", "content"), ("chunk_id", "chunk"))
        ):
            logger.warning("Native citation source rejected: invalid source-data wrapper.")
            return ()
        sources.append(source)
    return tuple(sources)
