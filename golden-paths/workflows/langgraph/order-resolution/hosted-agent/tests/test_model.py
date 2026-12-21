import asyncio
import os
import sys
import types
import unittest
from unittest.mock import patch

from order_resolution_langgraph import model


class ModelTests(unittest.TestCase):
    def test_create_uses_refreshable_provider_and_responses(self):
        calls = {}
        credential = object()
        provider = lambda: "fresh-token"  # noqa: E731

        class Client:
            base_url = "https://example.test/openai/v1/"

            def __enter__(self):
                return self

            def __exit__(self, *args):
                pass

            def get_openai_client(self):
                return self

        def project(**kwargs):
            calls["project"] = kwargs
            return Client()

        def token_provider(actual_credential, scope):
            self.assertIs(actual_credential, credential)
            self.assertEqual(scope, "https://ai.azure.com/.default")
            return provider

        def chat(**kwargs):
            calls["chat"] = kwargs
            return object()

        modules = {
            "azure.ai.projects": types.SimpleNamespace(AIProjectClient=project),
            "azure.identity": types.SimpleNamespace(
                ManagedIdentityCredential=lambda **kwargs: credential,
                get_bearer_token_provider=token_provider,
            ),
            "langchain_openai": types.SimpleNamespace(ChatOpenAI=chat),
        }
        with (
            patch.dict(sys.modules, modules),
            patch.dict(
                os.environ,
                {
                    "FOUNDRY_PROJECT_ENDPOINT": "https://example.test/api/projects/p",
                    "AZURE_AI_MODEL_DEPLOYMENT_NAME": "model",
                },
            ),
        ):
            model.create_chat_model()
        self.assertIs(calls["chat"]["api_key"], provider)
        self.assertTrue(calls["chat"]["use_responses_api"])
        self.assertFalse(calls["chat"]["store"])

    def test_explanation_is_bounded_and_only_text(self):
        class Message:
            def __init__(self, content):
                self.content = content

        class Chat:
            async def ainvoke(self, messages):
                self.messages = messages
                return types.SimpleNamespace(text="Explanation")

        chat = Chat()
        with patch.dict(
            sys.modules,
            {
                "langchain_core.messages": types.SimpleNamespace(
                    HumanMessage=Message, SystemMessage=Message
                )
            },
        ):
            self.assertEqual(asyncio.run(model.explain(chat, "Facts")), "Explanation")
            self.assertEqual(chat.messages[1].content, "Facts")
            with self.assertRaises(ValueError):
                asyncio.run(model.explain(chat, "x" * 8193))


if __name__ == "__main__":
    unittest.main()
