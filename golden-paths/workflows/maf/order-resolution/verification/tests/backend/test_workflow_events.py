import json
import threading
import unittest
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest.mock import AsyncMock, patch
from uuid import UUID, uuid4

import psycopg
from psycopg import sql
from psycopg.types.json import Jsonb

from pydantic import ValidationError

from app.api.studio_schemas import (
    ExecutorObservation,
    ObservationBatchV2,
    StepEvent,
    ToolObservedEventData,
)
from app.domain.errors import AccessDenied, AuthenticationFailed, Conflict
from app.domain.models import Principal
from app.order_resolution.durability import Decision, DecisionRecord
from app.order_resolution.effects import EffectRequest
from app.order_resolution.events import (
    append_case_status,
    append_decision_denied,
    append_tool_observation,
    decode_event_cursor,
)
from app.order_resolution.migrations import upgrade
from app.order_resolution.persistence import (
    HOSTED_CHANNEL,
    IdempotencyDigestConflict,
    OrderResolutionStore,
)
from app.order_resolution.rules import OrderResolutionRules
from tests.backend import test_order_resolution_api as fixtures
from tests.backend import test_poc_self_decision as poc_fixtures
from tests.backend import test_studio_api as studio_fixtures
from tests.backend.test_security import OWNER, REVIEWER, STRANGER, TENANT


class WorkflowEventTests(unittest.TestCase):
    setUpClass = classmethod(fixtures.OrderResolutionApiTests.setUpClass.__func__)
    _drop_schema = fixtures.OrderResolutionApiTests._drop_schema
    client = fixtures.OrderResolutionApiTests.client
    headers = staticmethod(fixtures.OrderResolutionApiTests.headers)
    submit = fixtures.OrderResolutionApiTests.submit
    case = studio_fixtures.StudioApiTests.case
    batch = studio_fixtures.StudioApiTests.batch
    append = studio_fixtures.StudioApiTests.append

    def setUp(self):
        fixtures.OrderResolutionApiTests.setUp(self)
        self.addCleanup(self.store.close)

    def pending(self, client):
        record = self.submit(
            client,
            fixtures.payload("private-pending", "185.00", 5, [fixtures.late_policy()]),
        )
        case_id = UUID(record["id"])
        self.store.bind_hosted_principal(
            case_id,
            Principal(TENANT, OWNER, frozenset({"workflow.read"}), frozenset()),
            conversation_id="bound-conversation",
            principal_kind="owner",
        )
        return case_id, record

    def source_case(self, *, evidence=None):
        source = fixtures.payload(
            "private-source",
            "185.00",
            5,
            evidence if evidence is not None else [fixtures.late_policy()],
        )
        actor = Principal(TENANT, OWNER, frozenset({"workflow.read"}), frozenset())
        case = self.store.create(actor, REVIEWER, source, str(uuid4()), "a" * 64)
        return case.id, source

    def page(self, client, case_id, **params):
        response = client.get(
            f"/api/studio/cases/{case_id}/events",
            headers=self.headers(self.owner_token),
            params=params,
        )
        self.assertEqual(response.status_code, 200, response.text)
        return response.json()

    @staticmethod
    def frames(response):
        result = []
        for frame in response.text.split("\n\n"):
            lines = frame.splitlines()
            if "event: workflow.event" not in lines:
                continue
            cursor = next(line[4:].strip() for line in lines if line.startswith("id:"))
            data = next(line[5:].strip() for line in lines if line.startswith("data:"))
            event = json.loads(data)
            if event["cursor"] != cursor:
                raise AssertionError("The SSE id and event cursor differ.")
            result.append(event)
        return result

    def stream(
        self,
        client,
        case_id,
        *,
        after=None,
        token=None,
        authenticate=None,
        header=True,
        schema_version=None,
        timeout_seconds=0.4,
    ):
        auth = authenticate or (lambda request, value: self.identity.authenticate(value))
        headers = self.headers(token or self.owner_token)
        params = {}
        if schema_version is not None:
            params["schema_version"] = schema_version
        if after is not None:
            if header:
                headers["Last-Event-ID"] = after
            else:
                params["after"] = after
        with (
            patch(
                "app.api.routes.activity_stream.stream_authenticate",
                new=AsyncMock(side_effect=auth),
            ),
            patch("app.api.routes.activity_stream.STREAM_SECONDS", timeout_seconds),
            patch("app.api.routes.activity_stream.HEARTBEAT_SECONDS", 0.05),
        ):
            return client.get(
                f"/api/studio/cases/{case_id}/events/stream",
                headers=headers,
                params=params,
            )

    def reject_event(self, event_type, state="*"):
        with self.store.connect() as connection:
            connection.execute(
                """
                CREATE FUNCTION reject_test_event() RETURNS trigger LANGUAGE plpgsql AS $$
                BEGIN
                    IF NEW.event_type = TG_ARGV[0]
                        AND (TG_ARGV[1] = '*' OR NEW.body->>'status' = TG_ARGV[1]) THEN
                        RAISE EXCEPTION 'private-event-failure';
                    END IF;
                    RETURN NEW;
                END;
                $$
                """
            )
            connection.execute(
                sql.SQL(
                    """
                    CREATE TRIGGER reject_test_event BEFORE INSERT ON order_resolution_events
                    FOR EACH ROW EXECUTE FUNCTION reject_test_event({}, {})
                    """
                ).format(sql.Literal(event_type), sql.Literal(state))
            )

    def test_event_version_capability_only_follows_a_valid_authorized_page(self):
        with self.client() as client:
            case_id = self.case(client)
            path = f"/api/studio/cases/{case_id}/events"
            headers = self.headers(self.owner_token)
            response = client.get(path, headers=headers, params={"schema_version": 2})
            self.assertEqual(response.status_code, 200, response.text)
            self.assertEqual(response.json()["schema_version"], "workflow-events/2")
            self.assertEqual(response.headers["X-Workflow-Event-Max-Version"], "3")
            for params in ({"schema_version": 4}, {"schema_version": 2, "limit": 0}):
                with self.subTest(params=params):
                    invalid = client.get(path, headers=headers, params=params)
                    self.assertEqual(invalid.status_code, 422)
                    self.assertEqual(invalid.json(), {"detail": "Invalid request."})
                    self.assertNotIn("X-Workflow-Event-Max-Version", invalid.headers)

    def test_tool_observations_mixed_history_replay_and_authorization(self):
        migration = (
            Path(__file__).resolve().parents[3]
            / "backend"
            / "migrations"
            / "0011_order_resolution_tool_events.sql"
        ).read_text(encoding="utf-8")
        with self.store.connect() as connection:
            connection.execute(migration)
            connection.execute(migration)

        with self.client() as client:
            case_id = self.case(client)
            correlation = uuid4()
            identifier = uuid4()
            requested = ToolObservedEventData(
                tool="get_payment_summary",
                state="requested",
                correlation_id=correlation,
            )
            with self.store.connect() as connection:
                append_tool_observation(connection, case_id, identifier, requested)
                append_tool_observation(connection, case_id, identifier, requested)
                append_decision_denied(connection, case_id, 123456)
                append_tool_observation(
                    connection,
                    case_id,
                    uuid4(),
                    ToolObservedEventData(
                        tool="get_payment_summary",
                        state="denied",
                        correlation_id=correlation,
                        reason="not_authorized",
                        policy_digest="a" * 64,
                    ),
                )
                append_tool_observation(
                    connection,
                    case_id,
                    uuid4(),
                    ToolObservedEventData(tool=None, state="no-call", correlation_id=uuid4()),
                )
                append_tool_observation(
                    connection,
                    case_id,
                    uuid4(),
                    ToolObservedEventData(
                        tool=None, state="failed", correlation_id=uuid4(), reason="timeout"
                    ),
                )
                append_tool_observation(
                    connection,
                    case_id,
                    uuid4(),
                    ToolObservedEventData(
                        tool=None,
                        state="denied",
                        correlation_id=uuid4(),
                        reason="not_authorized",
                    ),
                )
                append_tool_observation(
                    connection,
                    case_id,
                    uuid4(),
                    ToolObservedEventData(
                        tool="get_order_summary",
                        state="failed",
                        correlation_id=uuid4(),
                        reason="execution_error",
                    ),
                )
                successful_call = uuid4()
                for state in ("requested", "allowed", "started", "succeeded"):
                    append_tool_observation(
                        connection,
                        case_id,
                        uuid4(),
                        ToolObservedEventData(
                            tool="get_order_summary", state=state, correlation_id=successful_call
                        ),
                    )
                append_case_status(connection, case_id, "tool-test:status")
            with self.assertRaises(Conflict), self.store.connect() as connection:
                append_tool_observation(
                    connection,
                    case_id,
                    identifier,
                    requested.model_copy(update={"state": "failed"}),
                )
            rolled_back = uuid4()
            with (
                self.assertRaisesRegex(RuntimeError, "rollback"),
                self.store.connect() as connection,
            ):
                append_tool_observation(connection, case_id, rolled_back, requested)
                raise RuntimeError("rollback")
            with self.store.connect() as connection:
                self.assertIsNone(
                    connection.execute(
                        "SELECT 1 FROM order_resolution_events WHERE case_id = %s AND source_key = %s",
                        (case_id, f"tool:{rolled_back}"),
                    ).fetchone()
                )

            histories = {}
            for version in (1, 2, 3):
                items = []
                cursor = None
                while True:
                    params = {"schema_version": version, "limit": 1}
                    if cursor is not None:
                        params["after"] = cursor
                    result = self.page(client, case_id, **params)
                    items.extend(result["items"])
                    cursor = result["next_cursor"]
                    if not result["has_more"]:
                        break
                histories[version] = items
                self.assertEqual(len({event["event_id"] for event in items}), len(items))
                self.assertEqual(
                    [decode_event_cursor(case_id, event["cursor"]) for event in items],
                    sorted(decode_event_cursor(case_id, event["cursor"]) for event in items),
                )
                self.assertEqual(
                    self.frames(
                        self.stream(client, case_id, schema_version=version, timeout_seconds=2)
                    ),
                    items,
                )

            v3 = histories[3]
            tool_events = [event for event in v3 if event["type"] == "tool.observed"]
            self.assertEqual(
                [event["data"]["state"] for event in tool_events],
                [
                    "requested",
                    "denied",
                    "no-call",
                    "failed",
                    "denied",
                    "failed",
                    "requested",
                    "allowed",
                    "started",
                    "succeeded",
                ],
            )
            self.assertEqual(
                [e["event_id"] for e in histories[2]],
                [e["event_id"] for e in v3 if e["type"] != "tool.observed"],
            )
            self.assertEqual(
                [e["event_id"] for e in histories[1]],
                [
                    e["event_id"]
                    for e in v3
                    if e["type"] not in ("tool.observed", "executor.observed", "decision.denied")
                ],
            )
            hidden_cursor = tool_events[0]["cursor"]
            for version in (1, 2):
                after = self.page(client, case_id, after=hidden_cursor, schema_version=version)
                expected = [
                    e
                    for e in histories[version]
                    if decode_event_cursor(case_id, e["cursor"])
                    > decode_event_cursor(case_id, hidden_cursor)
                ]
                self.assertEqual(after["items"], expected)
                self.assertEqual(
                    self.frames(
                        self.stream(client, case_id, after=hidden_cursor, schema_version=version)
                    ),
                    expected,
                )
            for version in (1, 2, 3):
                denied = client.get(
                    f"/api/studio/cases/{case_id}/events",
                    headers=self.headers(self.tokens.token(subject=STRANGER)),
                    params={"schema_version": version},
                )
                self.assertEqual(denied.status_code, 403)
                self.assertEqual(
                    self.stream(
                        client,
                        case_id,
                        token=self.tokens.token(subject=STRANGER),
                        schema_version=version,
                    ).status_code,
                    403,
                )

    def test_tool_observation_rejects_untrusted_details_and_invalid_combinations(self):
        valid = {
            "tool": "get_order_summary",
            "state": "requested",
            "correlation_id": uuid4(),
        }
        for update in (
            {"tool": "private-tool"},
            {"state": "no-call"},
            {"role": "secret"},
            {"arguments": {"payment": "secret"}},
            {"reason": "private identity"},
            {"policy_digest": "a" * 64},
            {"correlation_id": UUID(int=0)},
            {"state": "no-call", "tool": None, "reason": "not_authorized"},
            {"state": "no-call", "tool": None, "reason": "timeout"},
            {"state": "failed", "tool": None},
            {
                "state": "denied",
                "tool": None,
                "reason": "not_authorized",
                "policy_digest": "a" * 64,
            },
            {"state": "denied", "reason": "execution_error"},
            {"state": "failed", "reason": "not_authorized"},
        ):
            with self.subTest(update=update), self.assertRaises(ValidationError):
                ToolObservedEventData.model_validate({**valid, **update})

    def test_only_verified_request_digest_mismatch_uses_specific_conflict(self):
        actor = Principal(TENANT, OWNER, frozenset({"workflow.read"}), frozenset())
        payload = fixtures.payload("synthetic-order", "50.00", 5, [fixtures.late_policy()])
        key = str(uuid4())
        case = self.store.create(actor, REVIEWER, payload, key, "a" * 64)
        self.assertEqual(self.store.create(actor, REVIEWER, payload, key, "a" * 64).id, case.id)
        with self.assertRaises(IdempotencyDigestConflict):
            self.store.create(actor, REVIEWER, payload, key, "b" * 64)

        with self.store.connect() as connection:
            connection.execute(
                "UPDATE order_resolution_requests SET request_digest = %s WHERE case_id = %s",
                ("b" * 64, case.id),
            )
        with self.assertRaises(Conflict) as failure:
            self.store.create(actor, REVIEWER, payload, key, "a" * 64)
        self.assertIs(type(failure.exception), Conflict)

    def test_missing_conflicting_case_is_not_a_digest_mismatch(self):
        actor = Principal(TENANT, OWNER, frozenset({"workflow.read"}), frozenset())
        with patch.object(self.store, "connect") as connect:
            connection = connect.return_value.__enter__.return_value
            connection.execute.return_value.fetchone.return_value = None
            with self.assertRaises(Conflict) as failure:
                self.store.create(actor, REVIEWER, {}, str(uuid4()), "a" * 64)
        self.assertIs(type(failure.exception), Conflict)

    def test_studio_view_v2_preserves_normal_reviewer_and_binding_checks(self):
        with self.client() as client:
            case_id, _ = self.pending(client)
            path = f"/api/studio/cases/{case_id}"
            reviewer = self.headers(self.reviewer_token)
            original_handle = self.store.get(case_id).request_id
            v1 = client.get(path, headers=reviewer)
            self.assertEqual(v1.status_code, 200, v1.text)
            self.assertEqual(v1.json()["schema_version"], "workflow-studio/1")
            self.assertEqual(
                v1.json()["decision_availability"], {"allowed": True, "reason": "eligible"}
            )
            explicit_v1 = client.get(path, headers=reviewer, params={"schema_version": 1})
            self.assertEqual(explicit_v1.json(), v1.json())
            v2 = client.get(path, headers=reviewer, params={"schema_version": 2})
            self.assertEqual(v2.status_code, 200, v2.text)
            self.assertEqual(v2.json()["schema_version"], "workflow-studio/2")
            self.assertEqual(
                v2.json()["decision_availability"],
                {
                    "allowed": True,
                    "reason": "eligible",
                    "allowed_decisions": ["approved", "rejected"],
                },
            )
            owner = client.get(
                path, headers=self.headers(self.owner_token), params={"schema_version": 2}
            )
            self.assertEqual(
                owner.json()["decision_availability"],
                {"allowed": False, "reason": "not_authorized", "allowed_decisions": []},
            )
            self.assertEqual(
                client.get(path, headers=reviewer, params={"schema_version": 3}).status_code,
                422,
            )

            with self.store.connect() as connection:
                connection.execute(
                    "UPDATE wf_cases SET request_id = %s WHERE id = %s",
                    (str(uuid4()), case_id),
                )
            changed = client.get(path, headers=reviewer, params={"schema_version": 2})
            self.assertEqual(
                changed.json()["decision_availability"],
                {"allowed": False, "reason": "binding_unavailable", "allowed_decisions": []},
            )
            with self.store.connect() as connection:
                connection.execute(
                    "UPDATE wf_cases SET request_id = %s WHERE id = %s",
                    (original_handle, case_id),
                )
                connection.execute(
                    """
                    UPDATE order_resolution_proposals
                    SET decision_expires_at = now() - interval '1 second' WHERE case_id = %s
                    """,
                    (case_id,),
                )
            expired = client.get(path, headers=reviewer, params={"schema_version": 2})
            self.assertEqual(
                expired.json()["decision_availability"],
                {"allowed": False, "reason": "proposal_expired", "allowed_decisions": []},
            )

    def test_paginated_authorized_allowlisted_history_and_legacy_coverage(self):
        with self.client() as client:
            case_id = self.case(client)
            batch = self.batch()
            failed = StepEvent.model_validate(
                {
                    **batch.events[1].model_dump(mode="json"),
                    "state": "failed",
                    "error_type": "private_error_canary",
                }
            )
            batch = batch.model_copy(update={"events": [batch.events[0], failed]})
            self.assertEqual(self.append(client, case_id, batch).status_code, 200)
            path = f"/api/studio/cases/{case_id}/events"
            self.assertEqual(client.get(path).status_code, 401)
            stranger = self.tokens.token(subject=STRANGER, scopes="workflow.read")
            self.assertEqual(client.get(path, headers=self.headers(stranger)).status_code, 403)
            self.assertEqual(
                client.get(path, headers=self.headers(self.reviewer_token)).status_code,
                200,
            )
            items = []
            after = None
            while True:
                page = self.page(client, case_id, limit=1, **({"after": after} if after else {}))
                self.assertEqual(page["schema_version"], "workflow-events/1")
                self.assertEqual(page["history_coverage"], "since_enabled")
                items.extend(page["items"])
                after = page["next_cursor"]
                if not page["has_more"]:
                    break
            self.assertGreaterEqual(len(items), 5)
            self.assertEqual(len({item["event_id"] for item in items}), len(items))
            self.assertEqual(
                [decode_event_cursor(case_id, item["cursor"]) for item in items],
                list(range(1, len(items) + 1)),
            )
            self.assertEqual(items[0]["type"], "case.created")
            self.assertTrue(any(item["type"] == "effect.status" for item in items))
            self.assertEqual(sum(item["type"] == "step.observed" for item in items), 2)
            public = json.dumps(items)
            for secret in (
                "private-order",
                "private_error_canary",
                "trace_id",
                "span_id",
                "destination_id",
                "checkpoint",
                "tool",
            ):
                self.assertNotIn(secret, public)
            empty = self.page(client, case_id, after=after)
            self.assertEqual(empty["items"], [])
            self.assertEqual(empty["next_cursor"], after)
            self.assertFalse(empty["has_more"])
            with self.store.connect() as connection:
                connection.execute(
                    """
                    UPDATE wf_cases SET created_at = (
                        SELECT enabled_at - interval '1 second'
                        FROM order_resolution_event_schema WHERE version = 1
                    ) WHERE id = %s
                    """,
                    (case_id,),
                )
            self.assertEqual(self.page(client, case_id)["history_coverage"], "legacy")

    def test_cursor_validation_is_case_scoped_and_never_skips_future_events(self):
        with self.client() as client:
            first = self.case(client)
            second = self.case(client)
            cursor = self.page(client, first)["items"][-1]["cursor"]
            path = f"/api/studio/cases/{second}/events"
            for after in (cursor, "bad!", f"we1.{second}.999999", f"we1.{second}.01"):
                response = client.get(
                    path,
                    headers=self.headers(self.owner_token),
                    params={"after": after},
                )
                self.assertEqual(response.status_code, 422, response.text)
            self.assertEqual(self.stream(client, second, after=cursor).status_code, 422)
            self.assertEqual(
                self.stream(client, second, after=f"we1.{second}.999999", header=False).status_code,
                422,
            )
            stranger = self.tokens.token(subject=STRANGER, scopes="workflow.read")
            self.assertEqual(
                self.stream(client, second, after="bad!", token=stranger).status_code, 403
            )

    def test_legacy_and_incomplete_coverage_remain_distinct(self):
        with self.client() as client:
            case_id = self.case(client)
            self.assertEqual(self.page(client, case_id)["step_completeness"], "incomplete")
            with self.store.connect() as connection:
                connection.execute(
                    """
                    UPDATE wf_cases SET created_at = LEAST(
                        (SELECT enabled_at FROM order_resolution_event_schema WHERE version = 1),
                        (SELECT enabled_at FROM order_resolution_observation_schema WHERE version = 1)
                    ) - interval '1 second' WHERE id = %s
                    """,
                    (case_id,),
                )
            legacy = self.page(client, case_id)
            self.assertEqual(legacy["history_coverage"], "legacy")
            self.assertEqual(legacy["step_completeness"], "legacy_lifecycle_only")
            marker = self.batch(capture_status="incomplete").model_copy(update={"events": []})
            self.assertEqual(self.append(client, case_id, marker).status_code, 200)
            incomplete = self.page(client, case_id)
            self.assertEqual(incomplete["history_coverage"], "legacy")
            self.assertEqual(incomplete["step_completeness"], "incomplete")

    def test_late_commit_is_visible_after_the_earlier_committed_cursor(self):
        with self.client() as client:
            case_id, _ = self.pending(client)
            proposal = self.store.get_current_proposal(str(case_id))
            request = EffectRequest.create(proposal, {"synthetic": True})
            batch = self.batch(when=datetime.now(timezone.utc) - timedelta(days=1))
            batch = batch.model_copy(
                update={"events": batch.events[:1], "capture_status": "recording"}
            )
            entered, release = threading.Event(), threading.Event()
            from app.order_resolution import studio_store

            original = studio_store.append_step

            def wait_before_position(connection, current_case, event):
                entered.set()
                if not release.wait(5):
                    raise TimeoutError("The observation transaction was not released.")
                original(connection, current_case, event)

            with patch.object(studio_store, "append_step", side_effect=wait_before_position):
                with ThreadPoolExecutor(max_workers=2) as executor:
                    slow = executor.submit(self.store.append_observations, case_id, batch)
                    try:
                        self.assertTrue(entered.wait(5))
                        fast = executor.submit(self.store.claim_effect, request)
                        fast.result(timeout=5)
                        visible = self.page(client, case_id)
                        cursor = visible["next_cursor"]
                        self.assertEqual(visible["items"][-1]["type"], "effect.status")
                        self.assertFalse(
                            any(item["type"] == "step.observed" for item in visible["items"])
                        )
                    finally:
                        release.set()
                    slow.result(timeout=5)
            late = self.page(client, case_id, after=cursor)
            self.assertEqual([item["type"] for item in late["items"]], ["step.observed"])
            self.assertLess(
                datetime.fromisoformat(late["items"][0]["data"]["observed_at"]),
                datetime.fromisoformat(visible["items"][-1]["recorded_at"]),
            )

    def test_case_writer_positions_cannot_overtake_a_late_commit(self):
        with self.client() as client:
            case_id, _ = self.pending(client)
            other, _ = self.pending(client)
            request = EffectRequest.create(
                self.store.get_current_proposal(str(case_id)), {"synthetic": True}
            )
            batch = self.batch().model_copy(update={"capture_status": "recording"})
            other_batch = self.batch()
            entered, release, contender = (
                threading.Event(),
                threading.Event(),
                threading.Event(),
            )
            from app.order_resolution import events

            original = events.append_event

            def wait_after_position(connection, current_case, source, event_type, data):
                if current_case == case_id and event_type == "effect.status":
                    contender.set()
                original(connection, current_case, source, event_type, data)
                if current_case == case_id and source == f"step:{batch.events[0].event_id}":
                    entered.set()
                    if not release.wait(5):
                        raise TimeoutError("The event transaction was not released.")

            with patch.object(events, "append_event", side_effect=wait_after_position):
                with ThreadPoolExecutor(max_workers=3) as executor:
                    first = executor.submit(self.store.append_observations, case_id, batch)
                    try:
                        self.assertTrue(entered.wait(5))
                        second = executor.submit(self.store.claim_effect, request)
                        self.assertTrue(contender.wait(5))
                        self.assertFalse(second.done())
                        other_write = executor.submit(
                            self.store.append_observations, other, other_batch
                        )
                        self.assertEqual(other_write.result(timeout=5), 2)
                        visible = self.page(client, case_id)
                        self.assertFalse(
                            any(item["type"] == "step.observed" for item in visible["items"])
                        )
                        cursor = visible["next_cursor"]
                    finally:
                        release.set()
                    self.assertEqual(first.result(timeout=5), 2)
                    second.result(timeout=5)
            committed = self.page(client, case_id, after=cursor)["items"]
            self.assertEqual(
                [item["type"] for item in committed],
                ["step.observed", "step.observed", "effect.status"],
            )
            self.assertEqual(
                [decode_event_cursor(case_id, item["cursor"]) for item in committed],
                list(
                    range(
                        decode_event_cursor(case_id, cursor) + 1,
                        decode_event_cursor(case_id, cursor) + 4,
                    )
                ),
            )

    def test_observation_retry_deduplicates_even_after_restart(self):
        with self.client() as client:
            case_id = self.case(client)
            batch = self.batch()
            with ThreadPoolExecutor(max_workers=4) as executor:
                self.assertEqual(
                    list(
                        executor.map(
                            lambda _: self.store.append_observations(case_id, batch),
                            range(4),
                        )
                    ),
                    [2, 2, 2, 2],
                )
            first = self.page(client, case_id)
            observed = [item for item in first["items"] if item["type"] == "step.observed"]
            self.assertEqual(len(observed), 2)
            restarted = OrderResolutionStore(self.settings.database_url)
            self.addCleanup(restarted.close)
            self.assertEqual(restarted.append_observations(case_id, batch), 2)
            actor = Principal(TENANT, OWNER, frozenset({"workflow.read"}), frozenset())
            after_restart, _, _ = restarted.list_workflow_events(actor, case_id, 0, 100)
            self.assertEqual(
                [item.event_id for item in after_restart],
                [UUID(i["event_id"]) for i in first["items"]],
            )
            self.assertEqual(
                [item.cursor for item in after_restart],
                [i["cursor"] for i in first["items"]],
            )

    def test_observation_waits_for_case_before_locking_hosted_binding(self):
        with self.client() as client:
            case_id = self.case(client)
            batch = self.batch()
            attempted, binding_locked = threading.Event(), threading.Event()
            original = psycopg.Connection.execute

            def execute(connection, query, *args, **kwargs):
                observation = threading.current_thread().name == "observation-append"
                if observation and isinstance(query, str) and "FOR KEY SHARE" in query:
                    attempted.set()
                result = original(connection, query, *args, **kwargs)
                if observation and isinstance(query, str) and "FOR SHARE OF b" in query:
                    binding_locked.set()
                    attempted.set()
                return result

            def append():
                threading.current_thread().name = "observation-append"
                return self.store.append_observations(case_id, batch)

            with self.store.connect() as blocker:
                blocker.execute("SELECT id FROM wf_cases WHERE id = %s FOR UPDATE", (case_id,))
                with patch.object(psycopg.Connection, "execute", new=execute):
                    with ThreadPoolExecutor(max_workers=1) as executor:
                        future = executor.submit(append)
                        try:
                            self.assertTrue(attempted.wait(5))
                            self.assertFalse(binding_locked.is_set())
                        finally:
                            blocker.commit()
                        self.assertEqual(future.result(timeout=5), 2)

    def test_observation_and_projection_roll_back_together_on_append_failure(self):
        with self.client() as client:
            case_id = self.case(client)
            batch = self.batch()
            before = self.page(client, case_id)["next_cursor"]
            self.reject_event("step.observed")
            with self.assertRaises(psycopg.Error):
                self.store.append_observations(case_id, batch)
            with self.store.connect() as connection:
                counts = connection.execute(
                    """
                    SELECT
                        (SELECT count(*) FROM order_resolution_observations WHERE case_id = %s)
                            AS events,
                        (SELECT count(*) FROM order_resolution_observation_batches WHERE case_id = %s)
                            AS batches
                    """,
                    (case_id, case_id),
                ).fetchone()
                self.assertEqual(counts, {"events": 0, "batches": 0})
                connection.execute("DROP TRIGGER reject_test_event ON order_resolution_events")
            self.assertEqual(self.store.append_observations(case_id, batch), 2)
            replay = self.page(client, case_id, after=before)["items"]
            self.assertEqual([item["type"] for item in replay], ["step.observed", "step.observed"])

    def test_versioned_executor_observations_replay_without_changing_legacy_views(self):
        with self.client() as client:
            case_id = self.case(client)
            before = self.page(client, case_id)["next_cursor"]
            original = self.batch()
            when = original.events[0].created_at
            policy_instance = uuid4()
            business_policy = [
                event.model_copy(
                    update={
                        "event_id": uuid4(),
                        "stage_instance_id": policy_instance,
                        "stage": "policy",
                    }
                )
                for event in original.events
            ]
            executors = []
            for stage in ("triage", "policy", "resolution", "hitl"):
                instance = uuid4()
                for state, offset in (("started", 0), ("succeeded", 1)):
                    executors.append(
                        ExecutorObservation(
                            event_id=uuid4(),
                            stage_instance_id=instance,
                            invocation_id=original.invocation_id,
                            phase=original.phase,
                            kind="executor",
                            stage=stage,
                            state=state,
                            created_at=when + timedelta(microseconds=offset),
                            trace_id="a" * 32,
                            span_id="b" * 16,
                        )
                    )
            batch = ObservationBatchV2(
                batch_id=original.batch_id,
                conversation_id=original.conversation_id,
                invocation_id=original.invocation_id,
                phase=original.phase,
                capture_status="complete",
                events=[*original.events, *business_policy, *executors],
            )
            response = self.append(client, case_id, batch)
            self.assertEqual(response.status_code, 200, response.text)
            self.assertEqual(self.append(client, case_id, batch).status_code, 200)

            old = self.page(client, case_id, after=before)
            self.assertEqual(old["schema_version"], "workflow-events/1")
            self.assertEqual([item["type"] for item in old["items"]], ["step.observed"] * 4)
            self.assertEqual(old["step_completeness"], "incomplete")
            steps = client.get(
                f"/api/studio/cases/{case_id}/steps", headers=self.headers(self.owner_token)
            )
            self.assertEqual(steps.status_code, 200, steps.text)
            self.assertEqual(steps.json()["completeness"], "incomplete")
            self.assertEqual(
                {item["stage"] for item in steps.json()["items"]}, {"authorization", "policy"}
            )

            new = self.page(client, case_id, after=before, schema_version=2)
            self.assertEqual(new["schema_version"], "workflow-events/2")
            self.assertEqual(new["step_completeness"], "complete")
            self.assertEqual(len(new["items"]), 12)
            self.assertTrue(
                all(item["schema_version"] == "workflow-event/2" for item in new["items"])
            )
            observed = [item for item in new["items"] if item["type"] == "executor.observed"]
            self.assertEqual(
                [(item["data"]["executor_id"], item["data"]["state"]) for item in observed],
                [
                    (stage, state)
                    for stage in ("triage", "policy", "resolution", "hitl")
                    for state in ("started", "succeeded")
                ],
            )
            policy = next(item for item in observed if item["data"]["executor_id"] == "policy")
            self.assertEqual(
                set(policy["data"]),
                {
                    "executor_id",
                    "phase",
                    "state",
                    "invocation_id",
                    "executor_instance_id",
                    "observed_at",
                    "provenance",
                },
            )
            self.assertEqual(policy["data"]["provenance"], "executor_callback")
            self.assertNotIn("trace_id", json.dumps(new))
            self.assertNotIn("span_id", json.dumps(new))

            received, cursor = [], before
            for _ in range(5):
                response = self.stream(client, case_id, after=cursor, schema_version=2)
                self.assertEqual(response.status_code, 200, response.text)
                frames = self.frames(response)
                received.extend(frames)
                if frames:
                    cursor = frames[-1]["cursor"]
                if len(received) == len(new["items"]):
                    break
            self.assertEqual(
                [item["event_id"] for item in received], [item["event_id"] for item in new["items"]]
            )

            self.assertEqual(self.append(client, case_id, self.batch()).status_code, 200)
            later = self.page(client, case_id, after=old["next_cursor"])
            self.assertEqual([item["type"] for item in later["items"]], ["step.observed"] * 2)
            newer = self.page(client, case_id, after=new["next_cursor"], schema_version=2)
            self.assertEqual([item["type"] for item in newer["items"]], ["step.observed"] * 2)

            invalid = batch.model_dump(mode="json")
            invalid["schema_version"] = "workflow-step-batch/1"
            response = client.post(
                f"/api/internal/hosted/v1/cases/{case_id}/observations",
                headers=self.headers(self.service_token),
                json=invalid,
            )
            self.assertEqual(response.status_code, 422)
            invalid["schema_version"] = "workflow-step-batch/2"
            invalid["events"][-1]["stage"] = "approval"
            response = client.post(
                f"/api/internal/hosted/v1/cases/{case_id}/observations",
                headers=self.headers(self.service_token),
                json=invalid,
            )
            self.assertEqual(response.status_code, 422)
            self.assertEqual(
                client.get(
                    f"/api/studio/cases/{case_id}/events",
                    headers=self.headers(self.owner_token),
                    params={"schema_version": 4},
                ).status_code,
                422,
            )
            self.assertEqual(self.stream(client, case_id, schema_version=4).status_code, 422)

    def test_executor_projection_failure_rolls_back_observation_batch(self):
        with self.client() as client:
            case_id = self.case(client)
            original = self.batch(capture_status="recording")
            source = original.events[0].model_dump(mode="json")
            executor = ExecutorObservation.model_validate(
                {**source, "kind": "executor", "stage": "triage"}
            )
            batch = ObservationBatchV2(
                batch_id=original.batch_id,
                conversation_id=original.conversation_id,
                invocation_id=original.invocation_id,
                phase=original.phase,
                capture_status="recording",
                events=[executor],
            )
            before = self.page(client, case_id, schema_version=2)["next_cursor"]
            self.reject_event("executor.observed")
            with self.assertRaises(psycopg.Error):
                self.store.append_observations(case_id, batch)
            with self.store.connect() as connection:
                counts = connection.execute(
                    """
                    SELECT
                        (SELECT count(*) FROM order_resolution_observations WHERE case_id = %s)
                            AS events,
                        (SELECT count(*) FROM order_resolution_observation_batches WHERE case_id = %s)
                            AS batches
                    """,
                    (case_id, case_id),
                ).fetchone()
                self.assertEqual(counts, {"events": 0, "batches": 0})
                connection.execute("DROP TRIGGER reject_test_event ON order_resolution_events")
            self.assertEqual(self.store.append_observations(case_id, batch), 1)
            replay = self.page(client, case_id, after=before, schema_version=2)["items"]
            self.assertEqual([item["type"] for item in replay], ["executor.observed"])
            self.assertEqual(replay[0]["data"]["executor_id"], "triage")

    def test_sse_reconnect_delivers_late_observations_once_and_keeps_old_stream(self):
        with self.client() as client:
            case_id = self.case(client)
            first = self.page(client, case_id, limit=1)
            stream = self.stream(client, case_id, after=first["next_cursor"])
            self.assertEqual(stream.status_code, 200, stream.text)
            self.assertEqual(stream.headers["cache-control"], "no-store")
            replayed = self.frames(stream)
            self.assertTrue(replayed)
            cursor = replayed[-1]["cursor"]
            batch = self.batch(when=datetime.now(timezone.utc) - timedelta(days=1))
            self.assertEqual(self.append(client, case_id, batch).status_code, 200)
            resumed = self.stream(client, case_id, after=cursor, header=False)
            new = self.frames(resumed)
            self.assertEqual([item["type"] for item in new], ["step.observed", "step.observed"])
            self.assertFalse(
                set(item["event_id"] for item in replayed) & set(item["event_id"] for item in new)
            )
            caught_up = self.stream(client, case_id, after=new[-1]["cursor"])
            self.assertEqual(self.frames(caught_up), [])
            self.assertIn(": heartbeat", caught_up.text)

    def test_stream_rechecks_token_and_case_access_before_each_event(self):
        with self.client() as client:
            case_id = self.case(client)
            calls = 0

            def revoke(request, token):
                nonlocal calls
                calls += 1
                if calls == 3:
                    with self.store.connect() as connection:
                        connection.execute(
                            "UPDATE wf_cases SET owner_id = %s, reviewer_id = %s WHERE id = %s",
                            (STRANGER, STRANGER, case_id),
                        )
                return self.identity.authenticate(token)

            response = self.stream(client, case_id, authenticate=revoke)
            self.assertEqual(response.status_code, 200)
            self.assertEqual(len(self.frames(response)), 1)
            self.assertIn("event: unavailable\ndata: {}", response.text)
            self.assertNotIn("private", response.text)
            self.assertEqual(self.page_denial(client, case_id), 403)

    def page_denial(self, client, case_id):
        return client.get(
            f"/api/studio/cases/{case_id}/events",
            headers=self.headers(self.owner_token),
        ).status_code

    def test_stream_expiry_and_transient_errors_do_not_leak_details(self):
        with self.client() as client:
            case_id = self.case(client)
            calls = 0

            def expire(request, token):
                nonlocal calls
                calls += 1
                if calls == 3:
                    raise AuthenticationFailed("private-token-canary")
                return self.identity.authenticate(token)

            response = self.stream(client, case_id, authenticate=expire)
            self.assertEqual(len(self.frames(response)), 1)
            self.assertIn("event: unavailable", response.text)
            self.assertNotIn("private-token-canary", response.text)
            with patch(
                "app.order_resolution.studio_store.StudioStore.next_workflow_event_for_stream",
                new=AsyncMock(side_effect=psycopg.OperationalError("private-database-canary")),
            ):
                response = self.stream(client, case_id)
            self.assertEqual(response.status_code, 503)
            self.assertNotIn("private-database-canary", response.text)

    def test_stream_retries_database_failure_from_last_delivered_cursor(self):
        with self.client() as client:
            case_id = self.case(client)
            from app.order_resolution.studio_store import StudioStore

            original = StudioStore.next_workflow_event_for_stream
            calls = 0

            async def fail_after_one(store, actor, current_case, position, schema_version):
                nonlocal calls
                calls += 1
                if calls == 3:
                    raise psycopg.OperationalError("private-stream-canary")
                return await original(store, actor, current_case, position, schema_version)

            with patch.object(StudioStore, "next_workflow_event_for_stream", new=fail_after_one):
                response = self.stream(client, case_id)
            received = self.frames(response)
            self.assertEqual(len(received), 1)
            self.assertIn("event: retry\ndata: {}", response.text)
            self.assertNotIn("private-stream-canary", response.text)
            resumed = self.frames(self.stream(client, case_id, after=received[-1]["cursor"]))
            self.assertTrue(resumed)
            self.assertNotIn(received[-1]["event_id"], {item["event_id"] for item in resumed})

    def test_stream_rejects_an_overridden_async_replay_store(self):
        with self.client() as client:
            case_id = self.case(client)
            self.store.next_workflow_event_for_stream = AsyncMock()
            try:
                self.assertEqual(self.stream(client, case_id).status_code, 503)
                self.store.next_workflow_event_for_stream.assert_not_awaited()
            finally:
                del self.store.next_workflow_event_for_stream

    def test_commit_resolution_is_atomic_authorized_and_idempotent(self):
        case_id, source = self.source_case()
        candidate = OrderResolutionRules().validate(source)
        with ThreadPoolExecutor(max_workers=4) as executor:
            results = list(
                executor.map(
                    lambda _: self.store.commit_resolution(case_id, candidate, hosted=False),
                    range(4),
                )
            )
        self.assertTrue(all(result.payload == candidate for result in results))
        modified = json.loads(json.dumps(candidate))
        modified["proposal"]["approval_required"] = False
        with self.assertRaises(Conflict):
            self.store.commit_resolution(case_id, modified, hosted=False)
        with self.store.connect() as connection:
            count = connection.execute(
                "SELECT count(*) AS n FROM order_resolution_proposals WHERE case_id = %s",
                (case_id,),
            ).fetchone()["n"]
        self.assertEqual(count, 1)

        hosted_id, hosted_source = self.source_case()
        hosted_candidate = OrderResolutionRules().validate(hosted_source)
        with self.assertRaises(AccessDenied):
            self.store.commit_resolution(
                hosted_id,
                hosted_candidate,
                hosted=True,
                conversation_id="wrong",
                channel=HOSTED_CHANNEL,
            )
        self.store.bind_hosted_principal(
            hosted_id,
            Principal(TENANT, OWNER, frozenset({"workflow.read"}), frozenset()),
            conversation_id="bound-conversation",
            principal_kind="owner",
        )
        with self.assertRaises(AccessDenied):
            self.store.commit_resolution(hosted_id, hosted_candidate, hosted=False)
        for _ in range(2):
            result = self.store.commit_resolution(
                hosted_id,
                hosted_candidate,
                hosted=True,
                conversation_id="bound-conversation",
                channel=HOSTED_CHANNEL,
            )
            self.assertEqual(result.payload, hosted_candidate)

    def test_summary_resolution_is_durable_and_rejects_changed_intent(self):
        rules = OrderResolutionRules()
        actor = Principal(
            TENANT,
            OWNER,
            frozenset({"workflow.read", "workflow.write", "workflow.approve"}),
            frozenset({"Workflow.User"}),
        )
        original = fixtures.payload("summary-source", "185.00", 5, [fixtures.late_policy()])
        for intent, pre_resolved, hosted, mode in (
            ("order_summary", False, False, "assigned_reviewer"),
            ("payment_summary", True, True, "assigned_reviewer"),
            ("order_summary", False, False, "app_users"),
            ("payment_summary", True, True, "app_users"),
        ):
            with self.subTest(intent=intent, pre_resolved=pre_resolved, hosted=hosted, mode=mode):
                source = rules.normalize_input({**original, "summary_intent": intent})
                candidate = {**rules.validate(source), "summary_intent": intent}
                self.store.approval_mode = mode
                try:
                    case = self.store.create(
                        actor,
                        None if mode == "app_users" else REVIEWER,
                        candidate if pre_resolved else source,
                        str(uuid4()),
                        "a" * 64,
                    )
                finally:
                    self.store.approval_mode = "assigned_reviewer"
                binding = {}
                if hosted:
                    self.store.bind_hosted_principal(
                        case.id,
                        actor,
                        conversation_id="summary-conversation",
                        principal_kind="owner",
                    )
                    binding = {
                        "conversation_id": "summary-conversation",
                        "channel": HOSTED_CHANNEL,
                    }
                for _ in range(2):
                    committed = self.store.commit_resolution(
                        case.id, candidate, hosted=hosted, **binding
                    )
                    self.assertEqual(committed.payload, candidate)
                    self.assertEqual(committed.approval_mode, mode)
                for invalid in (
                    {key: value for key, value in candidate.items() if key != "summary_intent"},
                    {**candidate, "summary_intent": "forged"},
                ):
                    with self.assertRaises(Conflict):
                        self.store.commit_resolution(case.id, invalid, hosted=hosted, **binding)
                with self.store.connect() as connection:
                    count = connection.execute(
                        "SELECT count(*) AS n FROM order_resolution_proposals WHERE case_id = %s",
                        (case.id,),
                    ).fetchone()["n"]
                self.assertEqual(count, 1)

    def test_failed_summary_resolution_retains_intent_for_idempotent_recovery(self):
        actor = Principal(TENANT, OWNER, frozenset({"workflow.read"}), frozenset())
        rules = OrderResolutionRules()
        source = rules.normalize_input(
            {
                **fixtures.payload("summary-failure", "185.00", 5, []),
                "summary_intent": "payment_summary",
            }
        )
        candidate = {**rules.validate(source), "summary_intent": "payment_summary"}
        case = self.store.create(actor, REVIEWER, source, str(uuid4()), "a" * 64)
        first = self.store.commit_resolution(case.id, candidate, hosted=False)
        self.assertEqual((first.status, first.payload), ("failed", candidate))
        self.assertEqual(self.store.commit_resolution(case.id, candidate, hosted=False), first)
        with self.store.connect() as connection:
            count = connection.execute(
                "SELECT count(*) AS n FROM wf_audit WHERE case_id = %s "
                "AND event = 'resolution_failed'",
                (case.id,),
            ).fetchone()["n"]
        self.assertEqual(count, 1)

    def test_decision_and_resolution_replay_acquire_locks_in_the_same_order(self):
        with self.client() as client:
            response = self.submit(
                client,
                fixtures.payload("lock-order", "185.00", 5, [fixtures.late_policy()]),
            )
            case_id = UUID(response["id"])
            proposal = self.store.get_current_proposal(str(case_id))
            decision = DecisionRecord(
                case_id=str(case_id),
                proposal_version=proposal.proposal_version,
                action=proposal.action,
                destination_id=proposal.destination_id,
                decision=Decision.APPROVED,
                actor_id=REVIEWER,
                tenant_id=TENANT,
                scope="workflow.approve",
                channel="api",
                decided_at=datetime.now(timezone.utc),
            )
            locked, release, decision_started, proposal_requested = (
                threading.Event(),
                threading.Event(),
                threading.Event(),
                threading.Event(),
            )
            original = psycopg.Connection.execute

            def execute(connection, query, *args, **kwargs):
                name = threading.current_thread().name
                if name == "decision-claim" and isinstance(query, str):
                    if "FROM wf_cases AS c" in query and "FOR UPDATE OF c" in query:
                        decision_started.set()
                    if "FROM order_resolution_proposals" in query and "FOR UPDATE" in query:
                        proposal_requested.set()
                result = original(connection, query, *args, **kwargs)
                if (
                    name == "resolution-replay"
                    and isinstance(query, str)
                    and "FOR UPDATE OF c" in query
                ):
                    locked.set()
                    if not release.wait(5):
                        raise TimeoutError("The resolution transaction was not released.")
                return result

            def resolve():
                threading.current_thread().name = "resolution-replay"
                return self.store.commit_resolution(case_id, response["payload"], hosted=False)

            def claim():
                threading.current_thread().name = "decision-claim"
                return self.store.claim_decision(decision)

            with patch.object(psycopg.Connection, "execute", new=execute):
                with ThreadPoolExecutor(max_workers=2) as executor:
                    replay = executor.submit(resolve)
                    try:
                        self.assertTrue(locked.wait(5))
                        claimed = executor.submit(claim)
                        self.assertTrue(decision_started.wait(5))
                        self.assertFalse(proposal_requested.is_set())
                    finally:
                        release.set()
                    self.assertEqual(replay.result(timeout=5).payload, response["payload"])
                    self.assertEqual(claimed.result(timeout=5), decision)
            self.assertEqual(self.store.get(case_id).status, "approved")

    def test_failure_projection_rolls_back_with_business_state_and_can_retry(self):
        case_id, source = self.source_case(evidence=[])
        candidate = OrderResolutionRules().validate(source)
        self.reject_event("case.status")
        with self.assertRaises(psycopg.Error):
            self.store.commit_resolution(case_id, candidate, hosted=False)
        before = self.store.get(case_id)
        self.assertEqual((before.status, before.payload), ("created", source))
        with self.store.connect() as connection:
            count = connection.execute(
                "SELECT count(*) AS n FROM wf_audit WHERE case_id = %s AND event = 'resolution_failed'",
                (case_id,),
            ).fetchone()["n"]
            self.assertEqual(count, 0)
            connection.execute("DROP TRIGGER reject_test_event ON order_resolution_events")
        result = self.store.commit_resolution(case_id, candidate, hosted=False)
        self.assertEqual(
            (result.status, result.failure_code), ("failed", "policy_evidence_missing")
        )
        self.assertEqual(self.store.commit_resolution(case_id, candidate, hosted=False), result)
        actor = Principal(TENANT, OWNER, frozenset({"workflow.read"}), frozenset())
        items, _, _ = self.store.list_workflow_events(actor, case_id, 0, 100)
        self.assertEqual([item.type for item in items], ["case.created", "case.status"])
        self.assertEqual(decode_event_cursor(case_id, items[-1].cursor), 2)

    def test_verified_effect_event_rolls_back_with_ledger(self):
        with self.client() as client:
            case_id, record = self.pending(client)
            request = EffectRequest.create(
                self.store.get_current_proposal(str(case_id)), {"synthetic": True}
            )
            self.store.claim_effect(request)
            self.reject_event("effect.status", "verified")
            with self.assertRaises(psycopg.Error):
                self.store.mark_effect_verified(request, request.digest)
            with self.store.connect() as connection:
                row = connection.execute(
                    "SELECT status, result_digest FROM order_resolution_effects WHERE case_id = %s",
                    (case_id,),
                ).fetchone()
                self.assertEqual(row, {"status": "claimed", "result_digest": None})
                connection.execute("DROP TRIGGER reject_test_event ON order_resolution_events")
            self.store.mark_effect_verified(request, request.digest)
            self.store.mark_effect_verified(request, request.digest)
            events = self.page(client, case_id)["items"]
            self.assertEqual(
                [event["data"]["status"] for event in events if event["type"] == "effect.status"],
                ["claimed", "verified"],
            )

    def test_decision_event_rolls_back_with_decision_and_status(self):
        with self.client() as client:
            case_id, record = self.pending(client)
            self.reject_event("decision.recorded")
            response = client.post(
                f"/api/cases/{case_id}/decision",
                headers=self.headers(self.reviewer_token),
                json=fixtures.OrderResolutionApiTests.decision_body(record, "approved"),
            )
            self.assertEqual(response.status_code, 500)
            self.assertNotIn("private-event-failure", response.text)
            self.assertEqual(self.store.get(case_id).status, "pending")
            with self.store.connect() as connection:
                counts = connection.execute(
                    """
                    SELECT
                        (SELECT count(*) FROM wf_decisions WHERE case_id = %s) AS workflow,
                        (SELECT count(*) FROM order_resolution_decisions WHERE case_id = %s)
                            AS proposal
                    """,
                    (case_id, case_id),
                ).fetchone()
                self.assertEqual(counts, {"workflow": 0, "proposal": 0})
                connection.execute("DROP TRIGGER reject_test_event ON order_resolution_events")
            response = client.post(
                f"/api/cases/{case_id}/decision",
                headers=self.headers(self.reviewer_token),
                json=fixtures.OrderResolutionApiTests.decision_body(record, "approved"),
            )
            self.assertEqual(response.status_code, 200, response.text)
            events = self.page(client, case_id)["items"]
            decisions = [event for event in events if event["type"] == "decision.recorded"]
            self.assertEqual(len(decisions), 1)
            self.assertEqual(decisions[0]["data"], {"decision": "approved"})

    def test_migration_is_idempotent_and_event_rows_are_immutable(self):
        with self.client() as client:
            case_id = self.case(client)
            before = self.page(client, case_id)
            upgrade(self.settings.database_url)
            self.assertEqual(self.page(client, case_id), before)
            with self.assertRaises(psycopg.errors.RaiseException):
                with self.store.connect() as connection:
                    connection.execute(
                        "DELETE FROM order_resolution_events WHERE case_id = %s",
                        (case_id,),
                    )

    def test_invalid_stored_event_fails_closed_without_exposing_body(self):
        with self.client() as client:
            case_id = self.case(client)
            with self.store.connect() as connection:
                head = connection.execute(
                    """
                    UPDATE order_resolution_event_heads SET last_position = last_position + 1
                    WHERE case_id = %s RETURNING last_position
                    """,
                    (case_id,),
                ).fetchone()
                connection.execute(
                    """
                    INSERT INTO order_resolution_events
                        (case_id, position, event_id, source_key, event_type, body)
                    VALUES (%s, %s, %s, 'test-corruption', 'case.status', %s)
                    """,
                    (
                        case_id,
                        head["last_position"],
                        uuid4(),
                        Jsonb({"private_canary": "secret"}),
                    ),
                )
            response = client.get(
                f"/api/studio/cases/{case_id}/events",
                headers=self.headers(self.owner_token),
            )
            self.assertEqual(response.status_code, 503)
            self.assertNotIn("private_canary", response.text)
            self.assertNotIn("secret", response.text)


class PocDeniedWorkflowEventTests(unittest.TestCase):
    setUpClass = classmethod(poc_fixtures.PocDatabaseBoundaryTests.setUpClass.__func__)
    execute_admin = staticmethod(poc_fixtures.PocDatabaseBoundaryTests.execute_admin)
    setUp = poc_fixtures.PocDatabaseBoundaryTests.setUp
    submit = poc_fixtures.PocDatabaseBoundaryTests.submit
    pending = poc_fixtures.PocDatabaseBoundaryTests.pending

    def test_same_user_without_grant_is_denied_audited_and_never_decided(self):
        from pathlib import Path

        from fastapi import FastAPI
        from fastapi.testclient import TestClient

        from app.api.errors import install_exception_handlers
        from app.api.routes import cases, studio
        from app.config import Settings
        from app.infrastructure.identity import EntraIdentity
        from tests.backend.test_security import API, TokenFixture

        case, command, conversation = self.pending(Decision.APPROVED)
        actor = poc_fixtures.ACTOR
        before, _, _ = self.store.list_workflow_events(actor, case.id, 0, 100, 2)
        cursor = before[-1].cursor

        async def resume(case_id, principal, decision_command):
            self.store.bind_hosted_resume_authority(
                case_id,
                principal,
                conversation_id=conversation,
                channel=HOSTED_CHANNEL,
                decision_command=decision_command,
            )

        self.host.resume = AsyncMock(side_effect=resume)
        tokens = TokenFixture()
        settings = Settings(
            poc_fixtures.TENANT,
            API,
            "postgresql://127.0.0.1/identity-only",
            Path.cwd(),
        )
        identity = EntraIdentity(settings, tokens.client())
        token = tokens.token(
            subject=poc_fixtures.OPERATOR,
            scopes="workflow.read workflow.write workflow.approve",
            roles=["Acceptance.Operator", "Workflow.Approver"],
            tid=poc_fixtures.TENANT,
            iss=f"https://login.microsoftonline.com/{poc_fixtures.TENANT}/v2.0",
        )
        app = FastAPI()
        app.state.identity = identity
        app.state.service = self.service
        install_exception_handlers(app)
        app.include_router(cases.router, prefix="/api")
        app.include_router(studio.router, prefix="/api")
        headers = {"Authorization": f"Bearer {token}"}
        body = {
            "decision": "approved",
            "proposal_version": command.proposal_version,
            "action": command.action,
            "destination_id": command.destination_id,
            "handle": command.handle,
            "channel": command.channel,
        }
        with psycopg.connect(self.admin_dsn) as owner:
            owner.execute(
                """
                CREATE FUNCTION reject_poc_denial_event() RETURNS trigger LANGUAGE plpgsql AS $$
                BEGIN
                    IF NEW.event_type = 'decision.denied' THEN
                        RAISE EXCEPTION 'synthetic event failure';
                    END IF;
                    RETURN NEW;
                END;
                $$
                """
            )
            owner.execute(
                """
                CREATE TRIGGER reject_poc_denial_event BEFORE INSERT ON order_resolution_events
                FOR EACH ROW EXECUTE FUNCTION reject_poc_denial_event()
                """
            )
        with TestClient(app, raise_server_exceptions=False) as client:
            path = f"/api/cases/{case.id}/decision"
            self.assertEqual(client.post(path, json=body).status_code, 401)
            self.assertEqual(client.post(path, headers=headers, json=body).status_code, 500)
            with psycopg.connect(self.admin_dsn) as owner:
                self.assertEqual(
                    owner.execute(
                        "SELECT count(*) FROM order_resolution_audit WHERE case_id = %s",
                        (case.id,),
                    ).fetchone()[0],
                    0,
                )
                owner.execute("DROP TRIGGER reject_poc_denial_event ON order_resolution_events")
                owner.execute("DROP FUNCTION reject_poc_denial_event()")
            denied = client.post(path, headers=headers, json=body)
            self.assertEqual(denied.status_code, 403, denied.text)
            events_path = f"/api/studio/cases/{case.id}/events"
            page = client.get(
                events_path,
                headers=headers,
                params={"after": cursor, "schema_version": 2},
            )
            self.assertEqual(page.status_code, 200, page.text)
            projected = page.json()["items"]
            self.assertEqual([item["type"] for item in projected], ["decision.denied"])
            self.assertEqual(
                projected[0]["data"],
                {"operation": "decision", "reason": "authorization_denied"},
            )
            self.assertNotIn(poc_fixtures.OPERATOR, json.dumps(projected))
            self.assertNotIn(command.handle, json.dumps(projected))
            legacy = client.get(events_path, headers=headers, params={"after": cursor})
            self.assertEqual(legacy.status_code, 200, legacy.text)
            self.assertEqual(legacy.json()["items"], [])
        self.assertEqual(self.store.get(case.id).status, "pending")
        with psycopg.connect(self.admin_dsn) as owner:
            audit = owner.execute(
                """
                SELECT event, actor_id, reason_code FROM order_resolution_audit WHERE case_id = %s
                """,
                (case.id,),
            ).fetchall()
            self.assertEqual(
                audit, [("decision_denied", poc_fixtures.OPERATOR, "authorization_denied")]
            )
            for table in (
                "ors_poc.grant_record",
                "ors_poc.decision_audit",
                "public.wf_decisions",
                "public.order_resolution_decisions",
                "public.order_resolution_effects",
                "public.order_resolution_actions",
            ):
                count = owner.execute(
                    sql.SQL("SELECT count(*) FROM {} WHERE case_id = %s").format(
                        sql.Identifier(*table.split("."))
                    ),
                    (case.id,),
                ).fetchone()[0]
                self.assertEqual(count, 0, table)
            self.assertEqual(
                owner.execute("SELECT count(*) FROM order_resolution_synthetic_effects").fetchone()[
                    0
                ],
                0,
            )
        restarted = OrderResolutionStore(self.runtime_dsn)
        self.addCleanup(restarted.close)
        replay, _, _ = restarted.list_workflow_events(
            actor, case.id, decode_event_cursor(case.id, cursor), 100, 2
        )
        self.assertEqual([str(item.event_id) for item in replay], [projected[0]["event_id"]])


class PocStudioViewTests(unittest.TestCase):
    setUpClass = classmethod(poc_fixtures.PocDatabaseBoundaryTests.setUpClass.__func__)
    execute_admin = staticmethod(poc_fixtures.PocDatabaseBoundaryTests.execute_admin)
    submit = poc_fixtures.PocDatabaseBoundaryTests.submit
    pending = poc_fixtures.PocDatabaseBoundaryTests.pending
    grant = poc_fixtures.PocDatabaseBoundaryTests.grant

    def setUp(self):
        from pathlib import Path

        from fastapi import FastAPI
        from fastapi.testclient import TestClient

        from app.api.errors import install_exception_handlers
        from app.api.routes import cases, studio
        from app.config import Settings
        from app.infrastructure.identity import EntraIdentity
        from tests.backend.test_security import API, TokenFixture

        poc_fixtures.PocDatabaseBoundaryTests.setUp(self)
        self.tokens = TokenFixture()
        settings = Settings(
            poc_fixtures.TENANT,
            API,
            "postgresql://127.0.0.1/identity-only",
            Path.cwd(),
        )
        app = FastAPI()
        app.state.identity = EntraIdentity(settings, self.tokens.client())
        app.state.service = self.service
        install_exception_handlers(app)
        app.include_router(cases.router, prefix="/api")
        app.include_router(studio.router, prefix="/api")
        self.client = TestClient(app, raise_server_exceptions=False)
        self.addCleanup(self.client.close)

    def headers(self, *, roles=None, scopes="workflow.read workflow.write workflow.approve"):
        token = self.tokens.token(
            subject=poc_fixtures.OPERATOR,
            scopes=scopes,
            roles=roles if roles is not None else ["Acceptance.Operator", "Workflow.Approver"],
            tid=poc_fixtures.TENANT,
            iss=f"https://login.microsoftonline.com/{poc_fixtures.TENANT}/v2.0",
        )
        return {"Authorization": f"Bearer {token}"}

    def availability(self, case_id, *, headers=None, version=2):
        response = self.client.get(
            f"/api/studio/cases/{case_id}",
            headers=headers or self.headers(),
            params={"schema_version": version},
        )
        self.assertEqual(response.status_code, 200, response.text)
        return response.json()

    def assert_no_decision_or_effect(self, case_id):
        with psycopg.connect(self.admin_dsn) as connection:
            for table in (
                "ors_poc.decision_audit",
                "public.wf_decisions",
                "public.order_resolution_decisions",
                "public.order_resolution_effects",
                "public.order_resolution_actions",
            ):
                count = connection.execute(
                    sql.SQL("SELECT count(*) FROM {} WHERE case_id = %s").format(
                        sql.Identifier(*table.split("."))
                    ),
                    (case_id,),
                ).fetchone()[0]
                self.assertEqual(count, 0, table)

    def test_exact_outcome_grants_are_read_only_and_v1_remains_unchanged(self):
        for outcome in (Decision.APPROVED, Decision.REJECTED):
            with self.subTest(outcome=outcome):
                case, command, conversation = self.pending(outcome)
                path = f"/api/studio/cases/{case.id}"
                v1 = self.client.get(path, headers=self.headers())
                self.assertEqual(v1.status_code, 200, v1.text)
                self.assertEqual(v1.json()["schema_version"], "workflow-studio/1")
                self.assertEqual(
                    v1.json()["decision_availability"],
                    {"allowed": False, "reason": "not_authorized"},
                )
                self.assertEqual(
                    self.availability(case.id)["decision_availability"],
                    {"allowed": False, "reason": "not_authorized", "allowed_decisions": []},
                )
                self.assertTrue(self.grant(case.id, command))
                v2 = self.availability(case.id)
                self.assertEqual(v2["schema_version"], "workflow-studio/2")
                self.assertEqual(
                    v2["decision_availability"],
                    {"allowed": True, "reason": "eligible", "allowed_decisions": [outcome.value]},
                )
                self.assertEqual(self.availability(case.id, version=1), v1.json())
                self.assertNotIn(command.handle, json.dumps(v2))
                self.assert_no_decision_or_effect(case.id)

                async def resume(case_id, principal, decision_command):
                    self.store.bind_hosted_resume_authority(
                        case_id,
                        principal,
                        conversation_id=conversation,
                        channel=HOSTED_CHANNEL,
                        decision_command=decision_command,
                    )

                self.host.resume = AsyncMock(side_effect=resume)
                other = Decision.REJECTED if outcome is Decision.APPROVED else Decision.APPROVED
                response = self.client.post(
                    f"/api/cases/{case.id}/decision",
                    headers=self.headers(),
                    json={
                        "decision": other.value,
                        "proposal_version": command.proposal_version,
                        "action": command.action,
                        "destination_id": command.destination_id,
                        "handle": command.handle,
                        "channel": command.channel,
                    },
                )
                self.assertEqual(response.status_code, 403, response.text)
                self.assert_no_decision_or_effect(case.id)

    def test_grant_expiry_roles_scopes_and_default_disabled_mode_fail_closed(self):
        case, command, _ = self.pending(Decision.APPROVED)
        self.assertTrue(self.grant(case.id, command))
        denied = {"allowed": False, "reason": "not_authorized", "allowed_decisions": []}
        for label, headers in (
            ("missing operator role", self.headers(roles=["Workflow.Approver"])),
            ("missing approver role", self.headers(roles=["Acceptance.Operator"])),
            ("missing write scope", self.headers(scopes="workflow.read workflow.approve")),
        ):
            with self.subTest(authorization=label):
                self.assertEqual(
                    self.availability(case.id, headers=headers)["decision_availability"], denied
                )
        path = f"/api/studio/cases/{case.id}"
        self.assertEqual(self.client.get(path, params={"schema_version": 2}).status_code, 401)
        stranger = self.tokens.token(
            subject=str(uuid4()),
            scopes="workflow.read workflow.write workflow.approve",
            roles=["Acceptance.Operator", "Workflow.Approver"],
            tid=poc_fixtures.TENANT,
            iss=f"https://login.microsoftonline.com/{poc_fixtures.TENANT}/v2.0",
        )
        self.assertEqual(
            self.client.get(
                path,
                headers={"Authorization": f"Bearer {stranger}"},
                params={"schema_version": 2},
            ).status_code,
            403,
        )
        self.store.poc_enabled = False
        self.assertEqual(self.availability(case.id)["decision_availability"], denied)
        self.store.poc_enabled = True
        self.service.hosted_mode = False
        self.assertEqual(self.availability(case.id)["decision_availability"], denied)
        self.service.hosted_mode = True
        with psycopg.connect(self.admin_dsn) as connection:
            connection.execute(
                "UPDATE ors_poc.grant_record SET expires_at = now() WHERE case_id = %s",
                (case.id,),
            )
        self.assertEqual(self.availability(case.id)["decision_availability"], denied)
        self.assert_no_decision_or_effect(case.id)

    def test_poc_grant_does_not_override_changed_case_binding(self):
        case, command, _ = self.pending(Decision.APPROVED)
        self.assertTrue(self.grant(case.id, command))
        with psycopg.connect(self.admin_dsn) as connection:
            connection.execute(
                "UPDATE wf_cases SET request_id = %s WHERE id = %s",
                (str(uuid4()), case.id),
            )
        self.assertEqual(
            self.availability(case.id)["decision_availability"],
            {"allowed": False, "reason": "binding_unavailable", "allowed_decisions": []},
        )
        self.assert_no_decision_or_effect(case.id)

    def test_grant_change_during_view_never_exposes_both_decisions(self):
        case, command, conversation = self.pending(Decision.APPROVED)
        self.assertTrue(self.grant(case.id, command))
        original = self.store.permits_poc_decision

        def change_grant(case_id, actor, decision, *, connection=None):
            permitted = original(case_id, actor, decision, connection=connection)
            if decision == "approved" and permitted:
                with psycopg.connect(self.admin_dsn) as owner:
                    owner.execute(
                        "UPDATE ors_poc.grant_record SET decision = 'rejected' WHERE case_id = %s",
                        (case_id,),
                    )
            return permitted

        with patch.object(self.store, "permits_poc_decision", side_effect=change_grant):
            self.assertEqual(
                self.availability(case.id)["decision_availability"]["allowed_decisions"],
                ["approved"],
            )

        async def resume(case_id, principal, decision_command):
            self.store.bind_hosted_resume_authority(
                case_id,
                principal,
                conversation_id=conversation,
                channel=HOSTED_CHANNEL,
                decision_command=decision_command,
            )

        self.host.resume = AsyncMock(side_effect=resume)
        response = self.client.post(
            f"/api/cases/{case.id}/decision",
            headers=self.headers(),
            json={
                "decision": "approved",
                "proposal_version": command.proposal_version,
                "action": command.action,
                "destination_id": command.destination_id,
                "handle": command.handle,
                "channel": command.channel,
            },
        )
        self.assertEqual(response.status_code, 403, response.text)
        self.assert_no_decision_or_effect(case.id)


if __name__ == "__main__":
    unittest.main()
