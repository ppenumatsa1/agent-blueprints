import json
import unittest
from copy import deepcopy
from unittest.mock import Mock

from app.order_resolution.responses.client import (
    AmbiguousCreate,
    ConversationBinding,
    MemoryOperationJournal,
    ResponsesClient,
)


class ResponsesTransportTests(unittest.TestCase):
    def setUp(self):
        self.post = Mock()
        self.post.return_value.status_code = 200
        self.post.return_value.json.return_value = {
            "id": "response_fixture",
            "status": "completed",
        }
        self.client = ResponsesClient(
            "https://synthetic.example/responses?api-version=fixture",
            MemoryOperationJournal(),
            post=self.post,
            token_provider=Mock(authorization_header=lambda: "Bearer workload-fixture"),
        )
        self.binding = ConversationBinding("conversation_fixture")
        self.delegation = Mock(return_value="Bearer delegated-fixture")

    def test_native_responses_dispatch_contracts(self):
        self.client.start(
            operation_id="case:fixture:start", binding=self.binding, case_id="fixture"
        )
        request = self.post.call_args.kwargs
        self.assertEqual(request["headers"]["Authorization"], "Bearer workload-fixture")
        self.assertEqual(
            request["json"],
            {
                "background": True,
                "conversation": {"id": self.binding.conversation_id},
                "input": '{"case_id":"fixture"}',
                "metadata": {"operation_id": "case:fixture:start"},
                "store": True,
            },
        )
        self.client.start_delegated(
            operation_id="case:other:start",
            binding=self.binding,
            case_id="other",
            authorization_header=self.delegation,
        )
        request = self.post.call_args.kwargs
        self.assertEqual(
            request["headers"]["Authorization"], "Bearer delegated-fixture"
        )
        self.assertEqual(
            request["json"],
            {
                "background": False,
                "input": '{"case_id":"other","conversation_id":"conversation_fixture"}',
                "metadata": {
                    "operation": "fresh_start",
                    "operation_id": "case:other:start",
                },
                "store": True,
            },
        )

        decision = {
            "case_id": "fixture",
            "proposal_version": 1,
            "action": "adjust",
            "destination_id": "synthetic",
            "handle": "ordr-delegated-fixture",
            "decision": "approved",
            "conversation_id": self.binding.conversation_id,
            "channel": "foundry-responses",
        }
        for _ in range(2):
            self.client.review(
                operation_id="case:fixture:decision:1",
                decision=decision,
                authorization_header=self.delegation,
            )
        request = self.post.call_args.kwargs
        self.assertEqual(
            request["headers"]["Authorization"], "Bearer delegated-fixture"
        )
        self.assertEqual(
            request["json"],
            {
                "background": False,
                "input": json.dumps(decision, separators=(",", ":")),
                "metadata": {
                    "operation": "fresh_review",
                    "operation_id": "case:fixture:decision:1",
                },
                "store": False,
            },
        )
        self.assertEqual(self.post.call_count, 3)
        self.assertEqual(self.delegation.call_count, 2)

    def test_unknown_review_response_is_not_replayed(self):
        self.post.side_effect = TimeoutError
        for _ in range(2):
            with self.assertRaises(AmbiguousCreate):
                self.client.review(
                    operation_id="case:fixture:decision:1",
                    decision={"case_id": "fixture", "decision": "rejected"},
                    authorization_header=self.delegation,
                )
        self.post.assert_called_once()
        self.delegation.assert_called_once()

    def test_native_policy_failure_reconciliation_requires_all_bindings(self):
        self._verify_policy_failure_reconciliation(delegated=False)

    def test_delegated_policy_failure_reconciliation_requires_all_bindings(self):
        self._verify_policy_failure_reconciliation(delegated=True)

    def _verify_policy_failure_reconciliation(self, *, delegated):
        case_id = "00000000-0000-0000-0000-000000000001"
        operation_id = f"case:{case_id}:start"
        failure = "policy_evidence_invalid"
        if delegated:
            self.client.start_delegated(
                operation_id=operation_id,
                binding=self.binding,
                case_id=case_id,
                authorization_header=self.delegation,
            )
        else:
            self.client.start(
                operation_id=operation_id, binding=self.binding, case_id=case_id
            )
        get = Mock()
        self.client._get = get
        get.return_value.status_code = 200
        content = {
            "type": "output_text",
            "text": json.dumps(
                {"case_id": case_id, "decision": "failed", "failure_code": failure}
            ),
            "annotations": [],
            "logprobs": [],
        }
        response = {
            "id": "response_fixture",
            "object": "response",
            "status": "completed",
            "conversation": {"id": self.binding.conversation_id},
            "metadata": {"operation_id": operation_id},
            "output": [
                {
                    "type": "message",
                    "id": "msg_fixture",
                    "role": "assistant",
                    "status": "completed",
                    "response_id": "response_fixture",
                    "content": [content],
                }
            ],
        }
        if delegated:
            response["conversation"] = None
            response["metadata"]["operation"] = "fresh_start"

        def verify(body):
            get.return_value.json.return_value = body
            return self.client.completed_policy_failure(
                operation_id=operation_id,
                binding=self.binding,
                case_id=case_id,
                failure_code=failure,
            )

        self.assertEqual(verify(response), "response_fixture")
        for binding, case in (
            (ConversationBinding("other"), case_id),
            (self.binding, "other"),
        ):
            get.reset_mock()
            self.assertIsNone(
                self.client.completed_policy_failure(
                    operation_id=operation_id,
                    binding=binding,
                    case_id=case,
                    failure_code=failure,
                )
            )
            get.assert_not_called()
        variants = []
        for field, value in (
            ("id", "other"),
            ("status", "in_progress"),
            ("error", {"message": "failure"}),
            ("conversation", {"id": "other"}),
            ("metadata", {"operation_id": "other"}),
        ):
            variant = deepcopy(response)
            variant[field] = value
            variants.append(variant)
        local_adapter = deepcopy(response)
        del local_adapter["conversation"]
        del local_adapter["metadata"]
        variants.append(local_adapter)
        if delegated:
            for operation in (None, "fresh_review"):
                variant = deepcopy(response)
                variant["metadata"]["operation"] = operation
                variants.append(variant)
        for field, value in (
            ("type", "structured_outputs"),
            ("role", "user"),
            ("status", "in_progress"),
            ("response_id", "other"),
            ("content", [content, content]),
        ):
            variant = deepcopy(response)
            variant["output"][0][field] = value
            variants.append(variant)
        for text in (
            '{"case_id":"other","decision":"failed","failure_code":"policy_evidence_invalid"}',
            '{"case_id":"%s","decision":"approved","failure_code":"%s"}'
            % (case_id, failure),
            '{"case_id":"%s","decision":"failed","failure_code":"%s","extra":1}'
            % (case_id, failure),
            '{"case_id":"%s","decision":"failed","failure_code":"%s","decision":"failed"}'
            % (case_id, failure),
            "{",
            " " * 4097,
            "[" * 1000 + "]" * 1000,
        ):
            variant = deepcopy(response)
            variant["output"][0]["content"][0]["text"] = text
            variants.append(variant)
        variant = deepcopy(response)
        variant["output"].append(deepcopy(variant["output"][0]))
        variants.append(variant)
        for variant in variants:
            with self.subTest(variant=variant):
                self.assertIsNone(verify(variant))
