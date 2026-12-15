"""Opt-in synthetic model-stage capture and native Foundry quality evaluation."""

import argparse
import asyncio
import hashlib
import json
import math
import os
import re
import time
from copy import deepcopy
from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest.mock import patch
from uuid import uuid4

from agent_framework import Agent, Content, EvalItem, FunctionTool, Message

from evaluations.run import load_cases


MODEL_CASES = {"ORS-007": "payment_summary", "ORS-010": "order_summary"}
SCALES = {
    "relevance": "1-5",
    "groundedness": "1-5",
    "task_adherence": "binary",
    "tool_selection": "binary",
}
BOUNDARY = "synthetic identity, policy inputs and protected transport; not deployed"
LATENCY_BOUNDARY = "in-process stage including fixture transport, excluding setup"
INSTRUCTIONS = "Use the available read tools only when needed for the authorized case."
MAX_TEXT = 8192


def _digest(sample):
    body = {key: value for key, value in sample.items() if key != "sha256"}
    return hashlib.sha256(
        json.dumps(body, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()
    ).hexdigest()


def _text(value, label, limit=256):
    if not isinstance(value, str) or not value.strip() or len(value) > limit:
        raise ValueError(f"Invalid {label}.")
    return value


def _sample_messages(messages):
    clean = []
    for message in messages:
        for content in message.contents:
            if content.type == "text":
                clean.append(
                    {
                        "role": message.role,
                        "type": "text",
                        "text": _text(content.text, "response text", MAX_TEXT),
                    }
                )
            elif content.type == "function_call":
                clean.append(
                    {
                        "role": message.role,
                        "type": "function_call",
                        "call_id": content.call_id,
                        "name": content.name,
                        "arguments": content.arguments,
                    }
                )
            elif content.type == "function_result":
                value = content.result
                if isinstance(value, str):
                    value = json.loads(value)
                clean.append(
                    {
                        "role": message.role,
                        "type": "function_result",
                        "call_id": content.call_id,
                        "result": value,
                    }
                )
    return clean


def _private_output(path):
    output = Path(path).resolve()
    project = Path(__file__).resolve().parents[2]
    root = next(
        (parent for parent in (project, *project.parents) if (parent / ".git").exists()),
        project,
    )
    if output.is_relative_to(root):
        raise ValueError("Evidence must be written outside the repository.")
    if output.exists():
        raise ValueError("Evidence output already exists.")
    return output


def _write_new(path, value):
    output = _private_output(path)
    output.parent.mkdir(parents=True, exist_ok=True)
    with _new_private_file(output) as stream:
        json.dump(value, stream, indent=2, allow_nan=False)
        stream.write("\n")
        stream.flush()
        os.fsync(stream.fileno())


def _new_private_file(path):
    descriptor = os.open(path, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
    return os.fdopen(descriptor, "w", encoding="utf-8")


def _case(case_id):
    return next(case for case in load_cases() if case["id"] == case_id)


async def capture(case_id, client, *, source_revision, model):
    """Run the actual MAF stage with a real client and explicitly synthetic boundaries."""
    from app.order_resolution import tool_stage
    from app.order_resolution.tool_middleware import TrustedPrincipal
    from app.order_resolution.tool_policy import load_policy_path

    if case_id not in MODEL_CASES or not source_revision or not model:
        raise ValueError("A supported case, source revision, and model are required.")
    case = _case(case_id)
    projection = case["expected"]["business_outcome"]["projection"]
    role = "Order.Supervisor" if case_id == "ORS-007" else "Order.Support"
    case_binding = "synthetic-case-" + case_id
    conversation = "synthetic-conversation-" + case_id
    observed = []
    responses = []
    declarations = []

    class CaptureAgent(Agent):
        def __init__(self, *args, **kwargs):
            declarations.append(
                {
                    "instructions": kwargs["instructions"],
                    "tools": [
                        {
                            "name": tool.name,
                            "description": tool.description,
                            # The Responses SDK mutates the cached schema during serialization.
                            "parameters": deepcopy(tool.parameters()),
                        }
                        for tool in kwargs["tools"]
                    ],
                }
            )
            super().__init__(*args, **kwargs)

        async def run(self, *args, **kwargs):
            response = await super().run(*args, **kwargs)
            responses.append(response)
            return response

    async def principal(case_id_value, conversation_id):
        return TrustedPrincipal(
            "synthetic-tenant",
            "synthetic-actor",
            case_id_value,
            conversation_id,
            (role,),
            datetime.now(timezone.utc) + timedelta(minutes=5),
        )

    async def transport(name, actor, policy, call_id):
        expected = tool_stage._SUMMARY_REQUESTS[MODEL_CASES[case_id]][1]
        if name != expected:
            raise PermissionError("The synthetic transport does not implement this read.")
        observed.append({"tool": name, "call_id": call_id})
        return tool_stage.VerifiedToolResult(dict(projection), "synthetic-transport")

    async def sink(event):
        observed.append({"event": dict(event)})

    policy_path = (
        Path(__file__).resolve().parents[2]
        / "backend"
        / "app"
        / "order_resolution"
        / "assets"
        / "order-tools.yaml"
    )
    stage = tool_stage.ToolStage(
        policy=load_policy_path(policy_path),
        principal_resolver=principal,
        transport=transport,
        model_factory=lambda: client,
        event_sink_factory=lambda _: sink,
        timeout_seconds=120,
    )
    started = time.perf_counter()
    with patch.object(tool_stage, "Agent", CaptureAgent):
        outcome = await stage.run(case_binding, conversation, summary_intent=MODEL_CASES[case_id])
    elapsed_ms = round((time.perf_counter() - started) * 1000)
    if outcome.status != "success" or len(responses) != 1 or len(declarations) != 1:
        raise RuntimeError(f"Model stage did not produce a successful response: {outcome.status}.")
    response = responses[0]
    prompt, expected_tool = tool_stage._SUMMARY_REQUESTS[MODEL_CASES[case_id]]
    messages = _sample_messages(response.messages)
    raw_response = response.raw_representation
    response_model = (
        raw_response.get("model")
        if isinstance(raw_response, dict)
        else getattr(raw_response, "model", None)
    )
    sample = {
        "schema_version": "2.0",
        "dataset": "golden-cases-v1",
        "case_id": case_id,
        "source_revision": source_revision,
        "environment": "isolated-model-stage",
        "model": model,
        "model_origin": "fixture",
        "response_id": response.response_id,
        "response_model": response_model,
        "query": prompt,
        "messages": messages,
        "grounding": projection,
        "expected_tool": expected_tool,
        "fixture_boundary": BOUNDARY,
        "declarations": declarations[0],
        "tool_observations": observed,
        "latency_ms": elapsed_ms,
        "latency_boundary": LATENCY_BOUNDARY,
        "model_usage": {
            key: (response.usage_details or {})[key]
            for key in ("input_token_count", "output_token_count")
            if (response.usage_details or {}).get(key) is not None
        }
        or None,
    }
    sample["sha256"] = _digest(sample)
    sample_to_item(sample)
    return sample


def sample_to_item(sample):
    fields = {
        "schema_version",
        "dataset",
        "case_id",
        "source_revision",
        "environment",
        "model",
        "model_origin",
        "response_id",
        "response_model",
        "query",
        "messages",
        "grounding",
        "expected_tool",
        "fixture_boundary",
        "declarations",
        "tool_observations",
        "latency_ms",
        "latency_boundary",
        "model_usage",
        "sha256",
    }
    if not isinstance(sample, dict) or set(sample) != fields:
        raise ValueError("Invalid sample shape.")
    if not isinstance(sample, dict) or sample.get("sha256") != _digest(sample):
        raise ValueError("Sample digest mismatch.")
    case_id = sample.get("case_id")
    if (
        case_id not in MODEL_CASES
        or sample.get("dataset") != "golden-cases-v1"
        or sample.get("schema_version") != "2.0"
    ):
        raise ValueError("Unknown evaluation case or dataset.")
    if (
        sample.get("environment") != "isolated-model-stage"
        or sample.get("fixture_boundary") != BOUNDARY
        or sample.get("latency_boundary") != LATENCY_BOUNDARY
    ):
        raise ValueError("Invalid fixture boundary.")
    _text(sample.get("response_id"), "native response ID")
    _text(sample.get("model"), "model")
    if sample.get("response_model") is not None:
        _text(sample["response_model"], "provider model")
    if not re.fullmatch(r"(?:[0-9a-f]{40}|[0-9a-f]{64})", sample.get("source_revision", "")):
        raise ValueError("Source revision must be a full lowercase Git object ID.")
    latency = sample.get("latency_ms")
    if isinstance(latency, bool) or not isinstance(latency, int) or not 0 <= latency <= 120_000:
        raise ValueError("Invalid stage latency.")
    usage = sample.get("model_usage")
    if usage is not None and (
        not isinstance(usage, dict)
        or not usage
        or not set(usage).issubset({"input_token_count", "output_token_count"})
        or any(
            isinstance(v, bool) or not isinstance(v, int) or not 0 <= v <= 10_000_000
            for v in usage.values()
        )
    ):
        raise ValueError("Invalid model token usage.")
    case = _case(case_id)
    if sample.get("grounding") != case["expected"]["business_outcome"]["projection"]:
        raise ValueError("Grounding must be the case's allowed synthetic projection.")
    from app.order_resolution.tool_stage import _SUMMARY_REQUESTS

    prompt, expected_tool = _SUMMARY_REQUESTS[MODEL_CASES[case_id]]
    if sample.get("query") != prompt or sample.get("expected_tool") != expected_tool:
        raise ValueError("Sample request must match the case's actual stage request.")
    for key in ("source_revision", "model", "query", "environment"):
        if not isinstance(sample.get(key), str) or not sample[key].strip():
            raise ValueError(f"Missing sample {key}.")
    declarations = sample.get("declarations")
    if not isinstance(declarations, dict) or set(declarations) != {
        "instructions",
        "tools",
    }:
        raise ValueError("Missing native tool declarations.")
    if declarations["instructions"] != INSTRUCTIONS:
        raise ValueError("Invalid native instructions.")
    expected_descriptions = {
        "get_order_summary": "Read the authorized case's order summary.",
        "get_payment_summary": "Read the authorized case's payment summary.",
    }
    definitions = declarations["tools"]
    if not isinstance(definitions, list) or len(definitions) != 2:
        raise ValueError("Invalid native tool declarations.")
    tools = []
    for definition in definitions:
        if not isinstance(definition, dict) or set(definition) != {
            "name",
            "description",
            "parameters",
        }:
            raise ValueError("Invalid native tool declaration.")
        name = definition["name"]
        schema = definition["parameters"]
        if (
            name not in expected_descriptions
            or definition["description"] != expected_descriptions.pop(name)
            or schema != {"type": "object", "properties": {}, "title": name + "_input"}
        ):
            raise ValueError("Invalid native tool schema.")
        tools.append(
            FunctionTool(name=name, description=definition["description"], input_model=schema)
        )
    if expected_descriptions:
        raise ValueError("Native tool declaration missing.")
    raw_messages = sample.get("messages")
    if not isinstance(raw_messages, list) or not 1 <= len(raw_messages) <= 8:
        raise ValueError("Invalid native messages.")
    messages = []
    for raw in raw_messages:
        if not isinstance(raw, dict):
            raise ValueError("Invalid native message.")
        kind, role = raw.get("type"), raw.get("role")
        if kind == "text" and role == "assistant" and set(raw) == {"role", "type", "text"}:
            content = Content.from_text(_text(raw["text"], "response", MAX_TEXT))
        elif (
            kind == "function_call"
            and role == "assistant"
            and set(raw) == {"role", "type", "call_id", "name", "arguments"}
        ):
            content = Content.from_function_call(
                _text(raw["call_id"], "call ID"),
                raw["name"],
                arguments=raw["arguments"],
            )
        elif (
            kind == "function_result"
            and role == "tool"
            and set(raw) == {"role", "type", "call_id", "result"}
        ):
            content = Content.from_function_result(
                _text(raw["call_id"], "result ID"), result=raw["result"]
            )
        else:
            raise ValueError("Unexpected native message content.")
        messages.append(Message(role, [content]))
    if not any(message.role == "assistant" and message.text for message in messages):
        raise ValueError("A real assistant response is required.")
    calls = [
        content
        for message in messages
        for content in message.contents
        if content.type == "function_call"
    ]
    results = {
        content.call_id
        for message in messages
        for content in message.contents
        if content.type == "function_result"
    }
    if len(calls) != 1 or len(results) != 1:
        raise ValueError("Exactly one model call and result are required.")
    complete_trajectory = calls[0].call_id in results
    result_count = sum(
        content.type == "function_result" for message in messages for content in message.contents
    )
    if not complete_trajectory or result_count != 1:
        raise ValueError("Model call and result IDs do not match one-to-one.")
    observations = sample.get("tool_observations")
    if not isinstance(observations, list):
        raise ValueError("Missing tool observations.")
    call_id = calls[0].call_id
    expected_events = [
        ("requested", None),
        ("authorization", "allowed"),
        ("execution", "started"),
        ("execution", "succeeded"),
    ]
    events = [
        entry["event"] for entry in observations if isinstance(entry, dict) and "event" in entry
    ]
    call_events = [event for event in events if event.get("kind") != "stage_outcome"]
    if (
        len(call_events) != 4
        or [(e.get("kind"), e.get("decision", e.get("state"))) for e in call_events]
        != expected_events
        or any(e.get("tool") != expected_tool or e.get("call_id") != call_id for e in call_events)
        or [e for e in observations if isinstance(e, dict) and "tool" in e]
        != [{"tool": expected_tool, "call_id": call_id}]
        or [e for e in events if e.get("kind") == "stage_outcome"]
        != [{"kind": "stage_outcome", "status": "success"}]
        or len(observations) != 6
    ):
        raise ValueError("Tool observations do not match the model call.")
    if (
        any(
            not isinstance(entry, dict) or set(entry) not in ({"event"}, {"tool", "call_id"})
            for entry in observations
        )
        or set(call_events[0]) != {"kind", "tool", "call_id"}
        or set(call_events[1])
        != {"kind", "tool", "call_id", "decision", "policy_version", "policy_digest"}
        or any(set(event) != {"kind", "tool", "call_id", "state"} for event in call_events[2:])
    ):
        raise ValueError("Invalid tool observation shape.")
    _text(call_events[1]["policy_version"], "policy version")
    if not re.fullmatch(r"sha256:[0-9a-f]{64}", call_events[1]["policy_digest"]):
        raise ValueError("Invalid policy digest.")
    from app.order_resolution.tool_policy import load_policy_path

    policy_path = (
        Path(__file__).resolve().parents[2]
        / "backend"
        / "app"
        / "order_resolution"
        / "assets"
        / "order-tools.yaml"
    )
    policy = load_policy_path(policy_path)
    if (
        call_events[1]["policy_version"] != policy.version
        or call_events[1]["policy_digest"] != policy.digest
    ):
        raise ValueError("Tool observation policy does not match the selected source.")
    if observations[3] != {"tool": expected_tool, "call_id": call_id}:
        raise ValueError("Tool transport observation is out of order.")
    if complete_trajectory:
        for message in messages:
            for content in message.contents:
                if content.type == "function_result" and content.call_id in results:
                    value = content.result
                    if isinstance(value, str):
                        try:
                            value = json.loads(value)
                        except ValueError as error:
                            raise ValueError(
                                "Malformed tool result in model trajectory."
                            ) from error
                    if value != sample["grounding"]:
                        raise ValueError("Model trajectory does not match allowed grounding.")
    deterministic_tool = (
        complete_trajectory
        and len(calls) == 1
        and calls[0].name == expected_tool
        and calls[0].arguments in ({}, "{}", None)
    )
    if not deterministic_tool:
        raise ValueError("Model tool name or arguments do not match the authorized fixture.")
    if [m["type"] for m in raw_messages] != [
        "function_call",
        "function_result",
        "text",
    ]:
        raise ValueError(
            "Model trajectory must contain one call, result and final response in order."
        )
    item = EvalItem(
        [
            Message(
                "system",
                [declarations["instructions"]],
            ),
            Message("user", [sample["query"]]),
            *messages,
        ],
        tools=tools if complete_trajectory else None,
        context=json.dumps(sample["grounding"], sort_keys=True) if complete_trajectory else None,
    )
    return item, complete_trajectory, deterministic_tool


def interpret_grade(grade, scale):
    if grade is None:
        return {"status": "unverified", "reason": "Native evaluator result missing."}
    score = grade.score
    native_result = grade.passed if isinstance(grade.passed, bool) else None
    rationale = None
    if isinstance(grade.sample, dict):
        for key in ("reason", "reasoning"):
            if isinstance(grade.sample.get(key), str):
                rationale = grade.sample[key][:2048]
                break
    if native_result is None:
        return {
            "status": "unverified",
            "reason": "Native evaluator pass result missing.",
            "score": score
            if not isinstance(score, bool)
            and isinstance(score, (int, float))
            and math.isfinite(score)
            and 0 <= score <= 5
            else None,
            "native_result": None,
            "rationale": rationale,
        }
    if isinstance(score, bool) or not isinstance(score, (int, float)) or not math.isfinite(score):
        return {
            "status": "unverified",
            "reason": "Native evaluator score unavailable.",
            "score": None,
            "native_result": grade.passed,
            "rationale": rationale,
        }
    if scale == "1-5":
        if score not in (1, 2, 3, 4, 5):
            return {
                "status": "unverified",
                "reason": "Unexpected native 1-5 score scale.",
                "score": score if 0 <= score <= 5 else None,
                "native_result": grade.passed,
                "rationale": rationale,
            }
        passed = score >= 4 and grade.passed
        threshold = ">=4/5"
    elif scale == "binary":
        if score not in (0, 1):
            return {
                "status": "unverified",
                "reason": "Unexpected native binary score scale.",
                "score": score if 0 <= score <= 5 else None,
                "native_result": grade.passed,
                "rationale": rationale,
            }
        passed = score == 1 and grade.passed
        threshold = "pass"
    else:
        raise ValueError("Unsupported native scoring scale.")
    return {
        "status": "passed" if passed else "failed",
        "score": score,
        "threshold": threshold,
        "native_result": grade.passed,
        "rationale": rationale,
    }


async def grade(sample, evaluator, *, evaluator_version, judge_model, operation_id=None):
    item, has_trajectory, deterministic_tool = sample_to_item(sample)
    if sample.get("model_origin") != "foundry":
        raise ValueError("Fixture or unknown model output cannot be graded as real model quality.")
    rubrics = _case(sample["case_id"])["quality_rubric"]
    if set(rubrics) != set(SCALES):
        raise ValueError("Case quality rubric does not match native evaluator dimensions.")
    dimensions = list(SCALES) if has_trajectory else ["relevance", "task_adherence"]
    result = await evaluator.evaluate(
        [item],
        eval_name="order-resolution-"
        + sample["case_id"]
        + ("-" + operation_id if operation_id else ""),
    )
    if result.status != "completed" or len(result.items) != 1:
        raise RuntimeError(
            f"Native evaluation did not complete: {result.status}; "
            f"evaluation ID={result.eval_id!r}, run ID={result.run_id!r}. "
            "Reconcile the remote operation before retrying."
        )
    evaluated = result.items[0]
    if (
        evaluated.status not in ("pass", "fail", "completed")
        or evaluated.error_code
        or evaluated.error_message
    ):
        raise RuntimeError("Native evaluator returned an error for the sample.")
    scores = evaluated.scores
    by_name = {}
    for score in scores:
        if score.name in by_name:
            raise ValueError("Duplicate evaluator result.")
        by_name[score.name] = score
    assessments = {
        name: {
            **interpret_grade(by_name.get(name), SCALES[name]),
            "rubric": rubrics[name],
        }
        for name in dimensions
    }
    if not has_trajectory:
        assessments["groundedness"] = {
            "status": "unverified",
            "reason": "Actual model grounding unavailable.",
            "rubric": rubrics["groundedness"],
        }
        assessments["tool_selection"] = {
            "status": "unverified",
            "reason": "Actual model tool trajectory unavailable.",
            "rubric": rubrics["tool_selection"],
        }
    elif not deterministic_tool:
        assessments["tool_selection"]["status"] = "failed"
        assessments["tool_selection"]["reason"] = "Actual tool name or arguments did not match."
    return {
        "sample": sample,
        "judge_model": judge_model,
        "evaluator_sdk_version": evaluator_version,
        "native_eval_id": result.eval_id,
        "native_run_id": result.run_id,
        "native_report_url": result.report_url,
        "deterministic_model_tool_check": (
            "passed" if deterministic_tool else "failed" if has_trajectory else "unverified"
        ),
        "dimensions": assessments,
    }


class EvaluationReceipt:
    """One private receipt per sample; an existing receipt forbids blind repetition."""

    def __init__(self, path, sample):
        self.path = _private_output(path)
        self.state = {
            "operation_id": uuid4().hex,
            "sample_sha256": sample["sha256"],
            "status": "pending",
            "eval_id": None,
            "run_id": None,
        }
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with _new_private_file(self.path) as stream:
            json.dump(self.state, stream)
            stream.flush()
            os.fsync(stream.fileno())

    def update(self, **changes):
        self.state.update(changes)
        temp = self.path.with_name(self.path.name + "." + uuid4().hex + ".tmp")
        try:
            with _new_private_file(temp) as stream:
                json.dump(self.state, stream)
                stream.flush()
                os.fsync(stream.fileno())
            os.replace(temp, self.path)
        finally:
            if temp.exists():
                temp.unlink()


class _ReceiptProxy:
    def __init__(self, wrapped, receipt, kind):
        self._wrapped, self._receipt, self._kind = wrapped, receipt, kind

    def __getattr__(self, name):
        value = getattr(self._wrapped, name)
        if name == "evals" or (self._kind == "evals" and name == "runs"):
            return _ReceiptProxy(value, self._receipt, name)
        if name != "create" or self._kind not in ("evals", "runs"):
            return value

        async def create(*args, **kwargs):
            if self._kind == "evals" and "data_source_config" in kwargs:
                properties = kwargs["data_source_config"]["item_schema"]["properties"]
                if "tool_definitions" in properties:
                    # The pinned SDK omits this required mapping for tool-aware groundedness.
                    kwargs["testing_criteria"] = [
                        {
                            **criterion,
                            "data_mapping": {
                                "tool_definitions": "{{item.tool_definitions}}",
                                **criterion["data_mapping"],
                            },
                        }
                        if criterion["evaluator_name"] == "builtin.groundedness"
                        else criterion
                        for criterion in kwargs["testing_criteria"]
                    ]
            self._receipt.update(status=self._kind + "_create_pending")
            result = await value(*args, **kwargs)
            identifier = _text(getattr(result, "id", None), self._kind + " ID")
            field = "eval_id" if self._kind == "evals" else "run_id"
            try:
                self._receipt.update(**{field: identifier, "status": self._kind + "_created"})
            except OSError as error:
                raise RuntimeError(
                    f"Could not persist {field} {identifier}; reconcile operation "
                    f"{self._receipt.state['operation_id']} before retrying."
                ) from error
            return result

        return create


async def main_async(args):
    from agent_framework.foundry import FoundryChatClient, FoundryEvals
    from azure.identity.aio import DefaultAzureCredential
    from importlib.metadata import version

    endpoint = os.environ["FOUNDRY_PROJECT_ENDPOINT"]
    model = os.environ["FOUNDRY_MODEL"]
    credential = DefaultAzureCredential()
    try:
        client = FoundryChatClient(project_endpoint=endpoint, model=model, credential=credential)
        if args.command == "capture":
            result = await capture(args.case, client, source_revision=args.source, model=model)
            result["model_origin"] = "foundry"
            result["sha256"] = _digest(result)
            sample_to_item(result)
            _write_new(args.output, result)
        else:
            sample = json.loads(args.input.read_text(encoding="utf-8"))
            _, has_trajectory, _ = sample_to_item(sample)
            if sample.get("model_origin") != "foundry":
                raise ValueError("Fixture or unknown model output cannot be graded.")
            names = list(SCALES) if has_trajectory else ["relevance", "task_adherence"]
            receipt_path = args.input.with_name(
                ".foundry-evaluation-" + sample["sha256"] + ".receipt.json"
            )
            receipt = EvaluationReceipt(receipt_path, sample)
            evaluator = FoundryEvals(
                client=_ReceiptProxy(client.client.with_options(max_retries=0), receipt, "client"),
                model=model,
                evaluators=names,
            )
            result = await grade(
                sample,
                evaluator,
                evaluator_version=version("agent-framework-foundry"),
                judge_model=model,
                operation_id=receipt.state["operation_id"],
            )
            _write_new(args.output, result)
            receipt.update(status="completed")
    finally:
        await credential.close()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    capture_parser = sub.add_parser("capture")
    capture_parser.add_argument("--case", choices=tuple(MODEL_CASES), required=True)
    capture_parser.add_argument("--source", required=True)
    grade_parser = sub.add_parser("grade")
    grade_parser.add_argument("--input", type=Path, required=True)
    for item in (capture_parser, grade_parser):
        item.add_argument("--output", type=Path, required=True)
        item.add_argument("--confirm-live", action="store_true", required=True)
    args = parser.parse_args()
    _private_output(args.output)
    asyncio.run(main_async(args))


if __name__ == "__main__":
    main()
