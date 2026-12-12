import asyncio
import os
import unittest
from contextlib import asynccontextmanager
from dataclasses import replace
from pathlib import Path
from uuid import uuid4

from agent_framework import WorkflowCheckpoint, WorkflowCheckpointException
from app.order_resolution import __file__ as order_resolution_module
from psycopg import AsyncConnection, errors, sql

import test_application
from order_resolution_hosted.checkpoint_resume import resume_pending_checkpoint
from order_resolution_hosted.checkpoint_store import PostgresCheckpointStorage


@unittest.skipUnless(
    os.environ.get("ORS_CHECKPOINT_TEST_DSN"), "disposable PostgreSQL required"
)
class PostgresCheckpointTests(unittest.IsolatedAsyncioTestCase):
    @asynccontextmanager
    async def checkpoint_database(self, *case_ids):
        dsn = os.environ["ORS_CHECKPOINT_TEST_DSN"]
        schema = sql.Identifier(f"checkpoint_test_{uuid4().hex}")
        async with await AsyncConnection.connect(dsn) as conn:
            await conn.execute(sql.SQL("CREATE SCHEMA {}").format(schema))
            await conn.execute(sql.SQL("SET LOCAL search_path TO {}").format(schema))
            await conn.execute("CREATE TABLE wf_cases (id uuid PRIMARY KEY)")
            for case_id in case_ids:
                await conn.execute("INSERT INTO wf_cases (id) VALUES (%s)", (case_id,))
            migration = (
                Path(order_resolution_module).parents[2]
                / "migrations"
                / "0013_order_resolution_checkpoints.sql"
            )
            await conn.execute(migration.read_text(encoding="utf-8"))

        @asynccontextmanager
        async def connect():
            async with await AsyncConnection.connect(dsn) as conn:
                await conn.execute(sql.SQL("SET LOCAL search_path TO {}").format(schema))
                yield conn

        try:
            yield connect
        finally:
            async with await AsyncConnection.connect(dsn) as conn:
                await conn.execute(sql.SQL("DROP SCHEMA {} CASCADE").format(schema))

    async def test_durable_scoping_and_immutable_checkpoint_ids(self):
        case_id, other_case_id = uuid4(), uuid4()
        async with self.checkpoint_database(case_id, other_case_id) as connect:
            original = PostgresCheckpointStorage(connect, case_id=case_id)
            resumed = PostgresCheckpointStorage(connect, case_id=case_id)
            other = PostgresCheckpointStorage(connect, case_id=other_case_id)
            missing_case = PostgresCheckpointStorage(connect, case_id=uuid4())
            parent = WorkflowCheckpoint(
                "order-resolution", "synthetic-graph", checkpoint_id="z-parent"
            )
            child = replace(parent, checkpoint_id="a-child", previous_checkpoint_id="z-parent")
            with self.assertRaises(errors.ForeignKeyViolation):
                await missing_case.save(parent)
            ids = await asyncio.gather(original.save(parent), resumed.save(parent))
            self.assertEqual(ids, ["z-parent", "z-parent"])
            self.assertEqual(await resumed.load("z-parent"), parent)
            with self.assertRaises(WorkflowCheckpointException):
                await other.load("z-parent")
            with self.assertRaises(WorkflowCheckpointException):
                await resumed.save(replace(parent, state={"changed": True}))
            await original.save(child)
            self.assertEqual(await resumed.get_latest(workflow_name=parent.workflow_name), child)
            self.assertEqual(await other.list_checkpoint_ids(workflow_name=parent.workflow_name), [])
            self.assertFalse(await other.delete("z-parent"))
            self.assertTrue(await resumed.delete("a-child"))
            self.assertEqual(
                await original.list_checkpoint_ids(workflow_name=parent.workflow_name),
                ["z-parent"],
            )

    async def test_real_graph_restores_pending_approval_in_a_fresh_workflow(self):
        fixture = test_application.ApplicationTests()
        fixture.setUp()
        self.addCleanup(fixture.doCleanups)
        application = test_application.GeneratedOrderResolutionApplication(
            store=fixture.store,
            action=object(),
            policy=test_application.CaseAccessPolicy(),
            identity_bindings=fixture.bindings,
            workflow_factory=test_application.build_order_resolution_workflow,
        )
        caller = fixture.caller
        conversation = "conversation-1"
        async with self.checkpoint_database(fixture.case_id) as connect:
            start = application.authorize_start(caller, conversation, fixture.case_id)
            initial = PostgresCheckpointStorage(connect, case_id=fixture.case_id)
            workflow = application.build_workflow(caller, conversation)
            events = [
                event async for event in workflow.run(
                    start, checkpoint_storage=initial, stream=True
                )
            ]
            handle = start["request_id"]
            self.assertEqual([e.request_id for e in events if e.type == "request_info"], [handle])
            checkpoint_id = workflow.get_last_checkpoint_id()
            self.assertIsNotNone(checkpoint_id)

            restored = PostgresCheckpointStorage(connect, case_id=fixture.case_id)
            response = application.authorize_resume(
                caller, conversation, handle, fixture.decision(handle=handle)
            )
            for invalid in (
                {"case_id": uuid4()},
                {"handle": "not-the-pending-approval"},
                {"conversation_id": "not-the-bound-conversation"},
            ):
                with self.subTest(invalid=invalid), self.assertRaisesRegex(
                    WorkflowCheckpointException, "authorized pending"
                ):
                    [
                        event async for event in resume_pending_checkpoint(
                            application.build_workflow(caller, conversation),
                            restored,
                            checkpoint_id=checkpoint_id,
                            decision=response.model_copy(update=invalid),
                        )
                    ]
            self.assertEqual(fixture.store.applied, [])
            fresh_workflow = application.build_workflow(caller, conversation)
            resumed = [
                event async for event in resume_pending_checkpoint(
                    fresh_workflow,
                    restored,
                    checkpoint_id=checkpoint_id,
                    decision=response,
                )
            ]
            self.assertEqual(
                [event.data for event in resumed if event.type == "output"],
                [{"case_id": str(fixture.case_id), "decision": "approved"}],
            )
            self.assertEqual(fixture.store.applied, [True])
