import unittest
from datetime import datetime, timedelta, timezone
from unittest.mock import AsyncMock, MagicMock, patch
from uuid import uuid4

from agent_framework import (
    BaseChatClient,
    ChatMiddlewareLayer,
    ChatResponse,
    Content,
    FunctionInvocationLayer,
    Message,
)
from mcp import Client
from mcp.types import CallToolResult

from order_resolution_hosted.application import CallerContext
from order_resolution_hosted.tools import HostedToolStage


class HostedToolRecoveryTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.case = str(uuid4())
        self.run_id = str(uuid4())
        now = datetime.now(timezone.utc)
        self.authority = {
            "binding_id": str(uuid4()),
            "run_id": self.run_id,
            "case_id": self.case,
            "tenant_id": "synthetic-tenant",
            "subject_id": "owner",
            "conversation_id": "conversation",
            "channel": "foundry-responses",
            "purpose": "order-tool-read",
            "scopes": ["workflow.read"],
            "roles": ["Workflow.User", "Order.Support"],
            "order_id": "synthetic-order",
            "issued_at": (now - timedelta(minutes=3)).isoformat(),
            "expires_at": (now - timedelta(seconds=1)).isoformat(),
        }
        self.receipt = {
            "execution_id": str(uuid4()),
            "run_id": self.run_id,
            "tool_name": "get_order_summary",
            "payload": {
                "order_id": "synthetic-order",
                "status": "open",
                "customer_name": "Synthetic",
            },
        }
        self.calls = []
        self.caller = CallerContext("platform-workload", "session", "original-call")
        outer = self

        class Store:
            def tool_authorization_header(self):
                return "Bearer synthetic-workload"

            def tool_mcp_endpoint(self):
                return "http://127.0.0.1:8000/api/order-tools/"

            def tool_request(self, case, caller, conversation, operation, **values):
                outer.calls.append((case, caller, conversation, operation, values))
                if operation == "authority":
                    return outer.authority
                if operation == "receipt":
                    return {"receipt": outer.receipt}
                if operation == "observations":
                    return {"observation_id": values["observation_id"]}
                raise AssertionError("Unexpected callback.")

        self.stage = HostedToolStage(Store(), self.caller, "conversation")

    async def fresh_run(self, receipt):
        class ScriptedClient(FunctionInvocationLayer, ChatMiddlewareLayer, BaseChatClient):
            def __init__(self):
                super().__init__()
                self.responses = 0

            async def _inner_get_response(self, *, messages, stream, options, **kwargs):
                self.responses += 1
                contents = (
                    [Content.from_function_call("model-call", "get_order_summary", arguments={})]
                    if self.responses == 1
                    else ["done"]
                )
                return ChatResponse(messages=[Message(role="assistant", contents=contents)])

        model = ScriptedClient()
        client = MagicMock(spec=Client)
        client.__aenter__.return_value = client
        client.session.call_tool = AsyncMock(
            return_value=CallToolResult(
                content=[],
                structuredContent=receipt,
            )
        )
        self.receipt = None
        self.authority["expires_at"] = (
            datetime.now(timezone.utc) + timedelta(minutes=1)
        ).isoformat()
        with (
            patch("order_resolution_hosted.tools.create_chat_client", return_value=model),
            patch("order_resolution_hosted.tools.Client", return_value=client),
            patch("order_resolution_hosted.tools.streamable_http_client"),
        ):
            outcome = await self.stage.run(
                self.case, "conversation", summary_intent="order_summary"
            )
        return outcome, model, client

    async def test_fresh_stage_uses_real_native_model_and_server_execution_receipt(self):
        outcome, model, client = await self.fresh_run(self.receipt)
        self.assertEqual(outcome.status, "success")
        self.assertEqual(model.responses, 2)
        client.session.call_tool.assert_awaited_once_with(
            "get_order_summary",
            arguments={
                "request": {
                    "case_id": self.case,
                    "order_id": "synthetic-order",
                    "run_id": self.run_id,
                }
            },
        )
        states = [
            call[4]["observation"]["state"] for call in self.calls if call[3] == "observations"
        ]
        self.assertEqual(states, ["requested", "allowed", "started", "succeeded"])

    async def test_crossed_mcp_receipt_is_not_replaced_with_synthetic_success(self):
        receipt = {**self.receipt, "run_id": str(uuid4())}
        outcome, _, _ = await self.fresh_run(receipt)
        self.assertEqual(outcome.status, "failed")

    async def test_expired_recovered_receipt_never_reenters_model_or_mcp(self):
        with patch("order_resolution_hosted.tools.create_chat_client") as model:
            outcome = await self.stage.run(
                self.case, "conversation", summary_intent="order_summary"
            )
        self.assertEqual(outcome.status, "success")
        model.assert_not_called()
        self.assertEqual([call[3] for call in self.calls], ["authority", "receipt"])
        self.assertTrue(all(call[1] == self.caller for call in self.calls))

    async def test_expired_grant_without_receipt_never_calls_model(self):
        self.receipt = None
        with patch("order_resolution_hosted.tools.create_chat_client") as model:
            outcome = await self.stage.run(
                self.case, "conversation", summary_intent="order_summary"
            )
        self.assertEqual(outcome.status, "denied")
        model.assert_not_called()

    async def test_crossed_receipt_or_authority_fails_closed(self):
        self.receipt["run_id"] = str(uuid4())
        with self.assertRaises(RuntimeError):
            await self.stage.run(self.case, "conversation", summary_intent="order_summary")
        self.authority["case_id"] = str(uuid4())
        outcome = await self.stage.run(self.case, "conversation", summary_intent="order_summary")
        self.assertEqual(outcome.status, "denied")
