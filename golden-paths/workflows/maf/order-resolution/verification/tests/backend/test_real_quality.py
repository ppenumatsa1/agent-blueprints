import asyncio
import unittest
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch

from agent_framework import (
    BaseChatClient,
    ChatMiddlewareLayer,
    ChatResponse,
    Content,
    EvalItemResult,
    EvalResults,
    EvalScoreResult,
    FunctionInvocationLayer,
    Message,
)

from evaluations.real_quality import capture, grade, interpret_grade, sample_to_item


class FixtureModel(FunctionInvocationLayer, ChatMiddlewareLayer, BaseChatClient):
    def __init__(self, tool):
        super().__init__()
        self.tool = tool
        self.turn = 0

    async def _inner_get_response(self, *, messages, stream, options, **kwargs):
        self.turn += 1
        content = (
            Content.from_function_call("call-1", self.tool, arguments={})
            if self.turn == 1
            else "Synthetic summary."
        )
        return ChatResponse(messages=[Message("assistant", [content])])


class FixtureEvaluator:
    async def evaluate(self, items, *, eval_name):
        return EvalResults(
            provider="fixture",
            items=[
                EvalItemResult(
                    item_id="sample",
                    status="pass",
                    scores=[
                        EvalScoreResult("relevance", 4, True, {"reason": "fixture"}),
                        EvalScoreResult("groundedness", 5, True, {"reason": "fixture"}),
                        EvalScoreResult(
                            "task_adherence", 1, True, {"reason": "fixture"}
                        ),
                        EvalScoreResult(
                            "tool_selection", 1, True, {"reason": "fixture"}
                        ),
                    ],
                )
            ],
        )


class RealQualityContractTests(unittest.TestCase):
    def test_native_stage_capture_and_evaluation_contract(self):
        for case, tool in (
            ("ORS-007", "get_payment_summary"),
            ("ORS-010", "get_order_summary"),
        ):
            with self.subTest(case=case):
                sample = asyncio.run(
                    capture(
                        case,
                        FixtureModel(tool),
                        source_revision="synthetic",
                        model="fixture",
                    )
                )
                item, complete, expected = sample_to_item(sample)
                self.assertTrue(complete)
                self.assertTrue(expected)
                self.assertEqual(len(item.tools), 2)
                with self.assertRaisesRegex(ValueError, "Fixture"):
                    asyncio.run(
                        grade(
                            sample,
                            FixtureEvaluator(),
                            evaluator_version="fixture",
                            judge_model="fixture",
                        )
                    )
                sample["model_origin"] = "foundry"  # Exercise only the offline adapter.
                report = asyncio.run(
                    grade(
                        sample,
                        FixtureEvaluator(),
                        evaluator_version="fixture",
                        judge_model="fixture",
                    )
                )
                self.assertTrue(
                    all(
                        result["status"] == "passed"
                        for result in report["dimensions"].values()
                    )
                )
                self.assertIn("synthetic", sample["fixture_boundary"])

    def test_missing_trajectory_is_unverified_and_wrong_grounding_rejected(self):
        sample = asyncio.run(
            capture(
                "ORS-010",
                FixtureModel("get_order_summary"),
                source_revision="synthetic",
                model="fixture",
            )
        )
        sample["messages"] = [Message("assistant", ["Synthetic summary."]).to_dict()]
        sample["model_origin"] = "foundry"
        report = asyncio.run(
            grade(
                sample,
                FixtureEvaluator(),
                evaluator_version="fixture",
                judge_model="fixture",
            )
        )
        self.assertEqual(report["dimensions"]["tool_selection"]["status"], "unverified")
        self.assertEqual(report["dimensions"]["groundedness"]["status"], "unverified")
        sample["grounding"] = {"order_id": "wrong"}
        with self.assertRaises(ValueError):
            sample_to_item(sample)

    def test_thresholds_and_unknown_scale(self):
        self.assertEqual(
            interpret_grade(
                EvalScoreResult("r", 4, True, {"reason": "fixture"}), "1-5"
            )["status"],
            "passed",
        )
        self.assertEqual(
            interpret_grade(
                EvalScoreResult("r", 3, True, {"reason": "fixture"}), "1-5"
            )["status"],
            "failed",
        )
        self.assertEqual(
            interpret_grade(
                EvalScoreResult("r", 0.8, True, {"reason": "fixture"}), "1-5"
            )["status"],
            "unverified",
        )
        self.assertEqual(
            interpret_grade(
                EvalScoreResult("r", 0, False, {"reason": "fixture"}), "binary"
            )["status"],
            "failed",
        )

    def test_pinned_foundry_evaluator_serializes_actual_trajectory(self):
        from agent_framework.foundry import FoundryEvals

        sample = asyncio.run(
            capture(
                "ORS-010",
                FixtureModel("get_order_summary"),
                source_revision="synthetic",
                model="fixture",
            )
        )
        sample["model_origin"] = "foundry"
        create = AsyncMock(return_value=SimpleNamespace(id="fixture-eval"))
        create_run = AsyncMock(return_value=SimpleNamespace(id="fixture-run"))
        client = SimpleNamespace(
            evals=SimpleNamespace(
                create=create, runs=SimpleNamespace(create=create_run)
            )
        )
        evaluator = FoundryEvals(
            client=client,
            model="fixture-judge",
            evaluators=[
                "relevance",
                "groundedness",
                "task_adherence",
                "tool_selection",
            ],
        )
        native_result = asyncio.run(
            FixtureEvaluator().evaluate([], eval_name="fixture")
        )
        with patch(
            "agent_framework_foundry._foundry_evals._poll_eval_run",
            new=AsyncMock(return_value=native_result),
        ):
            asyncio.run(
                grade(
                    sample,
                    evaluator,
                    evaluator_version="fixture",
                    judge_model="fixture",
                )
            )
        criteria = create.call_args.kwargs["testing_criteria"]
        self.assertEqual(
            [entry["evaluator_name"] for entry in criteria],
            [
                "builtin.relevance",
                "builtin.groundedness",
                "builtin.task_adherence",
                "builtin.tool_selection",
            ],
        )
        row = create_run.call_args.kwargs["data_source"]["source"]["content"][0]["item"]
        self.assertTrue(row["context"])
        self.assertEqual(len(row["tool_definitions"]), 2)
        self.assertIn("get_order_summary", str(row["response_messages"]))


if __name__ == "__main__":
    unittest.main()
