import json
import unittest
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
        self.post.return_value.json.return_value = {"id": "response_fixture", "status": "completed"}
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
        self.assertEqual(request["headers"]["Authorization"], "Bearer delegated-fixture")
        self.assertEqual(
            request["json"],
            {
                "background": False,
                "input": '{"case_id":"other","conversation_id":"conversation_fixture"}',
                "metadata": {"operation": "fresh_start", "operation_id": "case:other:start"},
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
        self.assertEqual(request["headers"]["Authorization"], "Bearer delegated-fixture")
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
