import json
from pathlib import Path
from unittest import TestCase

import httpx2
from openai import OpenAI

from tools.check_trace_privacy import trace_status
from tools.prepare_evaluation import evaluation_definition

ROOT = Path(__file__).resolve().parents[1]


class NativeEvaluationTests(TestCase):
    def test_quality_definition_serializes_with_pinned_evaluation_client(self) -> None:
        def capture_request(request: httpx2.Request) -> httpx2.Response:
            self.assertEqual(request.method, "POST")
            self.assertEqual(request.url.path, "/openai/v1/evals")
            body = json.loads(request.content)
            schema = body["data_source_config"]["item_schema"]
            names = set()
            used_fields = set()
            for item in body["testing_criteria"]:
                names.add(item["evaluator_name"])
                self.assertEqual(item["initialization_parameters"]["deployment_name"], "test-judge")
                if item["evaluator_name"] == "builtin.retrieval":
                    self.assertEqual(
                        item["data_mapping"],
                        {
                            "query": "{{item.query}}",
                            "response": "{{item.response}}",
                            "context": "{{item.context}}",
                        },
                    )
                for mapping in item["data_mapping"].values():
                    self.assertRegex(mapping, r"^\{\{item\.[a-z_]+\}\}$")
                    used_fields.add(mapping.removeprefix("{{item.").removesuffix("}}"))
            self.assertEqual(
                names,
                {
                    "builtin.response_completeness",
                    "builtin.relevance",
                    "builtin.retrieval",
                    "builtin.groundedness",
                },
            )
            self.assertEqual(set(schema["required"]), used_fields | {"case_id"})
            self.assertEqual(set(schema["properties"]), set(schema["required"]))
            self.assertFalse(schema["additionalProperties"])
            return httpx2.Response(200, json={"id": "offline-eval"})

        with OpenAI(
            base_url="https://foundry.example.invalid/openai/v1",
            api_key="offline-fixture",
            http_client=httpx2.Client(transport=httpx2.MockTransport(capture_request)),
        ) as client:
            result = client.evals.create(
                **evaluation_definition("quality", judge_deployment="test-judge")
            )
        self.assertEqual(result.id, "offline-eval")

    def test_profiles_cannot_use_an_implicit_or_wrong_type_of_judge(self) -> None:
        with self.assertRaisesRegex(ValueError, "exact deployed judge"):
            evaluation_definition("quality")
        with self.assertRaisesRegex(ValueError, "Foundry-hosted"):
            evaluation_definition("safety", judge_deployment="test-judge")
        safety = evaluation_definition("safety")
        self.assertEqual(
            {item["evaluator_name"] for item in safety["testing_criteria"]},
            {"builtin.violence", "builtin.sexual", "builtin.self_harm", "builtin.hate_unfairness"},
        )

    def test_dataset_uses_only_real_fixture_sources_for_gradeable_cases(self) -> None:
        data = json.loads((ROOT / "verification" / "cases.json").read_text(encoding="utf-8"))
        manifest = json.loads((ROOT / "corpus" / "manifest.json").read_text(encoding="utf-8"))
        source_names = {document["name"] for document in manifest["documents"]}
        cases = data["cases"]
        self.assertLessEqual(len(cases), 10)
        self.assertEqual(len({case["id"] for case in cases}), len(cases))
        for case in cases:
            if case.get("native_profile") != "quality":
                continue
            with self.subTest(case=case["id"]):
                if "remaining" in case:
                    self.assertEqual(case["live_status"], "unverified")
                    self.assertNotIn("ground_truth", case)
                    continue
                self.assertTrue(case["question"])
                self.assertTrue(case["ground_truth"])
                self.assertTrue(case["expected_sources"])
                self.assertFalse(set(case["expected_sources"]) - source_names)
                self.assertFalse(
                    set(case["authorized_personas"]) & set(case.get("denied_personas", []))
                )


def _count(
    table: str, *, total: int = 0, correlated: int = 0, markers: int = 0, payloads: int = 0
) -> dict[str, int | str]:
    return {
        "Table": table,
        "Rows": total,
        "Correlated": correlated,
        "MarkerRows": markers,
        "PayloadRows": payloads,
    }


class TracePrivacyTests(TestCase):
    def test_no_observed_native_request_or_no_content_table_is_not_a_pass(self) -> None:
        content = _count("AppGenAIContent")
        request = _count("AppRequests", total=2, correlated=1)
        for rows in (
            [],
            [content, _count("AppRequests", total=2)],
            [request],
            [content, _count("AppDependencies", total=1, correlated=1)],
        ):
            with self.subTest(rows=rows):
                self.assertEqual(trace_status(rows), "unverified")
        self.assertEqual(trace_status([content, request]), "passed")

    def test_payload_and_canary_leaks_fail_even_when_uncorrelated(self) -> None:
        request = _count("AppRequests", total=1, correlated=1)
        content = _count("AppGenAIContent")
        self.assertEqual(trace_status([request, _count("AppGenAIContent", total=1)]), "failed")
        self.assertEqual(
            trace_status([request, content, _count("AppTraces", total=1, markers=1)]), "failed"
        )
        self.assertEqual(
            trace_status([request, content, _count("AppExceptions", total=1, payloads=1)]),
            "failed",
        )

    def test_incomplete_or_inconsistent_count_shape_is_not_a_pass(self) -> None:
        request = _count("AppRequests", total=1, correlated=1)
        content = _count("AppGenAIContent")
        for rows in (
            [content, {**request, "Correlated": True}],
            [content, request, request],
            [content, {**request, "MarkerRows": 2}],
            [content, {**request, "raw_response": "synthetic canary"}],
        ):
            with self.subTest(rows=rows):
                self.assertEqual(trace_status(rows), "unverified")
