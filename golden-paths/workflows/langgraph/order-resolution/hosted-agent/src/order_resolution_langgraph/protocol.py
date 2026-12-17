"""Strict parsing of the accepted Responses start and delegated-review envelopes."""

import json
from typing import Any
from uuid import UUID

from .graph import ReviewDecision


def _unique_pairs(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    result: dict[str, Any] = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("Duplicate command fields are not allowed.")
        result[key] = value
    return result


def _input(value: Any) -> dict[str, Any]:
    if not isinstance(value, str) or len(value.encode("utf-8")) > 16_384:
        raise ValueError("A bounded JSON command is required.")
    try:
        result = json.loads(value, object_pairs_hook=_unique_pairs)
    except (ValueError, UnicodeError) as exc:
        raise ValueError("The workflow command is not valid JSON.") from exc
    if not isinstance(result, dict):
        raise ValueError("The workflow command must be an object.")
    return result


def parse_turn(request: dict[str, Any], conversation_id: str | None) -> tuple[str, Any]:
    metadata = request.get("metadata")
    if not isinstance(metadata, dict):
        raise ValueError("Workflow operation metadata is required.")
    operation = metadata.get("operation")
    if request.get("previous_response_id") is not None:
        raise PermissionError("Workflow turns cannot select a prior response.")
    if operation == "fresh_review":
        if (
            request.get("background") is not False
            or request.get("store") is not False
            or request.get("conversation") is not None
            or conversation_id is not None
        ):
            raise PermissionError("A review must be a fresh, stateless synchronous response.")
        return "review", ReviewDecision.model_validate(_input(request.get("input")))
    if operation == "fresh_start":
        if (
            request.get("background") is not False
            or request.get("store") is not True
            or request.get("conversation") is not None
            or conversation_id is not None
        ):
            raise PermissionError("A delegated start must be fresh and synchronous.")
        command = _input(request.get("input"))
        if set(command) != {"case_id", "conversation_id"}:
            raise ValueError("A bound delegated start command is required.")
        conversation_id = command["conversation_id"]
    elif operation is None:
        if request.get("background") is not True or request.get("store") is not True:
            raise PermissionError("A workload start must be stored and backgrounded.")
        command = _input(request.get("input"))
        if set(command) != {"case_id"}:
            raise ValueError("A bound workload start command is required.")
        supplied = request.get("conversation")
        if not isinstance(supplied, dict) or supplied.get("id") != conversation_id:
            raise PermissionError("The workload conversation binding is missing.")
    else:
        raise ValueError("Unsupported workflow operation.")
    if (
        not isinstance(conversation_id, str)
        or not conversation_id.strip()
        or len(conversation_id) > 256
    ):
        raise ValueError("A bounded conversation ID is required.")
    try:
        case_id = str(UUID(command["case_id"]))
    except (TypeError, ValueError, AttributeError) as exc:
        raise ValueError("The workflow case ID is invalid.") from exc
    return "start", {"case_id": case_id, "conversation_id": conversation_id}
