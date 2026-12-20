import unittest

from knowledge_agent.agent import definition


class NativeAgentTests(unittest.TestCase):
    def test_actual_sdk_serializes_only_native_iq_retrieval(self) -> None:
        agent = definition(
            model="synthetic-model",
            search_endpoint="https://synthetic.search.windows.net",
            knowledge_base="synthetic-kb",
            connection_name="synthetic-connection",
        ).as_dict()
        self.assertEqual(agent["kind"], "prompt")
        self.assertNotIn("harness", agent)
        self.assertEqual(len(agent["tools"]), 1)
        tool = agent["tools"][0]
        self.assertEqual(tool["allowed_tools"], ["knowledge_base_retrieve"])
        self.assertNotIn("headers", tool)
        self.assertEqual(tool["project_connection_id"], "synthetic-connection")

    def test_cannot_send_user_context_to_arbitrary_mcp_endpoint(self) -> None:
        for endpoint in (
            "http://synthetic.search.windows.net",
            "https://synthetic.search.windows.net.attacker.invalid",
            "https://synthetic.search.windows.net/path",
        ):
            with self.subTest(endpoint=endpoint), self.assertRaises(ValueError):
                definition(
                    model="synthetic",
                    search_endpoint=endpoint,
                    knowledge_base="synthetic-kb",
                    connection_name="synthetic-connection",
                )
