"""Run the versioned synthetic baseline without grading fixtures as model output."""

import argparse
import asyncio
import json
import os
import time
from pathlib import Path

from agent_framework import EvalItem, LocalEvaluator, Message, evaluator

DATASET = Path(__file__).with_name("golden-cases-v1.jsonl")


@evaluator(name="business_outcome")
def business_outcome(response: str, expected_output: str) -> bool:
    return (
        json.loads(response)["business_outcome"] == json.loads(expected_output)["business_outcome"]
    )


@evaluator(name="technical_execution")
def technical_execution(response: str, expected_output: str) -> bool:
    return (
        json.loads(response)["technical_execution"]
        == json.loads(expected_output)["technical_execution"]
    )


def load_cases() -> list[dict]:
    cases = [json.loads(line) for line in DATASET.read_text(encoding="utf-8").splitlines()]
    if not 0 < len(cases) <= 10 or len({case["id"] for case in cases}) != len(cases):
        raise ValueError("Expected one to ten cases with unique IDs.")
    return cases


async def evaluate(cases: list[dict]) -> list[dict]:
    from tests.backend.order_resolution_adapter import run_case

    items, observations = [], []
    for case in cases:
        start = time.perf_counter()
        actual = run_case(case)
        elapsed = round((time.perf_counter() - start) * 1000)
        items.append(
            EvalItem(
                [Message("user", [case["title"]]), Message("assistant", [json.dumps(actual)])],
                expected_output=json.dumps(case["expected"]),
            )
        )
        observations.append(
            {
                "id": case["id"],
                "expected": case["expected"],
                "observed": actual,
                "fixture_elapsed_ms": elapsed,
                "model_quality": dict.fromkeys(case["quality"], "unverified"),
                "model_tokens": None,
            }
        )
    grades = await LocalEvaluator(business_outcome, technical_execution).evaluate(
        items, eval_name="order-resolution-poc-v1"
    )
    if grades.status != "completed" or len(grades.items) != len(observations):
        raise RuntimeError("Native evaluator did not return one result per case.")
    for result, grade in zip(observations, grades.items, strict=True):
        result["status"] = grade.status
        result["scores"] = {score.name: score.passed for score in grade.scores}
    return observations


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    if not os.getenv("MAF_TEST_DATABASE_URL"):
        parser.error("MAF_TEST_DATABASE_URL must point to an isolated PostgreSQL test database.")
    results = asyncio.run(evaluate(load_cases()))
    passed = sum(case["status"] == "pass" for case in results)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(
        json.dumps(
            {"source": args.source, "environment": "isolated-fixture", "cases": results},
            indent=2,
        )
        + "\n",
        encoding="utf-8",
    )
    print(f"{passed}/{len(results)} deterministic cases passed.")
    return int(passed != len(results))


if __name__ == "__main__":
    raise SystemExit(main())
