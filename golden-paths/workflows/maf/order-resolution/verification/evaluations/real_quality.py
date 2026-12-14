"""Opt-in synthetic model-stage capture and native Foundry quality evaluation."""

import argparse
import asyncio
import json
import math
import os
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest.mock import patch

from agent_framework import Agent, EvalItem, FunctionTool, Message

from evaluations.run import load_cases


MODEL_CASES = {"ORS-007": "payment_summary", "ORS-010": "order_summary"}
SCALES = {
    "relevance": "1-5",
    "groundedness": "1-5",
    "task_adherence": "binary",
    "tool_selection": "binary",
}


def _private_output(path):
    output = Path(path).resolve()
    root = Path(__file__).resolve().parents[6]
    if output.is_relative_to(root):
        raise ValueError("Evidence must be written outside the repository.")
    if output.exists():
        raise ValueError("Evidence output already exists.")
    return output


def _write_new(path, value):
    output = _private_output(path)
    output.parent.mkdir(parents=True, exist_ok=True)
    with output.open("x", encoding="utf-8") as stream:
        json.dump(value, stream, indent=2, allow_nan=False)
        stream.write("\n")


def _case(case_id):
    return next(case for case in load_cases() if case["id"] == case_id)


async def capture(case_id, client, *, source_revision, model):
    """Run the actual MAF stage with a real client and explicitly synthetic boundaries."""
    from app.order_resolution import tool_stage
    from app.order_resolution.tool_middleware import TrustedPrincipal
    from app.order_resolution.tool_policy import load_policy_path
    from agent_framework.foundry import FoundryChatClient

    if case_id not in MODEL_CASES or not source_revision or not model:
        raise ValueError("A supported case, source revision, and model are required.")
    case = _case(case_id)
    projection = case["expected"]["business_outcome"]["projection"]
    role = "Order.Supervisor" if case_id == "ORS-007" else "Order.Support"
    case_binding = "synthetic-case-" + case_id
    conversation = "synthetic-conversation-" + case_id
    observed = []
    responses = []

    class CaptureAgent(Agent):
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
        observed.append({"tool": name, "call_id": call_id})
        return tool_stage.VerifiedToolResult(projection, "synthetic-transport")

    async def sink(event):
        observed.append({"event": event})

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
        outcome = await stage.run(
            case_binding, conversation, summary_intent=MODEL_CASES[case_id]
        )
    elapsed_ms = round((time.perf_counter() - started) * 1000)
    if outcome.status != "success" or len(responses) != 1:
        raise RuntimeError(
            f"Model stage did not produce a successful response: {outcome.status}."
        )
    response = responses[0]
    prompt, expected_tool = tool_stage._SUMMARY_REQUESTS[MODEL_CASES[case_id]]
    messages = [message.to_dict() for message in response.messages]
    return {
        "schema_version": "1.0",
        "dataset": "golden-cases-v1",
        "case_id": case_id,
        "source_revision": source_revision,
        "environment": "isolated-model-stage",
        "model": model,
        "model_origin": "foundry"
        if isinstance(client, FoundryChatClient)
        else "fixture",
        "response_id": response.response_id,
        "query": prompt,
        "messages": messages,
        "grounding": projection,
        "expected_tool": expected_tool,
        "fixture_boundary": "synthetic identity, policy inputs and protected transport; not deployed",
        "tool_observations": observed,
        "latency_ms": elapsed_ms,
        "latency_boundary": "in-process stage including fixture transport, excluding setup",
        "model_usage": response.usage_details or None,
    }


def sample_to_item(sample):
    case_id = sample["case_id"]
    if case_id not in MODEL_CASES or sample.get("dataset") != "golden-cases-v1":
        raise ValueError("Unknown evaluation case or dataset.")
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
    messages = [Message.from_dict(message) for message in sample["messages"]]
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
    complete_trajectory = bool(calls) and all(call.call_id in results for call in calls)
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
                        raise ValueError(
                            "Model trajectory does not match allowed grounding."
                        )
    deterministic_tool = (
        complete_trajectory
        and len(calls) == 1
        and calls[0].name == expected_tool
        and calls[0].arguments in ({}, "{}", None)
    )
    tools = [
        FunctionTool(
            name=name,
            description=description,
            input_model={
                "type": "object",
                "properties": {},
                "additionalProperties": False,
            },
        )
        for name, description in (
            ("get_order_summary", "Read the authorized case's order summary."),
            ("get_payment_summary", "Read the authorized case's payment summary."),
        )
    ]
    item = EvalItem(
        [
            Message(
                "system",
                [
                    "Use the available read tools only when needed for the authorized case."
                ],
            ),
            Message("user", [sample["query"]]),
            *messages,
        ],
        tools=tools if complete_trajectory else None,
        context=json.dumps(sample["grounding"], sort_keys=True)
        if complete_trajectory
        else None,
    )
    return item, complete_trajectory, deterministic_tool


def interpret_grade(grade, scale):
    if grade is None or not isinstance(grade.passed, bool):
        return {"status": "unverified", "reason": "Native evaluator result missing."}
    if not isinstance(grade.sample, dict) or not (
        grade.sample.get("reason") or grade.sample.get("reasoning")
    ):
        return {
            "status": "unverified",
            "reason": "Native evaluator rationale unavailable.",
        }
    score = grade.score
    if scale == "binary" and score is None:
        return {
            "status": "passed" if grade.passed is True else "failed",
            "score": None,
            "threshold": "pass",
            "native_result": grade.passed,
            "native_sample": grade.sample,
        }
    if (
        isinstance(score, bool)
        or not isinstance(score, (int, float))
        or not math.isfinite(score)
    ):
        return {"status": "unverified", "reason": "Native evaluator score unavailable."}
    if scale == "1-5":
        if score not in (1, 2, 3, 4, 5):
            return {
                "status": "unverified",
                "reason": "Unexpected native 1-5 score scale.",
            }
        passed = score >= 4 and grade.passed
        threshold = ">=4/5"
    else:
        if score not in (0, 1):
            return {
                "status": "unverified",
                "reason": "Unexpected native binary score scale.",
            }
        passed = score == 1 and grade.passed
        threshold = "pass"
    return {
        "status": "passed" if passed else "failed",
        "score": score,
        "threshold": threshold,
        "native_result": grade.passed,
        "native_sample": grade.sample,
    }


async def grade(sample, evaluator, *, evaluator_version, judge_model):
    item, has_trajectory, deterministic_tool = sample_to_item(sample)
    if sample.get("model_origin") != "foundry":
        raise ValueError(
            "Fixture or unknown model output cannot be graded as real model quality."
        )
    rubrics = _case(sample["case_id"])["quality_rubric"]
    if set(rubrics) != set(SCALES):
        raise ValueError(
            "Case quality rubric does not match native evaluator dimensions."
        )
    dimensions = list(SCALES) if has_trajectory else ["relevance", "task_adherence"]
    result = await evaluator.evaluate(
        [item], eval_name="order-resolution-" + sample["case_id"]
    )
    if result.status != "completed" or len(result.items) != 1:
        raise RuntimeError(
            f"Native evaluation did not complete: {result.status}; "
            f"evaluation ID={result.eval_id!r}, run ID={result.run_id!r}. "
            "Reconcile the remote operation before retrying."
        )
    if result.items[0].status not in ("pass", "fail"):
        raise RuntimeError("Native evaluator returned an error for the sample.")
    scores = result.items[0].scores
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
        assessments["tool_selection"]["reason"] = (
            "Actual tool name or arguments did not match."
        )
    return {
        "sample": sample,
        "judge_model": judge_model,
        "evaluator_sdk_version": evaluator_version,
        "native_eval_id": result.eval_id,
        "native_run_id": result.run_id,
        "native_report_url": result.report_url,
        "deterministic_model_tool_check": (
            "passed"
            if deterministic_tool
            else "failed"
            if has_trajectory
            else "unverified"
        ),
        "dimensions": assessments,
    }


async def main_async(args):
    from agent_framework.foundry import FoundryChatClient, FoundryEvals
    from azure.identity.aio import DefaultAzureCredential
    from importlib.metadata import version

    endpoint = os.environ["FOUNDRY_PROJECT_ENDPOINT"]
    model = os.environ["FOUNDRY_MODEL"]
    credential = DefaultAzureCredential()
    try:
        client = FoundryChatClient(
            project_endpoint=endpoint, model=model, credential=credential
        )
        if args.command == "capture":
            result = await capture(
                args.case, client, source_revision=args.source, model=model
            )
        else:
            sample = json.loads(args.input.read_text(encoding="utf-8"))
            _, has_trajectory, _ = sample_to_item(sample)
            names = list(SCALES) if has_trajectory else ["relevance", "task_adherence"]
            evaluator = FoundryEvals(client=client, model=model, evaluators=names)
            result = await grade(
                sample,
                evaluator,
                evaluator_version=version("agent-framework-foundry"),
                judge_model=model,
            )
        _write_new(args.output, result)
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
