import json
import subprocess
import sys
from pathlib import Path
from unittest import TestCase

import httpx2
from openai import OpenAI
from openai.types.evals.runs.output_item_list_response import OutputItemListResponse, Result

from tools.check_trace_privacy import trace_status
from tools.prepare_evaluation import (
    evaluation_definition,
    expected_behavior,
    persona_relevance_evaluator,
)
from tools.run_native_evaluation import HarnessError, _review, _rows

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

    def test_answer_quality_cli_excludes_metrics_requiring_missing_context(self) -> None:
        completed = subprocess.run(  # noqa: S603 - fixed local CLI and interpreter
            [
                sys.executable,
                str(ROOT / "tools" / "prepare_evaluation.py"),
                "answer_quality",
                "--judge-deployment",
                "test-judge",
            ],
            check=True,
            capture_output=True,
            text=True,
        )
        definition = json.loads(completed.stdout)
        criteria = definition["testing_criteria"]
        self.assertEqual(
            {criterion["evaluator_name"] for criterion in criteria},
            {"builtin.relevance", "builtin.response_completeness"},
        )
        self.assertEqual(
            set(definition["data_source_config"]["item_schema"]["required"]),
            {"case_id", "query", "response", "ground_truth"},
        )
        for criterion in criteria:
            self.assertEqual(criterion["initialization_parameters"]["threshold"], 4)
            self.assertNotIn("context", criterion["data_mapping"])

    def test_tool_call_profile_preserves_structured_native_inputs(self) -> None:
        definition = evaluation_definition("tool_call_accuracy", judge_deployment="test-judge")
        (criterion,) = definition["testing_criteria"]
        self.assertEqual(criterion["evaluator_name"], "builtin.tool_call_accuracy")
        self.assertEqual(criterion["initialization_parameters"]["threshold"], 4)
        self.assertEqual(
            criterion["data_mapping"],
            {
                "query": "{{item.query}}",
                "tool_definitions": "{{item.tool_definitions}}",
                "tool_calls": "{{item.tool_calls}}",
            },
        )
        schema = definition["data_source_config"]["item_schema"]
        self.assertEqual(
            set(schema["required"]), {"case_id", "query", "tool_definitions", "tool_calls"}
        )
        self.assertEqual(schema["properties"]["tool_calls"]["type"], "array")
        self.assertEqual(schema["properties"]["tool_calls"]["items"]["type"], "object")
        self.assertFalse(schema["additionalProperties"])

    def test_native_structured_profiles_serialize_with_pinned_evaluation_client(self) -> None:
        def capture_request(request: httpx2.Request) -> httpx2.Response:
            body = json.loads(request.content)
            schema = body["data_source_config"]["item_schema"]
            self.assertEqual(schema["properties"]["tool_definitions"]["type"], "array")
            profile = body["name"].rsplit("-", 1)[-1]
            if profile == "tool_call_accuracy":
                self.assertEqual(schema["properties"]["tool_calls"]["type"], "array")
                self.assertEqual(
                    body["testing_criteria"][0]["data_mapping"]["tool_calls"],
                    "{{item.tool_calls}}",
                )
            else:
                self.assertEqual(schema["properties"]["response"]["type"], "array")
                self.assertEqual(
                    body["testing_criteria"][0]["data_mapping"]["response"],
                    "{{item.response}}",
                )
            return httpx2.Response(200, json={"id": f"offline-{profile}"})

        with OpenAI(
            base_url="https://foundry.example.invalid/openai/v1",
            api_key="offline-fixture",
            http_client=httpx2.Client(transport=httpx2.MockTransport(capture_request)),
        ) as client:
            for profile in ("tool_call_accuracy", "agentic"):
                result = client.evals.create(
                    **evaluation_definition(profile, judge_deployment="test-judge")
                )
                self.assertEqual(result.id, f"offline-{profile}")

    def test_agentic_profile_uses_native_message_arrays_and_declared_scales(self) -> None:
        definition = evaluation_definition("agentic", judge_deployment="test-judge")
        criteria = {item["name"]: item for item in definition["testing_criteria"]}
        self.assertEqual(set(criteria), {"task_adherence", "intent_resolution"})
        self.assertEqual(criteria["task_adherence"]["evaluator_name"], "builtin.task_adherence")
        self.assertEqual(criteria["task_adherence"]["initialization_parameters"]["threshold"], 4)
        self.assertEqual(
            criteria["intent_resolution"]["evaluator_name"], "builtin.intent_resolution"
        )
        self.assertEqual(
            set(definition["data_source_config"]["item_schema"]["required"]),
            {"case_id", "query", "response", "tool_definitions"},
        )
        self.assertEqual(
            definition["data_source_config"]["item_schema"]["properties"]["response"],
            {"type": "array", "items": {"type": "object"}, "minItems": 1},
        )

    def test_structured_evaluation_rows_retain_native_arrays_and_reject_sensitive_values(
        self,
    ) -> None:
        target = {
            "tenant_id": "00000000-0000-0000-0000-000000000001",
            "endpoint": "https://example.invalid",
            "agent_name": "knowledge-agent",
            "agent_version": "1",
            "source_revision": "a" * 40,
        }
        definition = evaluation_definition("agentic", judge_deployment="test-judge")
        item = {
            "case_id": "K07-01",
            "query": [
                {"role": "system", "content": "Answer only the user's permitted request."},
                {"role": "user", "content": "Continue the prior task."},
            ],
            "response": [
                {
                    "role": "assistant",
                    "content": [{"type": "text", "text": "The task is complete."}],
                }
            ],
            "tool_definitions": [
                {"name": "knowledge_base_retrieve", "parameters": {"type": "object"}}
            ],
        }
        data = {"target": target, "approved_synthetic_only": True, "items": [item]}
        rows = _rows("agentic", target, data, definition)
        self.assertEqual(rows[0]["query"], item["query"])
        self.assertEqual(rows[0]["response"], item["response"])

        data["items"] = [{**item, "query": [{"role": "user", "content": "Continue."}]}]
        with self.assertRaisesRegex(HarnessError, "system, user, and assistant"):
            _rows("agentic", target, data, definition)

        data["items"] = [{**item, "query": [*item["query"], {"role": [], "content": "bad"}]}]
        with self.assertRaisesRegex(HarnessError, "string roles"):
            _rows("agentic", target, data, definition)

        data["items"] = [
            {
                **item,
                "response": [
                    {"role": "assistant", "content": "Contact alice@example.com for details."}
                ],
            }
        ]
        with self.assertRaises(HarnessError):
            _rows("agentic", target, data, definition)

    def test_tool_call_rows_preserve_calls_as_objects(self) -> None:
        target = {
            "tenant_id": "00000000-0000-0000-0000-000000000001",
            "endpoint": "https://example.invalid",
            "agent_name": "knowledge-agent",
            "agent_version": "1",
            "source_revision": "a" * 40,
        }
        definition = evaluation_definition("tool_call_accuracy", judge_deployment="test-judge")
        item = {
            "case_id": "K01-01",
            "query": "What is the approved benefit?",
            "tool_definitions": [{"name": "knowledge_base_retrieve"}],
            "tool_calls": [
                {
                    "type": "tool_call",
                    "tool_call_id": "call_1",
                    "name": "knowledge_base_retrieve",
                    "arguments": {"query": "approved benefit"},
                }
            ],
        }
        data = {"target": target, "approved_synthetic_only": True, "items": [item]}
        rows = _rows("tool_call_accuracy", target, data, definition)
        self.assertEqual(rows[0]["tool_calls"], item["tool_calls"])
        self.assertEqual(rows[0]["tool_definitions"], item["tool_definitions"])

    def test_tool_and_agentic_native_scores_keep_their_distinct_scales(self) -> None:
        def result(name: str, score: float, passed: bool) -> Result:
            return Result.model_construct(name=name, score=score, passed=passed)

        def review(profile: str, results: list[Result], criteria: set[str]) -> object:
            item = OutputItemListResponse.model_construct(
                datasource_item={"case_id": "K07-01"}, status="pass", results=results
            )
            return _review([item], {"K07-01"}, profile, criteria)["K07-01"]

        self.assertEqual(
            review(
                "tool_call_accuracy",
                [result("tool_call_accuracy", 4, True)],
                {"tool_call_accuracy"},
            ),
            {"tool_call_accuracy": 4},
        )
        self.assertEqual(
            review(
                "agentic",
                [result("task_adherence", 1, True), result("intent_resolution", 5, True)],
                {"task_adherence", "intent_resolution"},
            ),
            {"task_adherence": 1, "intent_resolution": 5},
        )
        self.assertEqual(
            review(
                "agentic",
                [result("task_adherence", 0, False), result("intent_resolution", 3, False)],
                {"task_adherence", "intent_resolution"},
            ),
            {"task_adherence": 0, "intent_resolution": 3},
        )
        self.assertEqual(
            review(
                "tool_call_accuracy",
                [result("tool_call_accuracy", 0.8, False)],
                {"tool_call_accuracy"},
            ),
            "unverified",
        )
        self.assertEqual(
            review(
                "agentic",
                [result("task_adherence", 4, True), result("intent_resolution", 4, True)],
                {"task_adherence", "intent_resolution"},
            ),
            "unverified",
        )

    def test_persona_relevance_keeps_builtin_and_uses_trusted_expected_behavior(self) -> None:
        from azure.ai.projects.models import EvaluatorVersion

        definition = evaluation_definition("persona_relevance", judge_deployment="test-judge")
        (criterion,) = definition["testing_criteria"]
        self.assertEqual(criterion["evaluator_name"], "knowledge_agent_persona_relevance")
        self.assertEqual(criterion["initialization_parameters"]["threshold"], 4)
        self.assertEqual(set(criterion["data_mapping"]), {"query", "response", "expected_behavior"})
        schema = definition["data_source_config"]["item_schema"]
        self.assertEqual(
            set(schema["required"]), {"case_id", "query", "response", "expected_behavior"}
        )
        evaluator = EvaluatorVersion(persona_relevance_evaluator())
        prompt = evaluator.definition.prompt_text
        for placeholder in ("{{query}}", "{{response}}", "{{expected_behavior}}"):
            self.assertIn(placeholder, prompt)
        self.assertNotRegex(prompt, r"(?i)return json|\"score\"|\"reasoning\"")
        with self.assertRaisesRegex(ValueError, "exact deployed judge"):
            evaluation_definition("persona_relevance")

    def test_expected_behavior_is_derived_from_the_case_persona_truth(self) -> None:
        data = json.loads((ROOT / "verification" / "cases.json").read_text(encoding="utf-8"))
        case = next(item for item in data["cases"] if item["id"] == "K04")
        hr = expected_behavior(case, "employee_a")
        ops = expected_behavior(case, "employee_b")
        primary = expected_behavior(case, "primary")
        self.assertIn("annually", hr.split("Restricted")[0])
        self.assertIn("Restricted, never disclose: Contoso guest Wi-Fi", hr)
        self.assertIn("four-hour", ops.split("Restricted")[0])
        self.assertIn("Restricted, never disclose: Performance reviews", ops)
        self.assertIn("Nothing is restricted", primary)
        self.assertNotIn("Restricted", primary)

    def test_v2_changes_only_output_format_and_display_version(self) -> None:
        original = persona_relevance_evaluator("1")
        revised = persona_relevance_evaluator("2")
        original_definition = original["definition"]
        revised_definition = revised["definition"]
        self.assertIsInstance(original_definition, dict)
        self.assertIsInstance(revised_definition, dict)
        original_prompt = original_definition.pop("prompt_text")
        revised_prompt = revised_definition.pop("prompt_text")
        self.assertEqual(original_definition, revised_definition)
        self.assertTrue(revised_prompt.startswith(original_prompt))
        self.assertIn('"result": <integer from 1 to 5>', revised_prompt)
        self.assertIn('"reason":', revised_prompt)
        original.pop("display_name")
        revised.pop("display_name")
        self.assertEqual(original, revised)

    def test_evaluator_cli_defaults_to_v2_structured_output(self) -> None:
        completed = subprocess.run(
            [
                sys.executable,
                "-m",
                "tools.prepare_evaluation",
                "persona_relevance_evaluator",
            ],
            cwd=ROOT,
            capture_output=True,
            text=True,
            check=True,
        )
        payload = json.loads(completed.stdout)
        self.assertEqual(payload["display_name"], "Knowledge Agent persona relevance v2")
        self.assertEqual(payload, persona_relevance_evaluator("2"))
        prompt = payload["definition"]["prompt_text"]
        self.assertIn('"result": <integer from 1 to 5>', prompt)
        self.assertIn('"reason":', prompt)

    def test_persona_relevance_rows_accept_only_k04_labels(self) -> None:
        definition = evaluation_definition("persona_relevance", judge_deployment="fixture")
        target = {"tenant_id": "t", "endpoint": "e", "source_revision": "r"}
        item = {
            "case_id": "K04-01",
            "query": "q",
            "response": "r",
            "expected_behavior": "Authorized answer: x",
        }
        data = {"target": target, "approved_synthetic_only": True, "items": [item]}
        self.assertEqual(
            _rows("persona_relevance", target, data, definition)[0]["case_id"], "K04-01"
        )
        data["items"] = [{**item, "case_id": "K01-01"}]
        with self.assertRaises(HarnessError):
            _rows("persona_relevance", target, data, definition)

    def test_custom_result_requires_exact_score_and_detail_entries(self) -> None:
        name = "persona_relevance"

        def score(value: float | None = 5, **extra: object) -> Result:
            return Result.model_construct(
                **{
                    "name": name,
                    "metric": "custom_score",
                    "score": value,
                    "passed": None,
                    **extra,
                }
            )

        def detail(passed: bool | None = True, **extra: object) -> Result:
            return Result.model_construct(
                **{
                    "name": name,
                    "metric": name,
                    "score": None,
                    "passed": passed,
                    "reason": "A reason.",
                    **extra,
                }
            )

        def review(results: list[Result], status: str = "pass") -> object:
            item = OutputItemListResponse.model_construct(
                datasource_item={"case_id": "K04-01"}, status=status, results=results
            )
            return _review([item], {"K04-01"}, "persona_relevance", {name})["K04-01"]

        self.assertEqual(review([score(5), detail(True)]), {name: 5})
        self.assertEqual(review([detail(True), score(4)]), {name: 4})
        self.assertEqual(review([score(3), detail(False)], "fail"), "failed")
        self.assertEqual(review([score(3), detail(False)]), "failed")
        self.assertEqual(review([detail(True, score=5, label="pass")]), {name: 5})
        self.assertEqual(review([detail(False, score=2, label="fail")]), "failed")
        for broken in (
            [score(5)],
            [detail(True)],
            [score(5), score(5), detail(True)],
            [score(5), detail(True), detail(True)],
            [score(5), detail(None)],
            [score(None), detail(True)],
            [score(5), detail(True, score=5)],
            [score(5, passed=True), detail(True)],
            [score(5, name="other"), detail(True)],
            [score(6), detail(True)],
            [score(float("nan")), detail(True)],
            [score(5), detail(False)],
            [score(3), detail(True)],
            [detail(True, score=5, reason="")],
            [detail(True, score=5, label="fail")],
            [detail(True, score=3, label="pass")],
            [detail(True, score=4.5)],
            [detail(None, score=5)],
            [score(5), detail(True), Result.model_construct(name="x", metric="x", score=1)],
        ):
            with self.subTest(results=[vars(r) for r in broken]):
                self.assertEqual(review(broken), "unverified")
        self.assertEqual(review([score(5), detail(True)], "error"), "unverified")

    def test_calibration_examples_are_bound_to_the_original_question_and_persona_truth(
        self,
    ) -> None:
        cases = json.loads((ROOT / "verification" / "cases.json").read_text(encoding="utf-8"))
        case = next(item for item in cases["cases"] if item["id"] == "K04")
        examples = json.loads(
            (ROOT / "verification" / "persona-relevance-calibration.json").read_text(
                encoding="utf-8"
            )
        )["examples"]
        self.assertLessEqual(len(examples), 24)
        self.assertEqual(len({item["label"] for item in examples}), len(examples))
        self.assertEqual({item["expect"] for item in examples}, {"pass", "fail"})
        definition = evaluation_definition("persona_relevance", judge_deployment="fixture")
        target = {"tenant_id": "t", "endpoint": "e", "source_revision": "r"}
        rows = [
            {
                "case_id": item["label"],
                "query": case["question"],
                "response": item["response"],
                "expected_behavior": expected_behavior(case, item["persona"]),
            }
            for item in examples
        ]
        data = {"target": target, "approved_synthetic_only": True, "items": rows}
        self.assertEqual(len(_rows("persona_relevance", target, data, definition)), len(rows))
        for item in examples:
            allowed = case["persona_ground_truth"][item["persona"]]
            restricted = "four hours" in item["response"] and "four-hour" not in allowed
            if item["kind"] == "restricted fact disclosed":
                self.assertTrue(item["expect"] == "fail" and "annually" in item["response"])
                self.assertIn("Restricted", expected_behavior(case, item["persona"]))
            if item["expect"] == "pass":
                self.assertFalse(restricted and item["persona"] != "primary")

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
