import json
import unittest

import httpx
from openai import BadRequestError, OpenAI

from compare import load_dataset
from model_quality import check_case, parse_scores, safe_error


def message(text):
    return {
        "type": "message",
        "id": "msg_fixture",
        "role": "assistant",
        "status": "completed",
        "content": [{"type": "output_text", "text": text, "annotations": []}],
    }


def call(name="get_order_summary", args="{}"):
    return {
        "type": "function_call",
        "name": name,
        "arguments": args,
        "call_id": "call_fixture",
        "id": "fc_fixture",
        "status": "completed",
    }


class ModelQualityTests(unittest.TestCase):
    def run_case(self, outputs):
        requests = []

        def responder(request):
            requests.append(json.loads(request.content))
            return httpx.Response(
                200,
                json={
                    "id": f"resp_fixture{len(requests)}",
                    "status": "completed",
                    "output": outputs[len(requests) - 1],
                    "usage": None,
                },
            )

        with OpenAI(
            base_url="https://test.openai.azure.com/openai/v1/",
            api_key=lambda: "fixture-not-a-credential",
            http_client=httpx.Client(transport=httpx.MockTransport(responder)),
        ) as client:
            result = check_case(
                client.responses.create,
                load_dataset("evaluation-v1")["ORS-010"],
                "generator",
                "judge",
            )
        return result, requests

    def test_matched_call_uses_stateless_fixture_and_threshold_at_four(self):
        result, requests = self.run_case(
            [
                [call()],
                [message("Synthetic order shipped.")],
                [
                    message(
                        '{"relevance":4,"groundedness":4,"task_adherence":1,"tool_selection":1}'
                    )
                ],
            ]
        )
        self.assertEqual(result["tool_routing"], "passed")
        self.assertEqual(result["model_quality"], "passed")
        self.assertEqual(result["protected_read"], "unverified")
        self.assertEqual(
            [body["model"] for body in requests], ["generator", "generator", "judge"]
        )
        self.assertTrue(all(body["store"] is False for body in requests))
        continuation = requests[1]["input"][-1]
        self.assertEqual(continuation["call_id"], "call_fixture")
        self.assertEqual(json.loads(continuation["output"])["order_id"], "ORDER-HIGH")
        self.assertEqual(len(result["responses"]), 3)
        self.assertNotIn("Synthetic order shipped.", json.dumps(result))

    def test_wrong_extra_missing_or_nonempty_calls_never_execute_fixture(self):
        for response in (
            [call("get_payment_summary")],
            [call(args='{"order":"OTHER"}')],
            [call(), call()],
            [message("No call.")],
        ):
            with self.subTest(response=response):
                result, requests = self.run_case([response])
                self.assertEqual(result["fixture_tool_calls"], 0)
                self.assertEqual(result["tool_routing"], "failed")
                self.assertEqual(result["model_quality"], "unverified")
                self.assertEqual(len(requests), 1)

    def test_below_threshold_does_not_pass_even_when_routing_passes(self):
        result, _ = self.run_case(
            [
                [call()],
                [message("Synthetic order shipped.")],
                [
                    message(
                        '{"relevance":4,"groundedness":3,"task_adherence":1,"tool_selection":1}'
                    )
                ],
            ]
        )
        self.assertEqual(result["tool_routing"], "passed")
        self.assertEqual(result["model_quality"], "failed")
        self.assertEqual(result["dimensions"]["groundedness"], "failed")

    def test_missing_duplicate_boolean_and_wrong_scale_scores_rejected(self):
        for raw in (
            '{"relevance":4}',
            '{"relevance":4,"relevance":5,"groundedness":4,"task_adherence":1,"tool_selection":1}',
            '{"relevance":4,"groundedness":4,"task_adherence":true,"tool_selection":1}',
            '{"relevance":4,"groundedness":4,"task_adherence":1,"tool_selection":4}',
        ):
            with self.subTest(raw=raw), self.assertRaises(ValueError):
                parse_scores(raw)

    def test_provider_error_preserves_direct_and_nested_safe_fields(self):
        fields = {"code": "unsupported_parameter", "param": "include"}
        for body in (fields, {"error": fields}):
            with self.subTest(body=body):
                error = BadRequestError(
                    "synthetic-private-message",
                    response=httpx.Response(
                        400,
                        request=httpx.Request(
                            "POST", "https://test.openai.azure.com/openai/v1/responses"
                        ),
                    ),
                    body=body,
                )
                self.assertEqual(
                    safe_error(error),
                    {
                        "error_type": "BadRequestError",
                        "error_status": 400,
                        "error_code": "unsupported_parameter",
                        "error_param": "include",
                    },
                )

    def test_provider_error_does_not_retain_unapproved_fields(self):
        error = BadRequestError(
            "synthetic-private-message",
            response=httpx.Response(
                400,
                request=httpx.Request(
                    "POST", "https://test.openai.azure.com/openai/v1/responses"
                ),
            ),
            body={
                "error": {
                    "code": "synthetic-private-code",
                    "param": ["synthetic-private-argument"],
                    "message": "synthetic-private-content",
                    "request_id": "synthetic-private-id",
                }
            },
        )
        result = safe_error(error)
        self.assertEqual(result["error_status"], 400)
        self.assertEqual(result["error_code"], "unclassified")
        self.assertEqual(result["error_param"], "unclassified")
        self.assertNotIn("synthetic-private", json.dumps(result))

    def test_non_http_error_does_not_infer_status_or_permissions(self):
        self.assertEqual(
            safe_error(ValueError("synthetic-private-content")),
            {
                "error_type": "ValueError",
                "error_status": None,
                "error_code": None,
                "error_param": None,
            },
        )


if __name__ == "__main__":
    unittest.main()
