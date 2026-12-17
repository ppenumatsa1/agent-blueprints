"""Synthetic API-to-Responses boundary; no live Foundry, OBO or database calls."""

import json
import os
import unittest
from dataclasses import replace
from unittest.mock import Mock, patch
from uuid import uuid4

from app.domain.errors import AccessDenied, HostedOutcomeUnknown, ToolReadUnavailable
from app.domain.models import Case, Principal
from app.infrastructure.identity import AuthenticatedRequest
from app.order_resolution.approval_policy import OrderResolutionAccessPolicy
from app.order_resolution.responses.bridge import ResponsesWorkflowHost
from app.order_resolution.responses.client import (
    MemoryOperationJournal,
    ResponsesClient,
)
from app.order_resolution.rules import OrderResolutionRules
from app.order_resolution.service import OrderResolutionService


class SummarySubmissionTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        environment = patch.dict(
            os.environ,
            {
                "ORDER_RESOLUTION_TOOL_MCP_ENABLED": "true",
                "ORDER_RESOLUTION_HOSTED_TOOLS_ENABLED": "true",
            },
        )
        environment.start()
        self.addCleanup(environment.stop)

    def fixture(self, *, role="Order.Support", intent="order_summary", amount="100.00"):
        actor = Principal(
            "synthetic-tenant",
            "alice" if role == "Order.Support" else "bob",
            frozenset({"workflow.read", "workflow.write", "workflow.approve"}),
            frozenset({"Workflow.User", role}),
        )
        identity = AuthenticatedRequest(actor, "synthetic-api-token")
        payload = {
            "order": {
                "id": "synthetic-order",
                "amount": amount,
                "currency": "USD",
                "issue": "late_delivery",
                "delay_days": 4,
            },
            "policy_evidence": [
                {
                    "policy": "POLICY-LATE@1",
                    "current": True,
                    "applicable": True,
                    "digest_valid": True,
                }
            ],
        }
        if intent is not None:
            payload["summary_intent"] = intent
        case = Case(
            id=uuid4(),
            tenant_id=actor.tenant_id,
            owner_id=actor.subject,
            reviewer_id=None,
            payload=payload,
            status="created",
            decision=None,
            request_id=None,
            checkpoint_id=None,
            terminal_checkpoint_id=None,
            execution_complete=False,
            failure_code=None,
            approval_mode="app_users",
        )
        store = Mock(approval_mode="app_users")
        store.create.return_value = case
        store.get.return_value = case
        post = Mock()
        post.return_value.status_code = 200
        post.return_value.json.return_value = {
            "id": "synthetic-response",
            "status": "completed",
        }
        workload = Mock(authorization_header=lambda: "Bearer synthetic-workload")
        responses = ResponsesClient(
            "https://synthetic.example/responses?api-version=fixture",
            MemoryOperationJournal(),
            conversation_endpoint="https://synthetic.example/conversations?api-version=fixture",
            token_provider=workload,
            post=post,
        )
        bindings = Mock()
        delegate = Mock(return_value="synthetic-blueprint-token")
        host = ResponsesWorkflowHost(responses, bindings, delegate_review=delegate)
        service = OrderResolutionService(
            store,
            host,
            OrderResolutionRules(),
            OrderResolutionAccessPolicy("app_users"),
            hosted_mode=True,
        )
        return actor, identity, payload, case, store, post, bindings, delegate, service

    async def test_both_personas_start_each_summary_with_fresh_delegation(self):
        for role in ("Order.Support", "Order.Supervisor"):
            for intent in ("order_summary", "payment_summary"):
                with self.subTest(role=role, intent=intent):
                    (
                        actor,
                        identity,
                        payload,
                        case,
                        store,
                        post,
                        bindings,
                        delegate,
                        service,
                    ) = self.fixture(role=role, intent=intent)
                    result = await service.submit(
                        actor,
                        None,
                        payload,
                        "synthetic-key",
                        authenticated_request=identity,
                    )
                    self.assertEqual(result, case)
                    self.assertEqual(post.call_count, 2)
                    conversation, start = [call.kwargs for call in post.call_args_list]
                    self.assertEqual(
                        conversation["headers"]["Authorization"],
                        "Bearer synthetic-workload",
                    )
                    self.assertEqual(
                        start["headers"]["Authorization"],
                        "Bearer synthetic-blueprint-token",
                    )
                    self.assertIs(start["json"]["background"], False)
                    self.assertNotIn("conversation", start["json"])
                    self.assertEqual(
                        start["json"]["metadata"],
                        {
                            "operation": "fresh_start",
                            "operation_id": f"case:{case.id}:start",
                        },
                    )
                    self.assertEqual(
                        json.loads(start["json"]["input"]),
                        {
                            "case_id": str(case.id),
                            "conversation_id": "synthetic-response",
                        },
                    )
                    self.assertNotIn(identity.access_token, repr(post.call_args_list))
                    bindings.bind_start.assert_called_once_with(
                        case.id,
                        actor,
                        conversation_id="synthetic-response",
                        channel="foundry-responses",
                    )
                    delegate.assert_called_once_with(identity)
                    self.assertEqual(
                        store.create.call_args.kwargs,
                        {
                            "demo_order_id": "synthetic-order",
                            "require_demo_order": True,
                        },
                    )

    async def test_each_summary_requires_matching_authenticated_actor_before_create(
        self,
    ):
        for intent in ("order_summary", "payment_summary"):
            actor, identity, payload, _, store, post, _, delegate, service = (
                self.fixture(intent=intent)
            )
            for request in (
                None,
                AuthenticatedRequest(actor, ""),
                replace(identity, principal=replace(actor, subject="other")),
                replace(identity, principal=replace(actor, tenant_id="other")),
                replace(identity, principal=replace(actor, roles=frozenset())),
            ):
                with self.subTest(intent=intent, request=request):
                    with self.assertRaises(AccessDenied):
                        await service.submit(
                            actor,
                            None,
                            payload,
                            "synthetic-key",
                            authenticated_request=request,
                        )
                    store.create.assert_not_called()
                    post.assert_not_called()
                    delegate.assert_not_called()

    async def test_partial_or_disabled_opt_in_has_no_case_or_remote_write(self):
        for mcp, hosted in (("false", "true"), ("true", "false"), ("false", "false")):
            for intent in ("order_summary", "payment_summary"):
                with (
                    self.subTest(mcp=mcp, hosted=hosted, intent=intent),
                    patch.dict(
                        os.environ,
                        {
                            "ORDER_RESOLUTION_TOOL_MCP_ENABLED": mcp,
                            "ORDER_RESOLUTION_HOSTED_TOOLS_ENABLED": hosted,
                        },
                    ),
                ):
                    actor, identity, payload, _, store, post, _, delegate, service = (
                        self.fixture(intent=intent)
                    )
                    with self.assertRaises(ToolReadUnavailable):
                        await service.submit(
                            actor,
                            None,
                            payload,
                            "synthetic-key",
                            authenticated_request=identity,
                        )
                    store.create.assert_not_called()
                    post.assert_not_called()
                    delegate.assert_not_called()

    async def test_obo_failure_never_falls_back_to_workload_start(self):
        actor, identity, payload, _, _, post, _, delegate, service = self.fixture()
        delegate.side_effect = PermissionError("Synthetic OBO denial")
        with self.assertRaises(PermissionError):
            await service.submit(
                actor, None, payload, "synthetic-key", authenticated_request=identity
            )
        self.assertEqual(post.call_count, 1)
        self.assertIn("/conversations?", post.call_args.args[0])

    async def test_summary_replay_never_reissues_acknowledged_or_unknown_start(self):
        for unknown in (False, True):
            with self.subTest(unknown=unknown):
                actor, identity, payload, _, _, post, _, delegate, service = (
                    self.fixture()
                )
                if unknown:
                    post.side_effect = [post.return_value, TimeoutError()]
                for _ in range(2):
                    if unknown:
                        with self.assertRaises(HostedOutcomeUnknown):
                            await service.submit(
                                actor,
                                None,
                                payload,
                                "synthetic-key",
                                authenticated_request=identity,
                            )
                    else:
                        await service.submit(
                            actor,
                            None,
                            payload,
                            "synthetic-key",
                            authenticated_request=identity,
                        )
                self.assertEqual(post.call_count, 2)
                delegate.assert_called_once_with(identity)

    async def test_no_summary_preserves_background_workload_start(self):
        actor, _, payload, _, store, post, _, delegate, service = self.fixture(
            intent=None, amount="5.00"
        )
        await service.submit(actor, None, payload, "synthetic-key")
        start = post.call_args.kwargs
        self.assertEqual(start["headers"]["Authorization"], "Bearer synthetic-workload")
        self.assertIs(start["json"]["background"], True)
        self.assertEqual(start["json"]["conversation"], {"id": "synthetic-response"})
        delegate.assert_not_called()
        self.assertIs(store.create.call_args.kwargs["require_demo_order"], False)
