import asyncio
import hashlib
import json
import os
import threading
import unittest
from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace
from datetime import datetime, timedelta, timezone
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock, Mock, patch
from uuid import UUID, uuid4

import psycopg

from app.domain.errors import AccessDenied, Conflict, ToolReadUnavailable
from app.domain.models import Principal
from app.domain.policy import CaseAccessPolicy
from app.infrastructure.identity import AuthenticatedRequest
from app.order_resolution import migrations, seed_demo_data
from app.order_resolution.persistence import OrderResolutionStore
from app.order_resolution.rules import OrderResolutionRules
from app.order_resolution.service import OrderResolutionService
from tests.backend.test_order_resolution import payload
from tests.backend.test_security import scoped_url


class DelegatedPaymentSubmissionTests(unittest.IsolatedAsyncioTestCase):
    async def test_hosted_payment_requires_matching_request_and_never_uses_workload_start(self):
        actor = Principal(
            "tenant",
            "owner",
            frozenset({"workflow.read", "workflow.write"}),
            frozenset({"Workflow.User"}),
        )
        body = {**payload(), "summary_intent": "payment_summary"}
        case = SimpleNamespace(
            id=uuid4(), tenant_id="tenant", owner_id="owner", payload=body, status="created"
        )
        store = Mock(approval_mode="assigned_reviewer")
        store.create.return_value = case
        store.get.return_value = case
        host = Mock(supports_summary_intent=True)
        host.start = AsyncMock()
        host.start_delegated = AsyncMock()
        with patch.dict(os.environ, {"ORDER_RESOLUTION_TOOL_MCP_ENABLED": "true"}):
            service = OrderResolutionService(
                store, host, OrderResolutionRules(), CaseAccessPolicy(), hosted_mode=True
            )
        for identity in (
            None,
            AuthenticatedRequest(actor, ""),
            AuthenticatedRequest(replace(actor, subject="other"), "synthetic-other-token"),
        ):
            with self.subTest(identity=identity is None):
                with self.assertRaises(AccessDenied):
                    await service.submit(
                        actor, "reviewer", body, "payment-start", authenticated_request=identity
                    )
        store.create.assert_not_called()
        identity = AuthenticatedRequest(actor, "synthetic-user-token")
        result = await service.submit(
            actor, "reviewer", body, "payment-start", authenticated_request=identity
        )
        self.assertIs(result, case)
        host.start_delegated.assert_awaited_once_with(case.id, identity)
        host.start.assert_not_awaited()


class FixtureRunBindingTests(unittest.IsolatedAsyncioTestCase):
    """Local transport checks; fixtures do not establish hosted run authority."""

    def setUp(self):
        from app.order_resolution.order_mcp import VerifiedReadBinding
        from app.order_resolution.tool_middleware import TrustedPrincipal
        from app.order_resolution.tool_policy import load_policy_path
        from app.order_resolution.tool_stage import TrustedRunContext

        now = datetime.now(timezone.utc)
        self.policy = load_policy_path(
            Path(__file__).resolve().parents[3]
            / "backend"
            / "app/order_resolution/assets/order-tools.yaml"
        )
        self.actors = {}
        self.contexts = {}
        self.bindings = {}
        for subject in ("alice", "bob"):
            case_id = uuid4()
            actor = TrustedPrincipal(
                "tenant",
                subject,
                str(case_id),
                "shared-conversation",
                ("Workflow.User", "Order.Support"),
                now + timedelta(minutes=2),
            )
            context = TrustedRunContext(
                "tenant",
                subject,
                str(case_id),
                "shared-conversation",
                "foundry-responses",
                f"{subject}-run",
                now - timedelta(seconds=1),
                now + timedelta(minutes=1),
            )
            bound = VerifiedReadBinding(
                "tenant",
                subject,
                case_id,
                f"{subject}-order",
                context.conversation_id,
                context.channel,
                context.run_id,
                "order-tool-read",
                context.issued_at,
                context.expires_at,
            )
            self.actors[subject] = actor
            self.contexts[subject] = context
            self.bindings[context.run_id] = bound
        alice_retry = replace(self.contexts["alice"], run_id="alice-second-run")
        self.contexts["alice-second"] = alice_retry
        self.bindings[alice_retry.run_id] = replace(
            self.bindings["alice-run"], run_id=alice_retry.run_id
        )
        self.clients = []

    def stage(self, actor, *, bindings=None, rendezvous=None, context_resolver=None):
        from mcp import Client
        from mcp.types import CallToolResult

        from app.order_resolution.tool_stage import BoundMCPTransport, ToolStage
        from tests.backend.test_tool_stage import ScriptedClient

        fixture_bindings = self.bindings if bindings is None else bindings

        async def fixture_lookup(_actor, context):
            if rendezvous is not None:
                await rendezvous()
            return fixture_bindings.get(context.run_id)

        resolver = AsyncMock(side_effect=fixture_lookup)
        principal_resolver = AsyncMock(return_value=actor)

        def client_factory(_actor, binding, _policy):
            client = MagicMock(spec=Client)
            client.__aenter__.return_value = client
            client.session.call_tool = AsyncMock(
                return_value=CallToolResult(
                    content=[],
                    structuredContent={
                        "order_id": binding.order_id,
                        "status": "open",
                        "customer_name": "synthetic",
                    },
                )
            )
            self.clients.append(client)
            return client

        factory = Mock(side_effect=client_factory)
        model = ScriptedClient([[("call", "get_order_summary", {})], []])
        options = {} if context_resolver is None else {"run_context_resolver": context_resolver}
        stage = ToolStage(
            policy=self.policy,
            principal_resolver=principal_resolver,
            transport=BoundMCPTransport(binding_resolver=resolver, client_factory=factory),
            model_factory=lambda: model,
            event_sink_factory=lambda _case: AsyncMock(),
            **options,
        )
        return stage, model, resolver, factory

    async def invoke(self, actor, context, *, bindings=None, rendezvous=None):
        stage, model, resolver, factory = self.stage(
            actor, bindings=bindings, rendezvous=rendezvous
        )
        outcome = await stage.run(
            actor.case_id,
            actor.conversation_id,
            summary_intent="order_summary",
            run_context=context,
        )
        return outcome, model, resolver, factory

    def dispatch_count(self):
        return sum(client.session.call_tool.await_count for client in self.clients)

    @staticmethod
    def rendezvous(participants):
        entered = 0
        ready = asyncio.Event()

        async def wait():
            nonlocal entered
            entered += 1
            if entered == participants:
                ready.set()
            await asyncio.wait_for(ready.wait(), timeout=2)

        return wait

    async def test_graph_uses_verified_per_run_context_and_rejects_crossed_context(
        self,
    ):
        from app.order_resolution.workflow import build_order_resolution_workflow
        from tests.backend.test_order_resolution_graph import GraphStore, collect, source

        actor = self.actors["alice"]
        for context, allowed in (
            (self.contexts["alice"], True),
            (self.contexts["bob"], False),
        ):
            with self.subTest(allowed=allowed):
                request = {**source(amount="79.00"), "summary_intent": "order_summary"}
                store = GraphStore(OrderResolutionRules().normalize_input(request))
                store.case = replace(store.case, id=UUID(actor.case_id))
                context_resolver = AsyncMock(return_value=context)
                stage, model, binding_resolver, factory = self.stage(
                    actor, context_resolver=context_resolver
                )
                workflow = build_order_resolution_workflow(store, object(), tool_stage=stage)
                stream = workflow.run(
                    {
                        "case_id": actor.case_id,
                        "conversation_id": actor.conversation_id,
                    },
                    stream=True,
                )
                if allowed:
                    await collect(stream)
                    self.assertEqual(store.effects, ["automatic"])
                    binding_resolver.assert_awaited_once_with(actor, context)
                    factory.assert_called_once()
                else:
                    with self.assertRaises(ToolReadUnavailable):
                        await collect(stream)
                    self.assertEqual(store.commits, [])
                    self.assertEqual(store.effects, [])
                    self.assertEqual(model.responses, 0)
                    binding_resolver.assert_not_awaited()
                    factory.assert_not_called()
                context_resolver.assert_awaited_once_with(actor.case_id, actor.conversation_id)

    async def test_no_intent_does_not_resolve_run_context(self):
        actor = self.actors["alice"]
        context_resolver = AsyncMock(return_value=self.contexts["alice"])
        stage, model, binding_resolver, factory = self.stage(
            actor, context_resolver=context_resolver
        )
        outcome = await stage.run(actor.case_id, actor.conversation_id)
        self.assertEqual(outcome.status, "no_call")
        self.assertEqual(model.responses, 0)
        context_resolver.assert_not_awaited()
        binding_resolver.assert_not_awaited()
        factory.assert_not_called()

    async def test_same_conversation_distinct_cases_and_runs_do_not_cross(self):
        requests = (
            (self.actors["alice"], self.contexts["alice"]),
            (self.actors["bob"], self.contexts["bob"]),
            (self.actors["alice"], self.contexts["alice-second"]),
        )
        together = self.rendezvous(len(requests))
        results = await asyncio.gather(
            *(self.invoke(*request, rendezvous=together) for request in requests)
        )
        self.assertEqual([result[0].status for result in results], ["success"] * 3)
        self.assertEqual(self.dispatch_count(), 3)
        for (actor, context), (_, _model, resolver, _factory) in zip(requests, results):
            resolver.assert_awaited_once_with(actor, context)
        self.assertEqual(
            {
                (
                    client.session.call_tool.await_args.kwargs["arguments"]["request"]["case_id"],
                    client.session.call_tool.await_args.kwargs["arguments"]["request"]["order_id"],
                )
                for client in self.clients
            },
            {
                (self.actors["alice"].case_id, "alice-order"),
                (self.actors["bob"].case_id, "bob-order"),
            },
        )

        crossed_contexts = await asyncio.gather(
            self.invoke(self.actors["alice"], self.contexts["bob"]),
            self.invoke(self.actors["bob"], self.contexts["alice"]),
            self.invoke(
                self.actors["alice"],
                replace(self.contexts["alice"], case_id=self.actors["bob"].case_id),
            ),
        )
        together = self.rendezvous(2)
        crossed_bindings = await asyncio.gather(
            self.invoke(
                self.actors["alice"],
                self.contexts["alice-second"],
                bindings={"alice-second-run": self.bindings["alice-run"]},
                rendezvous=together,
            ),
            self.invoke(
                self.actors["bob"],
                self.contexts["bob"],
                bindings={"bob-run": self.bindings["alice-run"]},
                rendezvous=together,
            ),
        )
        self.assertEqual(self.dispatch_count(), 3)
        for outcome, _model, _resolver, factory in crossed_contexts + crossed_bindings:
            self.assertIn(outcome.status, ("denied", "failed"))
            factory.assert_not_called()
        for _outcome, model, resolver, _factory in crossed_contexts:
            self.assertEqual(model.responses, 0)
            resolver.assert_not_awaited()
        for _outcome, model, resolver, _factory in crossed_bindings:
            self.assertGreater(model.responses, 0)
            resolver.assert_awaited_once()

    async def test_missing_expired_or_stale_recovery_authority_never_dispatches(self):
        actor = self.actors["alice"]
        context = self.contexts["alice"]
        now = datetime.now(timezone.utc)
        attempts = (
            (actor, None, None),
            (actor, replace(context, expires_at=now - timedelta(seconds=1)), None),
            (replace(actor, expires_at=now - timedelta(seconds=1)), context, None),
            (
                actor,
                context,
                {
                    context.run_id: replace(
                        self.bindings[context.run_id],
                        expires_at=now - timedelta(seconds=1),
                    )
                },
            ),
            (
                actor,
                context,
                {
                    context.run_id: replace(
                        self.bindings[context.run_id],
                        issued_at=now - timedelta(minutes=10),
                    )
                },
            ),
            (
                actor,
                context,
                {context.run_id: replace(self.bindings[context.run_id], purpose="resume")},
            ),
            (
                actor,
                context,
                {context.run_id: replace(self.bindings[context.run_id], channel="other")},
            ),
        )
        results = await asyncio.gather(
            *(
                self.invoke(attempt_actor, attempt_context, bindings=bindings)
                for attempt_actor, attempt_context, bindings in attempts
            )
        )
        for outcome, _model, _resolver, factory in results:
            self.assertIn(outcome.status, ("denied", "failed"))
            factory.assert_not_called()
        for _outcome, model, resolver, _factory in results[:3]:
            self.assertEqual(model.responses, 0)
            resolver.assert_not_awaited()
        for _outcome, model, resolver, _factory in results[3:]:
            self.assertGreater(model.responses, 0)
            resolver.assert_awaited_once()
        self.assertEqual(self.dispatch_count(), 0)


@unittest.skipUnless(os.environ.get("MAF_TEST_DATABASE_URL"), "isolated PostgreSQL required")
class SubmissionBindingTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        base_dsn = os.environ["MAF_TEST_DATABASE_URL"]
        schema = "binding_test_" + uuid4().hex
        with psycopg.connect(base_dsn, autocommit=True) as connection:
            connection.execute(
                psycopg.sql.SQL("CREATE SCHEMA {}").format(psycopg.sql.Identifier(schema))
            )
        self.dsn = scoped_url(base_dsn, schema)
        migrations.upgrade(self.dsn)
        self.tenant = f"synthetic-tenant-{uuid4()}"
        self.actor = Principal(self.tenant, "owner", frozenset({"workflow.write"}), frozenset())
        self.store = OrderResolutionStore(self.dsn)
        self.addCleanup(self.store.close)
        self.host = unittest.mock.Mock()
        self.host.start = AsyncMock()
        self.host.supports_summary_intent = True
        with psycopg.connect(self.dsn) as connection:
            seed_demo_data.seed(connection, tenant_id=self.tenant)

    def service(self, enabled):
        with patch.dict(
            os.environ,
            {"ORDER_RESOLUTION_TOOL_MCP_ENABLED": "true" if enabled else "false"},
        ):
            return OrderResolutionService(
                self.store, self.host, OrderResolutionRules(), CaseAccessPolicy()
            )

    async def test_binding_precedes_start_and_exact_retry_is_idempotent(self):
        service = self.service(True)
        body = {
            **payload(order_id=seed_demo_data.ORDER_ID),
            "summary_intent": "order_summary",
        }

        async def verify_binding(case_id, actor):
            with psycopg.connect(self.dsn) as connection:
                row = connection.execute(
                    "SELECT order_id FROM order_demo_case_orders WHERE tenant_id = %s AND case_id = %s",
                    (actor.tenant_id, case_id),
                ).fetchone()
                self.assertEqual(row, (seed_demo_data.ORDER_ID,))

        self.host.start.side_effect = verify_binding
        first = await service.submit(self.actor, "reviewer", body, "synthetic-retry")
        repeated = await service.submit(self.actor, "reviewer", body, "synthetic-retry")
        self.assertEqual(first.id, repeated.id)
        self.assertEqual(self.host.start.await_count, 2)
        with self.assertRaises(Conflict):
            await service.submit(
                self.actor, "reviewer", payload(order_id="other"), "synthetic-retry"
            )
        with psycopg.connect(self.dsn) as connection:
            self.assertEqual(
                connection.execute(
                    "SELECT order_id FROM order_demo_case_orders WHERE case_id = %s",
                    (first.id,),
                ).fetchone(),
                (seed_demo_data.ORDER_ID,),
            )

    async def test_unknown_and_other_tenant_orders_never_start_host(self):
        service = self.service(True)
        other = Principal(
            f"synthetic-tenant-{uuid4()}",
            "owner",
            frozenset({"workflow.write"}),
            frozenset(),
        )
        for actor, order in (
            (self.actor, "unknown-order"),
            (other, seed_demo_data.ORDER_ID),
        ):
            with self.subTest(order=order, tenant=actor.tenant_id):
                key = uuid4().hex
                with self.assertRaises(Conflict):
                    await service.submit(
                        actor,
                        "reviewer",
                        {**payload(order_id=order), "summary_intent": "order_summary"},
                        key,
                    )
                with psycopg.connect(self.dsn) as connection:
                    self.assertIsNone(
                        connection.execute(
                            "SELECT id FROM wf_cases WHERE tenant_id = %s AND idempotency_key = %s",
                            (actor.tenant_id, key),
                        ).fetchone()
                    )
                    for table in (
                        "wf_cases",
                        "wf_audit",
                        "order_resolution_event_heads",
                        "order_resolution_events",
                    ):
                        self.assertEqual(
                            connection.execute(
                                psycopg.sql.SQL("SELECT count(*) FROM {}").format(
                                    psycopg.sql.Identifier(table)
                                )
                            ).fetchone()[0],
                            0,
                        )
        self.host.start.assert_not_awaited()

    async def test_retry_cannot_replace_existing_case_order_binding(self):
        service = self.service(True)
        body = {
            **payload(order_id=seed_demo_data.ORDER_ID),
            "summary_intent": "order_summary",
        }
        case = await service.submit(self.actor, "reviewer", body, "fixed-binding")
        self.assertTrue(self.store.has_matching_tool_binding(case.id))
        with psycopg.connect(self.dsn) as connection:
            connection.execute(
                """
                INSERT INTO order_demo_orders (tenant_id, order_id, customer_id, status)
                VALUES (%s, 'another-synthetic-order', %s, 'shipped')
                """,
                (self.tenant, seed_demo_data.CUSTOMER_ID),
            )
            connection.execute(
                "UPDATE order_demo_case_orders SET order_id = 'another-synthetic-order' "
                "WHERE tenant_id = %s AND case_id = %s",
                (self.tenant, case.id),
            )
        with self.assertRaises(Conflict):
            await service.submit(self.actor, "reviewer", body, "fixed-binding")
        self.assertFalse(self.store.has_matching_tool_binding(case.id))
        self.host.start.assert_awaited_once()
        with psycopg.connect(self.dsn) as connection:
            self.assertEqual(
                connection.execute(
                    "SELECT order_id FROM order_demo_case_orders WHERE case_id = %s",
                    (case.id,),
                ).fetchone(),
                ("another-synthetic-order",),
            )

    async def test_disabled_feature_keeps_legacy_submission(self):
        case = await self.service(False).submit(
            self.actor, "reviewer", payload(order_id="legacy-order"), uuid4().hex
        )
        self.host.start.assert_awaited_once_with(case.id, self.actor)
        with psycopg.connect(self.dsn) as connection:
            self.assertIsNone(
                connection.execute(
                    "SELECT 1 FROM order_demo_case_orders WHERE case_id = %s",
                    (case.id,),
                ).fetchone()
            )

    async def test_unbound_legacy_retry_and_recovery_do_not_grant_tool_access(self):
        from app.order_resolution import demo_data

        body = payload(order_id=seed_demo_data.ORDER_ID)
        case = await self.service(False).submit(self.actor, "reviewer", body, "legacy-retry")
        repeated = await self.service(True).submit(self.actor, "reviewer", body, "legacy-retry")
        self.assertEqual(repeated.id, case.id)
        self.assertEqual(self.host.start.await_count, 2)
        with patch.dict(os.environ, {"ORDER_RESOLUTION_TOOL_MCP_ENABLED": "true"}):
            self.assertIn((case.id, "created"), self.store.recoverable())
        self.assertFalse(self.store.has_matching_tool_binding(case.id))
        with psycopg.connect(self.dsn) as connection:
            for read in (demo_data.get_order_summary, demo_data.get_payment_summary):
                self.assertIsNone(
                    read(
                        connection,
                        tenant_id=self.tenant,
                        case_id=case.id,
                        order_id=seed_demo_data.ORDER_ID,
                    )
                )

    async def test_enabled_feature_keeps_ordinary_unseeded_submission(self):
        body = payload(order_id="ORDER-LOW")
        case = await self.service(True).submit(self.actor, "reviewer", body, "ordinary-order")
        self.assertEqual(case.payload, OrderResolutionRules().normalize_input(body))
        self.assertFalse(self.store.has_matching_tool_binding(case.id))
        self.host.start.assert_awaited_once_with(case.id, self.actor)

    async def test_unbound_legacy_summary_cannot_be_rebound_or_started(self):
        from tempfile import TemporaryDirectory

        from app.order_resolution.host import OrderResolutionWorkflowHost
        from app.order_resolution.workflow import build_order_resolution_workflow

        body = {
            **payload(order_id=seed_demo_data.ORDER_ID),
            "summary_intent": "order_summary",
        }
        rules = OrderResolutionRules()
        source = rules.normalize_input(body)
        identity = {
            "reviewer_id": "reviewer",
            "payload": rules.request_identity(source),
        }
        digest = hashlib.sha256(
            json.dumps(
                identity,
                ensure_ascii=False,
                sort_keys=True,
                separators=(",", ":"),
                allow_nan=False,
            ).encode()
        ).hexdigest()
        case = self.store.create(self.actor, "reviewer", source, "legacy-summary", digest)
        with self.assertRaises(Conflict):
            await self.service(True).submit(self.actor, "reviewer", body, "legacy-summary")
        self.host.start.assert_not_awaited()
        self.assertFalse(self.store.has_matching_tool_binding(case.id))

        with TemporaryDirectory() as directory:
            host = OrderResolutionWorkflowHost(
                self.store,
                object(),
                Path(directory) / "checkpoints",
                build_order_resolution_workflow,
            )
            host.supports_summary_intent = True
            with self.assertRaises(ToolReadUnavailable):
                await host.start(case.id, self.actor)
        self.assertIsNone(self.store.get(case.id).checkpoint_id)

    async def test_one_unbound_summary_does_not_block_other_case_recovery(self):
        from tempfile import TemporaryDirectory
        from types import SimpleNamespace

        from app.lifecycle import create_lifespan
        from app.order_resolution.action import RecordOrderResolutionAction
        from app.order_resolution.host import OrderResolutionWorkflowHost
        from app.order_resolution.workflow import build_order_resolution_workflow

        unbound = self.store.create(
            self.actor,
            "reviewer",
            {
                **payload(order_id=seed_demo_data.ORDER_ID),
                "summary_intent": "order_summary",
            },
            "recovery-summary",
            "a" * 64,
        )
        ordinary = self.store.create(
            self.actor, "reviewer", payload(), "recovery-ordinary", "b" * 64
        )
        with TemporaryDirectory() as directory:
            host = OrderResolutionWorkflowHost(
                self.store,
                RecordOrderResolutionAction().bind(self.store),
                Path(directory) / "checkpoints",
                build_order_resolution_workflow,
            )
            lifespan = create_lifespan(
                self.store,
                SimpleNamespace(initialize=lambda _: None),
                host,
                close_store=False,
            )
            with patch.dict(os.environ, {"ORDER_RESOLUTION_TOOL_MCP_ENABLED": "true"}):
                async with lifespan(None):
                    self.assertEqual(self.store.get(unbound.id).failure_code, "recovery_failed")
                    recovered = self.store.get(ordinary.id)
                    self.assertEqual(recovered.status, "completed")
                    self.assertTrue(recovered.execution_complete)
        with psycopg.connect(self.dsn) as connection:
            self.assertEqual(
                connection.execute(
                    "SELECT count(*) FROM order_resolution_effects WHERE case_id = %s",
                    (unbound.id,),
                ).fetchone()[0],
                0,
            )

    async def test_local_host_routes_tool_and_legacy_checkpoints_without_replaying_tools(
        self,
    ):
        from functools import partial
        from tempfile import TemporaryDirectory

        from app.order_resolution.action import RecordOrderResolutionAction
        from app.order_resolution.host import OrderResolutionWorkflowHost
        from app.order_resolution.workflow import build_order_resolution_workflow

        body = payload(amount="185.00")
        reviewer = Principal(
            self.tenant,
            "reviewer",
            frozenset({"workflow.approve"}),
            frozenset({"Workflow.Approver"}),
        )
        stage = unittest.mock.Mock()
        stage.run = AsyncMock()
        action = RecordOrderResolutionAction().bind(self.store)
        with TemporaryDirectory() as directory:
            root = Path(directory) / "checkpoints"
            staged_host = OrderResolutionWorkflowHost(
                self.store,
                action,
                root,
                partial(build_order_resolution_workflow, tool_stage=stage),
            )
            legacy_host = OrderResolutionWorkflowHost(
                self.store, action, root, build_order_resolution_workflow
            )
            service = OrderResolutionService(
                self.store, staged_host, OrderResolutionRules(), CaseAccessPolicy()
            )
            for version in ("tool-stage", "legacy"):
                with self.subTest(version=version):
                    case = self.store.create(
                        self.actor, "reviewer", body, f"route-{version}", "c" * 64
                    )
                    if version == "tool-stage":
                        storage = staged_host._storage(case.id)
                        workflow = staged_host._workflow(storage)
                        requests, _ = await staged_host._events(
                            workflow.run({"case_id": str(case.id)}, stream=True),
                            case.id,
                        )
                        self.assertEqual(len(requests), 1)
                        self.assertEqual(self.store.get(case.id).status, "created")
                        await staged_host.start(case.id, self.actor)
                    else:
                        await legacy_host.start(case.id, self.actor)
                    pending = self.store.get(case.id)
                    proposal = self.store.get_current_proposal(str(case.id))
                    result = await service.decide_bound(
                        reviewer,
                        case.id,
                        "approved",
                        proposal_version=proposal.proposal_version,
                        action=proposal.action,
                        destination_id=proposal.destination_id,
                        handle=pending.request_id,
                        channel=proposal.decision_channel,
                    )
                    self.assertTrue(result.execution_complete)
                    self.assertEqual(result.status, "completed")
                    self.assertEqual(stage.run.await_count, 1)

    async def test_summary_commit_recovers_before_approval_without_replaying_stage(self):
        from functools import partial
        from tempfile import TemporaryDirectory
        from types import SimpleNamespace

        from app.order_resolution.action import RecordOrderResolutionAction
        from app.order_resolution.host import OrderResolutionWorkflowHost
        from app.order_resolution.workflow import build_order_resolution_workflow

        body = {
            **payload(order_id=seed_demo_data.ORDER_ID, amount="185.00"),
            "summary_intent": "order_summary",
        }
        reviewer = Principal(
            self.tenant,
            "reviewer",
            frozenset({"workflow.approve"}),
            frozenset({"Workflow.Approver"}),
        )
        stage = SimpleNamespace(run=AsyncMock(return_value=SimpleNamespace(status="success")))
        with TemporaryDirectory() as directory:
            host = OrderResolutionWorkflowHost(
                self.store,
                RecordOrderResolutionAction().bind(self.store),
                Path(directory) / "checkpoints",
                partial(build_order_resolution_workflow, tool_stage=stage),
            )
            # This fixture does not establish hosted authority; production remains fail-closed.
            host.supports_summary_intent = True
            with patch.dict(os.environ, {"ORDER_RESOLUTION_TOOL_MCP_ENABLED": "true"}):
                service = OrderResolutionService(
                    self.store, host, OrderResolutionRules(), CaseAccessPolicy()
                )
            with patch.object(self.store, "save_pending", side_effect=Conflict("interrupted")):
                interrupted = await service.submit(self.actor, "reviewer", body, "summary-retry")
            self.assertEqual(interrupted.status, "created")
            self.assertEqual(interrupted.payload["summary_intent"], "order_summary")
            self.assertIn("proposal", interrupted.payload)
            self.assertEqual(stage.run.await_count, 1)

            pending = await service.submit(self.actor, "reviewer", body, "summary-retry")
            self.assertEqual((pending.id, pending.status), (interrupted.id, "pending"))
            self.assertEqual(pending.payload["summary_intent"], "order_summary")
            self.assertEqual(stage.run.await_count, 1)
            with self.assertRaises(Conflict):
                await service.submit(
                    self.actor,
                    "reviewer",
                    {**body, "summary_intent": "payment_summary"},
                    "summary-retry",
                )
            proposal = self.store.get_current_proposal(str(pending.id))
            result = await service.decide_bound(
                reviewer,
                pending.id,
                "approved",
                proposal_version=proposal.proposal_version,
                action=proposal.action,
                destination_id=proposal.destination_id,
                handle=pending.request_id,
                channel=proposal.decision_channel,
            )
            self.assertEqual((result.status, result.execution_complete), ("completed", True))
            self.assertEqual(result.payload["summary_intent"], "order_summary")
            self.assertEqual(stage.run.await_count, 1)
            with psycopg.connect(self.dsn) as connection:
                count = connection.execute(
                    "SELECT count(*) FROM order_resolution_effects WHERE case_id = %s",
                    (pending.id,),
                ).fetchone()[0]
            self.assertEqual(count, 1)

    async def test_concurrent_retries_create_one_bound_case(self):
        service = self.service(True)
        body = {
            **payload(order_id=seed_demo_data.ORDER_ID),
            "summary_intent": "order_summary",
        }
        barrier = threading.Barrier(2)

        def submit():
            barrier.wait(timeout=10)
            return asyncio.run(service.submit(self.actor, "reviewer", body, "concurrent-retry"))

        with ThreadPoolExecutor(max_workers=2) as pool:
            futures = [pool.submit(submit) for _ in range(2)]
            first, second = [future.result(timeout=30) for future in futures]
        self.assertEqual(first.id, second.id)
        with psycopg.connect(self.dsn) as connection:
            self.assertEqual(
                connection.execute(
                    """
                    SELECT count(*) FROM order_demo_case_orders
                    WHERE tenant_id = %s AND case_id = %s AND order_id = %s
                    """,
                    (self.tenant, first.id, seed_demo_data.ORDER_ID),
                ).fetchone()[0],
                1,
            )
            self.assertEqual(
                connection.execute(
                    "SELECT count(*) FROM order_resolution_events WHERE case_id = %s "
                    "AND event_type = 'case.created'",
                    (first.id,),
                ).fetchone()[0],
                1,
            )
        with patch.dict(os.environ, {"ORDER_RESOLUTION_TOOL_MCP_ENABLED": "true"}):
            self.assertIn((first.id, "created"), self.store.recoverable())
