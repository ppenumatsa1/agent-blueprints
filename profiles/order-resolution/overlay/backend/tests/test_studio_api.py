import unittest
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from uuid import UUID, uuid4

import psycopg

from app.api.studio_schemas import ObservationBatch, StepEvent
from app.domain.errors import InvalidInput
from app.domain.models import Principal
from app.order_resolution.migrations import upgrade
from app.usecases.history import decode_history_cursor
from tests import test_order_resolution_api as fixtures
from tests.test_security import OWNER, TENANT


class StudioApiTests(unittest.TestCase):
    """Real PostgreSQL/API tests, sharing setup rather than shared test files."""

    setUpClass = classmethod(fixtures.OrderResolutionApiTests.setUpClass.__func__)
    _drop_schema = fixtures.OrderResolutionApiTests._drop_schema
    client = fixtures.OrderResolutionApiTests.client
    headers = staticmethod(fixtures.OrderResolutionApiTests.headers)
    submit = fixtures.OrderResolutionApiTests.submit

    def setUp(self):
        fixtures.OrderResolutionApiTests.setUp(self)
        self.addCleanup(self.store.close)

    def case(self, client):
        record = self.submit(
            client, fixtures.payload("private-order", "50.00", 5, [fixtures.late_policy()])
        )
        case_id = UUID(record["id"])
        self.store.bind_hosted_principal(
            case_id,
            Principal(TENANT, OWNER, frozenset({"workflow.read"}), frozenset()),
            conversation_id="bound-conversation",
            principal_kind="owner",
        )
        return case_id

    def batch(self, *, phase="start", capture_status="complete", when=None):
        invocation = uuid4()
        instance = uuid4()
        timestamp = when or datetime.now(timezone.utc)
        common = dict(
            stage_instance_id=instance,
            invocation_id=invocation,
            phase=phase,
            stage="authorization",
            trace_id="1" * 32,
            span_id="2" * 16,
        )
        return ObservationBatch(
            batch_id=uuid4(),
            conversation_id="bound-conversation",
            invocation_id=invocation,
            phase=phase,
            capture_status=capture_status,
            events=[
                StepEvent(event_id=uuid4(), state="started", created_at=timestamp, **common),
                StepEvent(
                    event_id=uuid4(),
                    state="succeeded",
                    created_at=timestamp + timedelta(microseconds=1),
                    **common,
                ),
            ],
        )

    def append(self, client, case_id, batch, *, token=None):
        return client.post(
            f"/api/internal/hosted/v1/cases/{case_id}/observations",
            headers=self.headers(token or self.service_token),
            json=batch.model_dump(mode="json"),
        )

    def test_public_routes_and_unchanged_v1_with_live_safe_output(self):
        with self.client() as client:
            case_id = self.case(client)
            headers = self.headers(self.owner_token)
            old = client.get("/api/cases", headers=headers).json()
            self.assertEqual(old["schema_version"], "workflow-history/1")
            self.assertEqual(
                set(old["items"][0]),
                {
                    "id",
                    "status",
                    "decision",
                    "created_at",
                    "updated_at",
                },
            )
            history = client.get("/api/studio/cases", headers=headers).json()
            self.assertEqual(history["schema_version"], "workflow-history/2")
            self.assertIsNone(history["items"][0]["decision"])
            self.assertEqual(history["items"][0]["input_summary"], "Late delivery · 5 days late")
            view = client.get(f"/api/studio/cases/{case_id}", headers=headers)
            self.assertEqual(view.status_code, 200, view.text)
            result = view.json()
            self.assertEqual(result["latest_output"]["state"], "applied")
            self.assertEqual(result["latest_output"]["verified_actions"][0]["amount"], "5.00")
            self.assertFalse(result["decision_availability"]["allowed"])
            self.assertNotIn("private-order", view.text)
            self.assertNotIn("destination_id", view.text)
            self.assertEqual(client.get("/api/studio/tests", headers=headers).status_code, 200)
            isolated = client.post("/api/studio/tests/ORS-001/run", headers=headers, json={})
            self.assertEqual(isolated.status_code, 200, isolated.text)
            self.assertEqual(isolated.json()["schema_version"], "workflow-isolated-test-result/1")
            with self.store.connect() as connection:
                count = connection.execute("SELECT count(*) AS count FROM wf_cases").fetchone()
            self.assertEqual(count["count"], 1)
            self.assertEqual(
                client.get("/api/internal/hosted/v1/studio/tests", headers=headers).status_code,
                404,
            )

    def test_service_identity_conversation_authorization_and_read_denial(self):
        with self.client() as client:
            case_id = self.case(client)
            batch = self.batch()
            for token in (self.owner_token, self.reviewer_token):
                response = self.append(client, case_id, batch, token=token)
                self.assertEqual(response.status_code, 401, response.text)
            wrong = batch.model_copy(update={"conversation_id": "wrong"})
            self.assertEqual(self.append(client, case_id, wrong).status_code, 403)
            other_token = self.tokens.token(subject="80000000-0000-4000-8000-000000000008")
            for suffix in ("", "/steps"):
                response = client.get(
                    f"/api/studio/cases/{case_id}{suffix}",
                    headers=self.headers(other_token),
                )
                self.assertEqual(response.status_code, 403, response.text)
            other_history = client.get("/api/studio/cases", headers=self.headers(other_token))
            self.assertEqual(other_history.json()["items"], [])

    def test_frozen_batch_retry_is_idempotent_and_conflicts_roll_back(self):
        with self.client() as client:
            case_id = self.case(client)
            batch = self.batch()
            for _ in range(2):
                response = self.append(client, case_id, batch)
                self.assertEqual(response.status_code, 200, response.text)
                self.assertEqual(response.json()["accepted"], 2)
            with ThreadPoolExecutor(max_workers=4) as executor:
                results = list(
                    executor.map(lambda _: self.store.append_observations(case_id, batch), range(4))
                )
            self.assertEqual(results, [2, 2, 2, 2])
            changed = batch.model_copy(update={"capture_status": "incomplete"})
            self.assertEqual(self.append(client, case_id, changed).status_code, 409)
            event = batch.events[0].model_copy(update={"created_at": datetime.now(timezone.utc)})
            mutated = batch.model_copy(update={"batch_id": uuid4(), "events": [event]})
            self.assertEqual(self.append(client, case_id, mutated).status_code, 409)
            with self.store.connect() as connection:
                counts = connection.execute(
                    """
                    SELECT
                        (SELECT count(*) FROM order_resolution_observations) AS events,
                        (SELECT count(*) FROM order_resolution_observation_batches) AS batches
                    """
                ).fetchone()
                self.assertEqual(counts, {"events": 2, "batches": 1})
            self.assertEqual(self.store.get(case_id).status, "completed")

    def test_legacy_unpaired_incomplete_and_complete_are_honest(self):
        with self.client() as client:
            case_id = self.case(client)
            route = f"/api/studio/cases/{case_id}/steps"
            headers = self.headers(self.owner_token)
            self.assertEqual(
                client.get(route, headers=headers).json()["completeness"],
                "incomplete",
            )
            with self.store.connect() as connection:
                connection.execute(
                    """
                    UPDATE wf_cases SET created_at = (
                        SELECT enabled_at - interval '1 second'
                        FROM order_resolution_observation_schema WHERE version = 1
                    ) WHERE id = %s
                    """,
                    (case_id,),
                )
            self.assertEqual(
                client.get(route, headers=headers).json()["completeness"],
                "legacy_lifecycle_only",
            )
            batch = self.batch()
            started = batch.model_copy(
                update={
                    "batch_id": uuid4(),
                    "capture_status": "recording",
                    "events": batch.events[:1],
                }
            )
            self.assertEqual(self.append(client, case_id, started).status_code, 200)
            self.assertEqual(
                client.get(route, headers=headers).json()["completeness"], "incomplete"
            )
            terminal = batch.model_copy(update={"events": batch.events[1:]})
            self.assertEqual(self.append(client, case_id, terminal).status_code, 200)
            self.assertEqual(client.get(route, headers=headers).json()["completeness"], "complete")
            marker = batch.model_copy(
                update={
                    "batch_id": uuid4(),
                    "capture_status": "incomplete",
                    "events": [],
                }
            )
            self.assertEqual(self.append(client, case_id, marker).status_code, 200)
            self.assertEqual(
                client.get(route, headers=headers).json()["completeness"], "incomplete"
            )

    def test_repeated_stages_stable_cursor_and_late_commit_refresh(self):
        with self.client() as client:
            case_id = self.case(client)
            route = f"/api/studio/cases/{case_id}/steps"
            headers = self.headers(self.owner_token)
            first = self.batch(when=datetime.now(timezone.utc) - timedelta(seconds=5))
            self.assertEqual(self.append(client, case_id, first).status_code, 200)
            page = client.get(route, headers=headers, params={"limit": 1}).json()
            self.assertIsNotNone(page["next_cursor"])
            late = self.batch()
            self.assertEqual(self.append(client, case_id, late).status_code, 200)
            older = client.get(
                route,
                headers=headers,
                params={
                    "limit": 1,
                    "cursor": page["next_cursor"],
                },
            ).json()
            self.assertEqual(older["items"][0]["event_id"], str(first.events[0].event_id))
            refreshed = client.get(route, headers=headers).json()
            self.assertEqual(len(refreshed["items"]), 4)
            self.assertEqual(len({e["event_id"] for e in refreshed["items"]}), 4)
            self.assertEqual(refreshed["completeness"], "complete")
            other_id = uuid4()
            cursor = page["next_cursor"]
            with self.assertRaisesRegex(InvalidInput, "cursor"):
                decode_history_cursor(cursor, f"studio-steps:{other_id}")

    def test_forward_migration_is_idempotent_and_observations_are_immutable(self):
        upgrade(self.settings.database_url)
        with self.client() as client:
            case_id = self.case(client)
            self.assertEqual(self.append(client, case_id, self.batch()).status_code, 200)
            for table in ("order_resolution_observations", "order_resolution_observation_batches"):
                with self.assertRaises(psycopg.errors.RaiseException):
                    with self.store.connect() as connection:
                        connection.execute(f"DELETE FROM {table} WHERE case_id = %s", (case_id,))


if __name__ == "__main__":
    unittest.main()
