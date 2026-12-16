"""Synthetic integration test against an isolated PostgreSQL database."""

import asyncio
import os
import sys
import unittest
from contextlib import asynccontextmanager
from uuid import uuid4

from langgraph.checkpoint.postgres.aio import AsyncPostgresSaver

from order_resolution_langgraph.graph import ReviewDecision
from order_resolution_langgraph.review_lock import review_lock
from order_resolution_langgraph.runtime import OrderResolutionRuntime
from test_runtime import RuntimeServices

_previous_policy = None


def setUpModule():
    global _previous_policy
    if sys.platform == "win32":
        _previous_policy = asyncio.get_event_loop_policy()
        asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())


def tearDownModule():
    if _previous_policy is not None:
        asyncio.set_event_loop_policy(_previous_policy)


@unittest.skipUnless(os.environ.get("PROBE_DATABASE_URL"), "PROBE_DATABASE_URL is required")
class RuntimePostgresTest(unittest.IsolatedAsyncioTestCase):
    async def test_case_lock_is_exclusive_and_released_with_connection(self):
        case_id = str(uuid4())
        async with (
            AsyncPostgresSaver.from_conn_string(os.environ["PROBE_DATABASE_URL"]) as first,
            AsyncPostgresSaver.from_conn_string(os.environ["PROBE_DATABASE_URL"]) as second,
        ):
            async with review_lock(first, case_id):
                with self.assertRaisesRegex(RuntimeError, "already owned"):
                    async with review_lock(second, case_id):
                        self.fail("A concurrent owner acquired the lock.")
            async with review_lock(second, case_id):
                pass

    async def test_decisions_resume_bound_checkpoints_from_new_connection(self):
        @asynccontextmanager
        async def open_saver():
            async with AsyncPostgresSaver.from_conn_string(os.environ["PROBE_DATABASE_URL"]) as saver:
                await saver.setup()
                yield saver

        for outcome in ("approved", "rejected"):
            case_id = str(uuid4())
            services = RuntimeServices(case_id)
            verified = []

            async def verify(decision):
                verified.append(decision.decision)

            starter = OrderResolutionRuntime(services, open_saver, verify)
            self.assertEqual((await starter.start(case_id, "conversation"))["decision"], "pending")
            decision = ReviewDecision(
                case_id=case_id, proposal_version=1, action="partial_refund_10",
                destination_id="synthetic-refund", handle=services.request_id,
                channel="foundry-responses", decision=outcome, conversation_id="conversation",
            )
            resumer = OrderResolutionRuntime(services, open_saver, verify)
            self.assertEqual((await resumer.review(decision))["decision"], outcome)
            self.assertEqual(verified, [outcome])
            self.assertEqual(services.effects, [outcome])


if __name__ == "__main__":
    unittest.main()
