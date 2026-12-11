"""Versioned JSON for Order Resolution checkpoints, not a general Python codec."""

import json
from typing import Any
from uuid import UUID

from agent_framework import (
    WorkflowCheckpoint,
    WorkflowCheckpointException,
    WorkflowEvent,
    WorkflowInvocationKwargs,
    WorkflowMessage,
)

from app.order_resolution.workflow import TOOL_STAGE_WORKFLOW_NAME, OrderResolutionDecision
from app.workflows.workflow import WORKFLOW_NAME

_TAG = "$order_resolution_type"
_VERSION = 1
_DECISION_TYPE = f"{OrderResolutionDecision.__module__}.{OrderResolutionDecision.__qualname__}"
_EVENT_TYPES = {"builtins.dict": dict, _DECISION_TYPE: OrderResolutionDecision}
MAX_CHECKPOINT_BYTES = 256 * 1024


def waiting_approval(checkpoint: WorkflowCheckpoint) -> tuple[UUID, str, str]:
    pending = checkpoint.pending_request_info_events
    if (
        checkpoint.workflow_name not in {WORKFLOW_NAME, TOOL_STAGE_WORKFLOW_NAME}
        or not isinstance(pending, dict)
        or len(pending) != 1
    ):
        raise WorkflowCheckpointException("A single waiting Order Resolution approval is required.")
    request_id, event = next(iter(pending.items()))
    if (
        not isinstance(event, WorkflowEvent)
        or event.type != "request_info"
        or event.request_id != request_id
        or event.response_type is not OrderResolutionDecision
        or not isinstance(event.data, dict)
        or not isinstance(request_id, str)
        or not 1 <= len(request_id) <= 256
        or not request_id.strip()
    ):
        raise WorkflowCheckpointException("The checkpoint lacks a valid Order Resolution approval.")
    case_id = event.data.get("case_id")
    conversation_id = event.data.get("conversation_id")
    if not isinstance(case_id, str) or not isinstance(conversation_id, str) or not (
        1 <= len(conversation_id) <= 256
    ):
        raise WorkflowCheckpointException("The checkpoint lacks an Order Resolution binding.")
    try:
        return UUID(case_id), conversation_id, request_id
    except ValueError as exc:
        raise WorkflowCheckpointException("The checkpoint case identity is invalid.") from exc


def _validate_request_types(payload: dict[str, Any]) -> None:
    if (
        payload.get("request_type") != "builtins.dict"
        or payload.get("response_type") != _DECISION_TYPE
    ):
        raise ValueError("Unsupported checkpoint request or response type.")


def _pack(value: Any) -> Any:
    if type(value) in (str, int, float, bool, type(None)):
        return value
    if type(value) is dict:
        if _TAG in value or any(type(key) is not str for key in value):
            raise ValueError("Checkpoint mapping contains an unsupported key.")
        return {key: _pack(item) for key, item in value.items()}
    if type(value) is list:
        return [_pack(item) for item in value]
    if type(value) is WorkflowEvent:
        tag, payload = "request", value.to_dict()
        _validate_request_types(payload)
    elif type(value) is WorkflowMessage:
        tag, payload = "message", value.to_dict()
    elif type(value) is WorkflowInvocationKwargs:
        tag, payload = "invocation", {
            "global_kwargs": dict(value.global_kwargs),
            "executor_kwargs": dict(value.executor_kwargs),
        }
    elif type(value) is OrderResolutionDecision:
        tag, payload = "decision", value.model_dump(mode="json")
    else:
        raise TypeError("Checkpoint contains an unsupported object type.")
    return {_TAG: tag, "value": _pack(payload)}


def _unpack(value: Any) -> Any:
    if isinstance(value, list):
        return [_unpack(item) for item in value]
    if not isinstance(value, dict):
        return value
    if _TAG not in value:
        return {key: _unpack(item) for key, item in value.items()}
    if set(value) != {_TAG, "value"} or not isinstance(value["value"], dict):
        raise ValueError("Invalid typed checkpoint value.")
    payload = _unpack(value["value"])
    tag = value[_TAG]
    if tag == "request":
        _validate_request_types(payload)
        return WorkflowEvent.from_dict(payload, allowed_types=_EVENT_TYPES)
    if tag == "message":
        return WorkflowMessage.from_dict(payload)
    if tag == "invocation":
        return WorkflowInvocationKwargs(**payload)
    if tag == "decision":
        return OrderResolutionDecision.model_validate(payload)
    raise ValueError("Unsupported checkpoint value tag.")


def _reject_constant(_: str) -> None:
    raise ValueError("Non-finite checkpoint number.")


def encode_checkpoint(checkpoint: WorkflowCheckpoint) -> str:
    try:
        return json.dumps(
            {"version": _VERSION, "checkpoint": _pack(checkpoint.to_dict())},
            allow_nan=False,
            separators=(",", ":"),
        )
    except (KeyError, TypeError, ValueError, RecursionError) as exc:
        raise WorkflowCheckpointException("Order Resolution checkpoint cannot be encoded.") from exc


def decode_checkpoint(encoded: str) -> WorkflowCheckpoint:
    try:
        document = json.loads(encoded, parse_constant=_reject_constant)
        if (
            not isinstance(document, dict)
            or set(document) != {"version", "checkpoint"}
            or type(document["version"]) is not int
            or document["version"] != _VERSION
            or not isinstance(document["checkpoint"], dict)
        ):
            raise ValueError("Unsupported checkpoint document.")
        return WorkflowCheckpoint.from_dict(_unpack(document["checkpoint"]))
    except (KeyError, TypeError, ValueError, RecursionError) as exc:
        raise WorkflowCheckpointException("Order Resolution checkpoint cannot be decoded.") from exc
