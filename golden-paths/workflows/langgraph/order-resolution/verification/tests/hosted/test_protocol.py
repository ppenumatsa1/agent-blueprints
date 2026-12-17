import json
import unittest
from uuid import uuid4

from order_resolution_langgraph.protocol import parse_turn


class ProtocolTest(unittest.TestCase):
    def test_workload_and_fresh_delegated_start(self):
        case_id = str(uuid4())
        normal = {
            "background": True, "store": True, "metadata": {"operation_id": "id"},
            "conversation": {"id": "conversation"}, "input": json.dumps({"case_id": case_id}),
        }
        self.assertEqual(parse_turn(normal, "conversation"), ("start", {
            "case_id": case_id, "conversation_id": "conversation"
        }))
        delegated = {
            "background": False, "store": True, "metadata": {"operation": "fresh_start"},
            "input": json.dumps({"case_id": case_id, "conversation_id": "conversation"}),
        }
        self.assertEqual(parse_turn(delegated, None), ("start", {
            "case_id": case_id, "conversation_id": "conversation"
        }))
        with self.assertRaises(PermissionError):
            parse_turn(normal, "other")
        with self.assertRaises(PermissionError):
            parse_turn(delegated, "conversation")

    def test_fresh_review_requires_exact_typed_command(self):
        command = {
            "case_id": str(uuid4()), "proposal_version": 1, "action": "partial_refund_10",
            "destination_id": "synthetic-refund", "handle": "ordr-delegated-1",
            "channel": "foundry-responses", "decision": "approved",
            "conversation_id": "conversation",
        }
        request = {
            "background": False, "store": False, "metadata": {"operation": "fresh_review"},
            "input": json.dumps(command),
        }
        kind, decision = parse_turn(request, None)
        self.assertEqual((kind, decision.decision), ("review", "approved"))
        with self.assertRaises(PermissionError):
            parse_turn(request | {"store": True}, None)
        with self.assertRaises(ValueError):
            parse_turn(request | {"input": json.dumps(command | {"thread_id": "raw"})}, None)
        with self.assertRaises(ValueError):
            parse_turn(request | {"input": json.dumps(command | {"proposal_version": True})}, None)
        with self.assertRaises(ValueError):
            parse_turn(request | {"input": '{"case_id":"a","case_id":"b"}'}, None)


if __name__ == "__main__":
    unittest.main()
