import asyncio
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch

from agent_framework import Content, EvalItem, EvalResults, FunctionTool, Message
from agent_framework.foundry import FoundryEvals

from evaluations.real_quality import EvaluationReceipt, _ReceiptProxy


class NativeEvaluationAdapterTests(unittest.TestCase):
    def test_pinned_foundry_serializes_actual_sample_and_records_acknowledgments(self):
        create = AsyncMock(return_value=SimpleNamespace(id="eval-1"))
        create_run = AsyncMock(return_value=SimpleNamespace(id="run-1"))
        client = SimpleNamespace(
            evals=SimpleNamespace(create=create, runs=SimpleNamespace(create=create_run))
        )
        item = EvalItem(
            [
                Message("system", ["Use only authorized tools."]),
                Message("user", ["Read the order."]),
                Message(
                    "assistant",
                    [Content.from_function_call("call-1", "get_order_summary", arguments={})],
                ),
                Message(
                    "tool",
                    [Content.from_function_result("call-1", result={"order_id": "synthetic"})],
                ),
                Message("assistant", ["Synthetic order."]),
            ],
            tools=[
                FunctionTool(
                    name="get_order_summary",
                    description="Read order",
                    input_model={"type": "object", "properties": {}},
                )
            ],
            context='{"order_id":"synthetic"}',
        )
        with tempfile.TemporaryDirectory() as directory:
            receipt = EvaluationReceipt(Path(directory) / "receipt.json", {"sha256": "fixture"})
            evaluator = FoundryEvals(
                client=_ReceiptProxy(client, receipt, "client"),
                model="fixture",
                evaluators=[
                    "relevance",
                    "groundedness",
                    "task_adherence",
                    "tool_selection",
                ],
            )
            with patch(
                "agent_framework_foundry._foundry_evals._poll_eval_run",
                new=AsyncMock(return_value=EvalResults(provider="fixture")),
            ):
                asyncio.run(evaluator.evaluate([item], eval_name="fixture"))
            self.assertEqual(receipt.state["eval_id"], "eval-1")
            self.assertEqual(receipt.state["run_id"], "run-1")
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
        self.assertEqual(
            criteria[1]["data_mapping"],
            {
                "query": "{{item.query}}",
                "response": "{{item.response}}",
                "context": "{{item.context}}",
                "tool_definitions": "{{item.tool_definitions}}",
            },
        )
        self.assertNotIn("tool_definitions", criteria[0]["data_mapping"])
        row = create_run.call_args.kwargs["data_source"]["source"]["content"][0]["item"]
        self.assertEqual(row["context"], '{"order_id":"synthetic"}')
        self.assertEqual(row["tool_definitions"][0]["name"], "get_order_summary")
        self.assertIn("get_order_summary", str(row["response_messages"]))


if __name__ == "__main__":
    unittest.main()
