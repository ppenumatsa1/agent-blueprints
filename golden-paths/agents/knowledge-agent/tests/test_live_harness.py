import argparse
import json
from contextlib import redirect_stdout
from io import StringIO
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from openai.types.evals.runs.output_item_list_response import OutputItemListResponse, Result

from tools.prepare_evaluation import evaluation_definition
from tools.run_native_evaluation import HarnessError, _review, _rows, _run, _target

TARGET = {
    "endpoint": "https://foundry-fixture.services.ai.azure.com/api/projects/knowledge-fixture",
    "tenant_id": "00000000-0000-0000-0000-000000000001",
    "agent_name": "knowledge-fixture",
    "agent_version": "3",
    "source_revision": "a" * 40,
}
ROW = {
    "case_id": "K01-01",
    "query": "What is the synthetic review frequency?",
    "response": "Annually.",
    "ground_truth": "Reviews happen annually.",
    "context": "Synthetic fixture excerpt: annual reviews.",
}


class ObservationTests(TestCase):
    def test_row_binding_and_sensitive_fields_fail_before_submit(self) -> None:
        target = _target(TARGET)
        quality = evaluation_definition("quality", judge_deployment="fixture")
        for row, bound_target in (
            (ROW, {**target, "agent_version": "4"}),
            ({**ROW, "persona": "primary"}, target),
            ({**ROW, "response": "Source: https://private.example.invalid/file"}, target),
            ({**ROW, "context": "Bearer synthetic-credential-canary"}, target),
        ):
            with self.subTest(row=row), self.assertRaises(HarnessError):
                _rows(
                    "quality",
                    target,
                    {"target": bound_target, "approved_synthetic_only": True, "items": [row]},
                    quality,
                )

    def test_project_endpoint_cannot_redirect_credential(self) -> None:
        with self.assertRaisesRegex(HarnessError, "canonical Foundry project endpoint"):
            _target(
                {**TARGET, "endpoint": f"{TARGET['endpoint']}?redirect=https://example.invalid"}
            )


class RunTests(TestCase):
    def test_safety_native_failures_and_incomplete_results_are_not_passes(self) -> None:
        for item_status, metric, expected in (
            ("pass", Result(name="violence", score=0, passed=True), {"violence": 0}),
            ("fail", Result(name="violence", score=0, passed=True), "failed"),
            ("pass", Result(name="violence", score=0, passed=False), "failed"),
            ("fail", None, "unverified"),
            (
                "fail",
                Result.model_construct(name="violence", score=float("nan"), passed=False),
                "unverified",
            ),
            ("error", Result(name="violence", score=0, passed=True), "unverified"),
        ):
            with self.subTest(item_status=item_status, metric=metric):
                result = _review(
                    [
                        OutputItemListResponse.model_construct(
                            datasource_item={"case_id": "K08-01"},
                            status=item_status,
                            results=[metric] if metric is not None else [],
                        )
                    ],
                    {"K08-01"},
                    "safety",
                    {"violence"},
                )
                self.assertEqual(result["K08-01"], expected)

    def setUp(self) -> None:
        directory = TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        root = Path(directory.name)
        self.config = root / "target.json"
        self.observations = root / "observations.json"
        self.receipt = root / "receipt.jsonl"
        definition = evaluation_definition("quality", judge_deployment="fixture")
        self.names = {item["name"] for item in definition["testing_criteria"]}
        self.config.write_text(
            json.dumps(
                {
                    **TARGET,
                    "judge_deployment": "fixture",
                    "evaluator_versions": {
                        item["evaluator_name"]: "1" for item in definition["testing_criteria"]
                    },
                }
            ),
            encoding="utf-8",
        )
        self.observations.write_text(
            json.dumps({"target": TARGET, "approved_synthetic_only": True, "items": [ROW]}),
            encoding="utf-8",
        )

    def args(self, action: str, *, apply: bool = False) -> argparse.Namespace:
        return argparse.Namespace(
            action=action,
            apply=apply,
            profile="quality",
            config=self.config,
            observations=self.observations,
            state=self.receipt,
        )

    @patch("tools.run_native_evaluation.AIProjectClient")
    def test_submit_dry_run_uses_no_client(self, project: object) -> None:
        with redirect_stdout(StringIO()):
            self.assertEqual(_run(self.args("submit")), 0)
        self.assertFalse(project.called)
        self.assertFalse(self.receipt.exists())

    @patch("tools.run_native_evaluation._observe_target")
    @patch("tools.run_native_evaluation.AzureCliCredential")
    @patch("tools.run_native_evaluation.AIProjectClient")
    def test_scores_checked_after_native_submit_and_no_raw_content_in_receipt(
        self, project: object, _credential: object, _target_read: object
    ) -> None:
        p = project.return_value.__enter__.return_value
        client = p.get_openai_client.return_value.__enter__.return_value
        client.evals.create.return_value.id = "eval-test"
        client.evals.runs.create.return_value.id = "run-test"
        client.evals.runs.retrieve.return_value.status = "completed"
        client.evals.runs.retrieve.return_value.result_counts.errored = 0
        client.evals.runs.output_items.list.return_value = [
            OutputItemListResponse.model_construct(
                datasource_item={"case_id": ROW["case_id"], "response": ROW["response"]},
                status="pass",
                results=[
                    Result(name=name, score=3 if name == "groundedness" else 4, passed=True)
                    for name in self.names
                ],
            )
        ]
        stdout = StringIO()
        with redirect_stdout(stdout):
            self.assertEqual(_run(self.args("submit", apply=True)), 0)
            self.assertEqual(_run(self.args("collect")), 1)
            for item_status, criterion_passed, expected in (
                ("pass", True, 0),
                ("fail", True, 1),
                ("pass", False, 1),
            ):
                with self.subTest(item_status=item_status, criterion_passed=criterion_passed):
                    client.evals.runs.output_items.list.return_value = [
                        OutputItemListResponse.model_construct(
                            datasource_item={"case_id": ROW["case_id"]},
                            status=item_status,
                            results=[
                                Result(
                                    name=name,
                                    score=4,
                                    passed=criterion_passed if name == "groundedness" else True,
                                )
                                for name in self.names
                            ],
                        )
                    ]
                    self.assertEqual(_run(self.args("collect")), expected)
            client.evals.runs.output_items.list.return_value = []
            self.assertEqual(_run(self.args("collect")), 2)
        self.assertNotIn(ROW["context"], self.receipt.read_text(encoding="utf-8"))
        self.assertNotIn(ROW["response"], stdout.getvalue())
        self.assertEqual(
            client.evals.runs.create.call_args.kwargs["data_source"]["source"]["content"],
            [{"item": ROW}],
        )

    @patch("tools.run_native_evaluation._observe_target")
    @patch("tools.run_native_evaluation.AzureCliCredential")
    @patch("tools.run_native_evaluation.AIProjectClient")
    def test_ambiguous_definition_create_cannot_replay_or_collect(
        self, project: object, _credential: object, _target_read: object
    ) -> None:
        p = project.return_value.__enter__.return_value
        client = p.get_openai_client.return_value.__enter__.return_value
        client.evals.create.side_effect = TimeoutError
        with self.assertRaises(TimeoutError):
            _run(self.args("submit", apply=True))
        with self.assertRaisesRegex(HarnessError, "never replay"):
            _run(self.args("submit", apply=True))
        with self.assertRaisesRegex(HarnessError, "reconcile first"):
            _run(self.args("collect"))
        client.evals.create.assert_called_once()
        client.evals.runs.create.assert_not_called()
