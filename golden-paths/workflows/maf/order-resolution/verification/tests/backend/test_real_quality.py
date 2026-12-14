import asyncio
import copy
import json
import tempfile
import unittest
from pathlib import Path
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

from evaluations.real_quality import (
    EvaluationReceipt,
    _digest,
    _private_output,
    _ReceiptProxy,
    capture,
    grade,
    interpret_grade,
    sample_to_item,
)


class FixtureModel(FunctionInvocationLayer, ChatMiddlewareLayer, BaseChatClient):
    def __init__(self, tool):
        super().__init__()
        self.tool = tool
        self.turn = 0

    async def _inner_get_response(self, *, messages, stream, options, **kwargs):
        for tool in options["tools"]:
            tool.parameters()["additionalProperties"] = False
        self.turn += 1
        content = (
            Content.from_function_call("call-1", self.tool, arguments={})
            if self.turn == 1
            else "Synthetic summary."
        )
        return ChatResponse(
            messages=[Message("assistant", [content])], response_id="fixture-response"
        )


class FixtureEvaluator:
    def __init__(self, *, error_code=None):
        self.error_code = error_code

    async def evaluate(self, items, *, eval_name):
        return EvalResults(
            provider="fixture",
            items=[
                EvalItemResult(
                    item_id="sample",
                    status="completed",
                    error_code=self.error_code,
                    scores=[
                        EvalScoreResult("relevance", 4, True),
                        EvalScoreResult("groundedness", 5, True),
                        EvalScoreResult("task_adherence", 1, True),
                        EvalScoreResult("tool_selection", 1, True),
                    ],
                )
            ],
        )


class RealQualityContractTests(unittest.TestCase):
    def sample(self, case="ORS-010", tool="get_order_summary"):
        return asyncio.run(
            capture(case, FixtureModel(tool), source_revision="a" * 40, model="fixture")
        )

    def test_evidence_stays_outside_standalone_copy_and_git_worktree(self):
        with tempfile.TemporaryDirectory() as path:
            root = Path(path).resolve()
            checkout = root / "checkout"
            project = checkout / "order-resolution"
            module = project / "verification" / "evaluations" / "real_quality.py"
            checkout.mkdir()
            with patch("evaluations.real_quality.__file__", str(module)):
                with self.assertRaisesRegex(ValueError, "outside the repository"):
                    _private_output(project / "sample.json")
                self.assertEqual(_private_output(root / "sample.json"), root / "sample.json")
                (checkout / ".git").write_text("gitdir: worktree", encoding="utf-8")
                with self.assertRaisesRegex(ValueError, "outside the repository"):
                    _private_output(checkout / "sample.json")

    def test_capture_snapshots_tool_declarations_and_discloses_fixture(self):
        for case, tool in (
            ("ORS-007", "get_payment_summary"),
            ("ORS-010", "get_order_summary"),
        ):
            with self.subTest(case=case):
                sample = self.sample(case, tool)
                item, complete, expected = sample_to_item(sample)
                self.assertTrue(complete and expected)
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
                sample["model_origin"] = "foundry"
                sample["sha256"] = _digest(sample)
                report = asyncio.run(
                    grade(
                        sample,
                        FixtureEvaluator(),
                        evaluator_version="fixture",
                        judge_model="fixture",
                    )
                )
                self.assertTrue(all(v["status"] == "passed" for v in report["dimensions"].values()))

    def test_completed_native_item_with_an_error_cannot_pass(self):
        sample = self.sample()
        sample["model_origin"] = "foundry"
        sample["sha256"] = _digest(sample)
        with self.assertRaisesRegex(RuntimeError, "returned an error"):
            asyncio.run(
                grade(
                    sample,
                    FixtureEvaluator(error_code="InvalidInput"),
                    evaluator_version="fixture",
                    judge_model="fixture",
                )
            )

    def test_invalid_or_tampered_samples_fail_closed(self):
        sample = self.sample()

        def mutate(sample, change):
            item = copy.deepcopy(sample)
            change(item)
            item["sha256"] = _digest(item)
            with self.assertRaises((ValueError, KeyError)):
                sample_to_item(item)

        mutate(sample, lambda s: s.update(response_id=None))
        mutate(sample, lambda s: s.update(source_revision="a" * 41))
        mutate(sample, lambda s: s.update(fixture_boundary="production"))
        mutate(sample, lambda s: s.update(latency_ms=120001))
        mutate(sample, lambda s: s.update(model_usage={"input_token_count": -1}))
        mutate(sample, lambda s: s.update(response_model={"unexpected": "metadata"}))
        mutate(sample, lambda s: s["messages"][1].update(call_id="other"))
        mutate(sample, lambda s: s["tool_observations"][0]["event"].update(call_id="other"))
        mutate(
            sample,
            lambda s: s["declarations"]["tools"][0]["parameters"].update(properties={"x": {}}),
        )
        mutate(
            sample,
            lambda s: s["tool_observations"][1]["event"].update(policy_digest="sha256:" + "0" * 64),
        )
        mutate(
            sample,
            lambda s: s["tool_observations"].__setitem__(
                slice(3, 5), list(reversed(s["tool_observations"][3:5]))
            ),
        )
        mutate(sample, lambda s: s["messages"].append(copy.deepcopy(s["messages"][1])))
        mutate(
            sample,
            lambda s: s["messages"].append(
                {"role": "assistant", "type": "reasoning", "text": "secret"}
            ),
        )
        sample["query"] = "corrupted"
        with self.assertRaisesRegex(ValueError, "digest"):
            sample_to_item(sample)

    def test_wrong_fixture_tool_cannot_return_projection(self):
        with self.assertRaisesRegex(RuntimeError, "did not produce"):
            self.sample("ORS-010", "get_payment_summary")

    def test_native_scales_need_scores_not_guessed_rationale(self):
        self.assertEqual(interpret_grade(EvalScoreResult("r", 4, True), "1-5")["status"], "passed")
        self.assertEqual(interpret_grade(EvalScoreResult("r", 3, True), "1-5")["status"], "failed")
        self.assertEqual(
            interpret_grade(EvalScoreResult("r", None, True), "binary")["status"],
            "unverified",
        )
        self.assertEqual(
            interpret_grade(EvalScoreResult("r", 0.8, True), "1-5")["status"],
            "unverified",
        )
        result = interpret_grade(
            SimpleNamespace(score=0.8, passed=True, sample={"reason": "explanation"}),
            "binary",
        )
        self.assertEqual(
            (result["score"], result["native_result"], result["rationale"]),
            (0.8, True, "explanation"),
        )
        result = interpret_grade(
            SimpleNamespace(score=4, passed=None, sample={"reason": "explanation"}),
            "1-5",
        )
        self.assertEqual(
            (result["status"], result["score"], result["rationale"]),
            ("unverified", 4, "explanation"),
        )
        self.assertEqual(
            interpret_grade(EvalScoreResult("r", 0, False), "binary")["status"],
            "failed",
        )

    def test_pending_receipt_retains_partial_ids_and_refuses_repeat(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "receipt.json"
            sample = {"sha256": "abc"}
            receipt = EvaluationReceipt(path, sample)
            runs = SimpleNamespace(create=AsyncMock(side_effect=RuntimeError("ambiguous")))
            evals = SimpleNamespace(
                create=AsyncMock(return_value=SimpleNamespace(id="eval-1")), runs=runs
            )
            proxy = _ReceiptProxy(SimpleNamespace(evals=evals), receipt, "client")
            asyncio.run(proxy.evals.create())
            with self.assertRaisesRegex(RuntimeError, "ambiguous"):
                asyncio.run(proxy.evals.runs.create())
            state = json.loads(path.read_text())
            self.assertEqual(state["eval_id"], "eval-1")
            self.assertEqual(state["status"], "runs_create_pending")
            with self.assertRaises(ValueError):
                EvaluationReceipt(path, sample)

    def test_acknowledgment_write_failure_reports_id_without_retry(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "receipt.json"
            sample = {"sha256": "abc"}
            receipt = EvaluationReceipt(path, sample)
            create = AsyncMock(return_value=SimpleNamespace(id="eval-ack"))
            proxy = _ReceiptProxy(
                SimpleNamespace(evals=SimpleNamespace(create=create)), receipt, "client"
            )
            update = receipt.update

            def failing_update(**changes):
                if changes["status"] == "evals_created":
                    raise OSError("disk write failed")
                update(**changes)

            with patch.object(receipt, "update", side_effect=failing_update):
                with self.assertRaisesRegex(RuntimeError, "eval_id eval-ack"):
                    asyncio.run(proxy.evals.create())
            self.assertEqual(create.await_count, 1)
            self.assertEqual(json.loads(path.read_text())["status"], "evals_create_pending")
            with self.assertRaises(ValueError):
                EvaluationReceipt(path, sample)


if __name__ == "__main__":
    unittest.main()
