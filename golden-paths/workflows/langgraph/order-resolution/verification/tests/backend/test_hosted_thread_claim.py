import hashlib
import os
import time
import unittest
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from types import SimpleNamespace
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit
from uuid import UUID, uuid4
from unittest.mock import AsyncMock, Mock, patch

import jwt
import psycopg
from cryptography.hazmat.primitives.asymmetric import rsa
from fastapi.testclient import TestClient
from psycopg import sql

from app.composition import create_app
from app.config import HOSTED_SERVICE_APP_ROLE, Settings
from app.domain.errors import Conflict
from app.domain.models import Principal
from app.infrastructure.identity import EntraIdentity
from app.order_resolution.application import build_application
from app.order_resolution.approval_policy import DELEGATED_APPROVAL_PREFIX
from app.order_resolution.demo_data import get_order_summary
from app.order_resolution.durability import Decision, DecisionCommand
from app.order_resolution.migrations import upgrade
from app.order_resolution.persistence import HOSTED_CHANNEL, OrderResolutionStore
from app.order_resolution.rules import OrderResolutionRules
from app.order_resolution.seed_demo_data import CUSTOMER_ID, seed

TENANT = str(UUID(int=1))
API = str(UUID(int=2))
OWNER = str(UUID(int=3))
REVIEWER = str(UUID(int=4))
WORKLOAD = str(UUID(int=5))
ALICE = str(UUID(int=7))
BOB = str(UUID(int=8))
OTHER_TENANT = str(UUID(int=9))


@unittest.skipUnless(os.environ.get("LANGGRAPH_TEST_DATABASE_URL"), "isolated PostgreSQL required")
class HostedThreadClaimTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        source = os.environ["LANGGRAPH_TEST_DATABASE_URL"]
        schema = "langgraph_case_" + uuid4().hex

        def schema_statement(command):
            with psycopg.connect(source, autocommit=True) as connection:
                connection.execute(sql.SQL(command).format(sql.Identifier(schema)))

        schema_statement("CREATE SCHEMA {}")
        cls.addClassCleanup(schema_statement, "DROP SCHEMA {} CASCADE")
        parts = urlsplit(source)
        query = [*parse_qsl(parts.query), ("options", f"-csearch_path={schema}")]
        cls.dsn = urlunsplit(parts._replace(query=urlencode(query)))
        upgrade(cls.dsn)
        settings_query = [(key, value) for key, value in query if key != "sslmode"]
        cls.settings = Settings(
            TENANT,
            API,
            urlunsplit(parts._replace(query=urlencode(settings_query))),
            host_mode="hosted",
            hosted_workflow_endpoint="https://synthetic.example/responses?api-version=fixture",
            hosted_conversation_endpoint="https://synthetic.example/conversations?api-version=fixture",
            hosted_workflow_scope="https://ai.azure.com/.default",
            api_managed_identity_client_id=str(UUID(int=6)),
            hosted_service_principal_id=WORKLOAD,
            hosted_service_app_role=HOSTED_SERVICE_APP_ROLE,
            database_tls_mode="verify-full",
            database_tls_root_cert="system",
        )
        cls.key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
        cls.identity = EntraIdentity(
            cls.settings,
            SimpleNamespace(
                get_signing_key_from_jwt=lambda _: SimpleNamespace(key=cls.key.public_key())
            ),
        )

    def headers(self, subject=WORKLOAD, *, delegated=False, scopes=None, roles=None):
        now = int(time.time())
        claims = {
            "iss": f"https://login.microsoftonline.com/{TENANT}/v2.0",
            "aud": API,
            "tid": TENANT,
            "oid": subject,
            "sub": "synthetic",
            "ver": "2.0",
            "iat": now,
            "nbf": now,
            "exp": now + 300,
            "roles": [HOSTED_SERVICE_APP_ROLE] if roles is None else roles,
        }
        if delegated:
            claims["scp"] = scopes or "workflow.read workflow.approve"
        token = jwt.encode(claims, self.key, algorithm="RS256", headers={"kid": "synthetic"})
        return {"Authorization": f"Bearer {token}"}

    def setUp(self):
        self.store = OrderResolutionStore(self.dsn)
        self.addCleanup(self.store.close)
        self.client = TestClient(
            create_app(
                self.settings,
                build_application(),
                store=self.store,
                identity=self.identity,
                hosted_host=Mock(start=AsyncMock()),
            )
        )
        self.addCleanup(self.client.close)
        self.owner = Principal(TENANT, OWNER, frozenset({"workflow.read"}), frozenset())
        self.reviewer = Principal(
            TENANT,
            REVIEWER,
            frozenset({"workflow.read", "workflow.approve"}),
            frozenset({"Workflow.Approver"}),
        )

    @staticmethod
    def case_payload(order_id):
        return {
            "order": {
                "id": order_id,
                "amount": "185.00",
                "currency": "USD",
                "issue": "late_delivery",
                "delay_days": 5,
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

    def test_normal_submit_binds_existing_same_tenant_order_without_manual_mapping(
        self,
    ):
        with patch.dict(
            os.environ,
            {
                "ORDER_RESOLUTION_APPROVAL_MODE": "app_users",
                "ORDER_RESOLUTION_POC_SCOPE": "isolated-development",
                "ORDER_RESOLUTION_POC_SELF_DECISION": "false",
            },
        ):
            client = TestClient(
                create_app(
                    self.settings,
                    build_application(),
                    store=self.store,
                    identity=self.identity,
                    hosted_host=Mock(start=AsyncMock()),
                )
            )
        self.addCleanup(client.close)
        with self.store.connect() as connection:
            seed(connection, tenant_id=TENANT)
            seed(connection, tenant_id=OTHER_TENANT)
            foreign_order = "ORDER-FOREIGN-" + uuid4().hex
            connection.execute(
                """
                INSERT INTO order_demo_orders (tenant_id, order_id, customer_id, status)
                VALUES (%s, %s, %s, 'shipped')
                """,
                (OTHER_TENANT, foreign_order, CUSTOMER_ID),
            )
        headers = {
            **self.headers(
                OWNER,
                delegated=True,
                scopes="workflow.read workflow.write workflow.approve",
                roles=["Workflow.User"],
            ),
            "Idempotency-Key": "normal-" + uuid4().hex,
        }
        payload = self.case_payload("ORDER-HIGH")
        first = client.post("/api/cases", headers=headers, json={"payload": payload})
        self.assertEqual(first.status_code, 200, first.text)
        case_id = UUID(first.json()["id"])
        with self.store.connect() as connection:
            self.assertEqual(
                get_order_summary(
                    connection, tenant_id=TENANT, case_id=case_id, order_id="ORDER-HIGH"
                )["order_id"],
                "ORDER-HIGH",
            )
            self.assertEqual(
                connection.execute(
                    "SELECT count(*) AS total FROM order_demo_case_orders WHERE case_id = %s",
                    (case_id,),
                ).fetchone()["total"],
                1,
            )
        repeated = client.post("/api/cases", headers=headers, json={"payload": payload})
        self.assertEqual(repeated.status_code, 200, repeated.text)
        self.assertEqual(repeated.json()["id"], str(case_id))

        for order_id in ("ORDER-UNKNOWN-" + uuid4().hex, foreign_order):
            with self.subTest(order_id=order_id):
                headers["Idempotency-Key"] = "unlinked-" + uuid4().hex
                response = client.post(
                    "/api/cases",
                    headers=headers,
                    json={"payload": self.case_payload(order_id)},
                )
                self.assertEqual(response.status_code, 200, response.text)
                unlinked_id = UUID(response.json()["id"])
                with self.store.connect() as connection:
                    self.assertIsNone(
                        get_order_summary(
                            connection,
                            tenant_id=TENANT,
                            case_id=unlinked_id,
                            order_id=order_id,
                        )
                    )
                    self.assertIsNone(
                        connection.execute(
                            "SELECT 1 FROM order_demo_case_orders WHERE case_id = %s",
                            (unlinked_id,),
                        ).fetchone()
                    )
                if order_id != foreign_order:
                    with self.store.connect() as connection:
                        connection.execute(
                            """
                            INSERT INTO order_demo_orders
                                (tenant_id, order_id, customer_id, status)
                            VALUES (%s, %s, %s, 'shipped')
                            """,
                            (TENANT, order_id, CUSTOMER_ID),
                        )
                    retry = client.post(
                        "/api/cases",
                        headers=headers,
                        json={"payload": self.case_payload(order_id)},
                    )
                    self.assertEqual(retry.status_code, 200, retry.text)
                    self.assertEqual(retry.json()["id"], str(unlinked_id))
                    with self.store.connect() as connection:
                        self.assertIsNone(
                            connection.execute(
                                "SELECT 1 FROM order_demo_case_orders WHERE case_id = %s",
                                (unlinked_id,),
                            ).fetchone()
                        )
        with self.assertRaises(Conflict):
            self.store.create(
                self.owner,
                None,
                OrderResolutionRules().validate(self.case_payload(foreign_order)),
                "strict-" + uuid4().hex,
                hashlib.sha256(foreign_order.encode()).hexdigest(),
                demo_order_id=foreign_order,
            )

    def create_case(self, reviewer_id=REVIEWER):
        order_id = "ORDER-" + uuid4().hex
        value = OrderResolutionRules().validate(
            {
                "order": {
                    "id": order_id,
                    "amount": "185.00",
                    "currency": "USD",
                    "issue": "late_delivery",
                    "delay_days": 5,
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
        )
        case = self.store.create(
            self.owner,
            reviewer_id,
            value,
            order_id,
            hashlib.sha256(order_id.encode()).hexdigest(),
        )
        proposal = self.store.persist_proposal(case.id)
        self.assertTrue(proposal.approval_required)
        binding = {
            "platform_user_id": "start-caller",
            "platform_session_id": "start-session",
            "platform_call_id": "start-call",
            "conversation_id": "conversation-" + uuid4().hex,
            "channel": HOSTED_CHANNEL,
        }
        self.store.bind_hosted_principal(
            case.id,
            self.owner,
            conversation_id=binding["conversation_id"],
            principal_kind="owner",
        )
        path = f"/api/internal/hosted/v1/cases/{case.id}"
        response = self.post(path, "/bindings/start", binding)
        self.assertEqual(response.status_code, 200, response.text)
        return case, proposal, binding, path

    def post(self, path, operation, body, *, key=None, continuation=None):
        headers = self.headers()
        if key is not None:
            headers["Idempotency-Key"] = f"case:{path.rsplit('/', 1)[1]}:{key}"
        if continuation is not None:
            headers["X-Review-Continuation"] = continuation
        return self.client.post(path + operation, headers=headers, json=body)

    def test_api_thread_requires_workload_and_case_bound_start(self):
        case, _, binding, path = self.create_case()
        route = path + "/workflow/thread"
        response = self.client.post(route, json=binding, headers=self.headers(delegated=True))
        self.assertEqual(response.status_code, 401, response.text)
        response = self.post(path, "/workflow/thread", {**binding, "thread_id": str(uuid4())})
        self.assertEqual(response.status_code, 422, response.text)
        for field in ("conversation_id", "platform_user_id", "platform_session_id"):
            response = self.post(path, "/workflow/thread", {**binding, field: "foreign"})
            self.assertEqual(response.status_code, 403, response.text)
        first = self.post(path, "/workflow/thread", binding)
        second = self.post(path, "/workflow/thread", binding)
        self.assertEqual(first.status_code, 200, first.text)
        self.assertEqual(first.headers["cache-control"], "no-store")
        self.assertEqual(first.json(), second.json())
        self.assertNotEqual(UUID(first.json()["thread_id"]), case.id)
        self.assertEqual(self.client.get("/healthz").status_code, 204)
        self.assertEqual(self.client.get(f"/api/cases/{case.id}").status_code, 401)

    def test_decision_is_atomic_and_callbacks_bind_the_exact_invocation(self):
        for decision in Decision:
            with self.subTest(decision=decision):
                self.assert_review(decision)

    def test_app_user_without_supervisor_is_denied_before_intent_and_bob_can_bind(self):
        with patch.object(self.store, "approval_mode", "app_users"):
            case, proposal, binding, path = self.create_case(reviewer_id=None)
        self.assertEqual(self.store.get(case.id).approval_mode, "app_users")
        self.assertEqual(self.post(path, "/workflow/thread", binding).status_code, 200)
        handle = DELEGATED_APPROVAL_PREFIX + uuid4().hex
        prepared = self.post(
            path, "/approvals/prepare", {**binding, "request_id": handle}, key="prepare"
        )
        self.assertEqual(prepared.status_code, 200, prepared.text)
        current_proposal = self.store.get_current_proposal(str(case.id))
        self.assertEqual(
            current_proposal.decision_handle_digest,
            hashlib.sha256(handle.encode("utf-8")).hexdigest(),
        )
        self.assertGreater(
            current_proposal.decision_expires_at, datetime.now(timezone.utc)
        )
        command = DecisionCommand(
            case_id=str(case.id),
            proposal_version=proposal.proposal_version,
            action=proposal.action,
            destination_id=proposal.destination_id,
            handle=handle,
            decision=Decision.APPROVED,
            scope="workflow.approve",
            channel=HOSTED_CHANNEL,
        )

        async def bind_resume(case_id, request, decision_command):
            current_binding = self.store.load_hosted_binding(case_id)
            self.store.bind_hosted_resume_authority(
                case_id,
                request.principal,
                conversation_id=current_binding.conversation_id,
                channel=decision_command.channel,
                decision_command=decision_command,
            )

        host = SimpleNamespace(start=AsyncMock(), resume_review=bind_resume)
        with patch.dict(
            os.environ,
            {
                "ORDER_RESOLUTION_APPROVAL_MODE": "app_users",
                "ORDER_RESOLUTION_POC_SCOPE": "isolated-development",
                "ORDER_RESOLUTION_POC_SELF_DECISION": "false",
            },
        ):
            client = TestClient(
                create_app(
                    self.settings,
                    build_application(),
                    store=self.store,
                    identity=self.identity,
                    hosted_host=host,
                )
            )
        self.addCleanup(client.close)
        alice_headers = self.headers(
            ALICE,
            delegated=True,
            scopes="workflow.read workflow.write workflow.approve",
            roles=["Workflow.User", "Order.Support"],
        )
        denied = client.post(
            f"/api/cases/{case.id}/decision",
            headers=alice_headers,
            json={
                "decision": Decision.APPROVED.value,
                "proposal_version": proposal.proposal_version,
                "action": proposal.action,
                "destination_id": proposal.destination_id,
                "handle": handle,
                "channel": HOSTED_CHANNEL,
            },
        )
        self.assertEqual(denied.status_code, 403, denied.text)
        current = self.store.get(case.id)
        self.assertEqual(current.status, "pending")
        self.assertFalse(current.execution_complete)
        self.assertIsNone(self.store.get_decision(case.id))
        with self.store.connect() as connection:
            denials = connection.execute(
                """
                SELECT actor_id, reason_code FROM order_resolution_audit
                WHERE case_id = %s AND event = 'decision_denied'
                """,
                (case.id,),
            ).fetchall()
            self.assertEqual(len(denials), 1)
            self.assertEqual(
                (denials[0]["actor_id"], denials[0]["reason_code"]),
                (ALICE, "authorization_denied"),
            )
            self.assertEqual(
                connection.execute(
                    """
                    SELECT count(*) AS total
                    FROM order_resolution_hosted_decision_intents WHERE case_id = %s
                    """,
                    (case.id,),
                ).fetchone()["total"],
                0,
            )
            for query in (
                "SELECT count(*) AS total FROM order_resolution_decisions WHERE case_id = %s",
                "SELECT count(*) AS total FROM order_resolution_actions WHERE case_id = %s",
                "SELECT count(*) AS total FROM order_resolution_effects WHERE case_id = %s",
            ):
                total = connection.execute(
                    query,
                    (case.id,),
                ).fetchone()["total"]
                self.assertEqual(total, 0)

        bob = Principal(
            TENANT,
            BOB,
            frozenset({"workflow.read", "workflow.write", "workflow.approve"}),
            frozenset({"Workflow.User", "Order.Support", "Order.Supervisor"}),
        )
        current_binding = self.store.load_hosted_binding(case.id)
        self.store.bind_hosted_resume_authority(
            case.id,
            bob,
            conversation_id=current_binding.conversation_id,
            channel=HOSTED_CHANNEL,
            decision_command=command,
        )
        with self.store.connect() as connection:
            intent = connection.execute(
                """
                SELECT actor_id FROM order_resolution_hosted_decision_intents
                WHERE case_id = %s
                """,
                (case.id,),
            ).fetchone()
        self.assertEqual(intent["actor_id"], BOB)
        self.assertEqual(self.store.get(case.id).status, "pending")
        self.assertIsNone(self.store.get_decision(case.id))

    def prepare_review(self, decision):
        case, proposal, binding, path = self.create_case()
        thread_response = self.post(path, "/workflow/thread", binding)
        self.assertEqual(thread_response.status_code, 200, thread_response.text)
        handle = DELEGATED_APPROVAL_PREFIX + uuid4().hex
        prepared = self.post(
            path, "/approvals/prepare", {**binding, "request_id": handle}, key="prepare"
        )
        self.assertEqual(prepared.status_code, 200, prepared.text)
        command = DecisionCommand(
            case_id=str(case.id),
            proposal_version=proposal.proposal_version,
            action=proposal.action,
            destination_id=proposal.destination_id,
            handle=handle,
            decision=decision,
            scope="workflow.approve",
            channel=HOSTED_CHANNEL,
        )
        body = {
            **binding,
            "platform_user_id": "fresh-reviewer",
            "platform_session_id": "review-session",
            "platform_call_id": "review-call",
            "proposal_version": proposal.proposal_version,
            "action": proposal.action,
            "destination_id": proposal.destination_id,
            "handle": handle,
            "decision": decision.value,
        }
        denied = self.post(path, "/review/claim", body)
        self.assertEqual(denied.status_code, 403, denied.text)
        self.store.bind_hosted_resume_authority(
            case.id,
            self.reviewer,
            conversation_id=binding["conversation_id"],
            channel=HOSTED_CHANNEL,
            decision_command=command,
        )
        wrong = self.post(path, "/review/claim", {**body, "destination_id": "foreign"})
        self.assertEqual(wrong.status_code, 403, wrong.text)
        self.assertIsNone(self.store.get_decision(case.id))
        with ThreadPoolExecutor(max_workers=2) as workers:
            results = list(workers.map(lambda _: self.post(path, "/review/claim", body), range(2)))
        self.assertEqual(
            sorted(r.status_code for r in results),
            [200, 403],
            [r.text for r in results],
        )
        winner = next(r for r in results if r.status_code == 200)
        self.assertEqual(winner.json()["thread_id"], thread_response.json()["thread_id"])
        self.assertEqual(self.store.get_decision(case.id).actor_id, REVIEWER)
        return case, path, body, winner.json()

    def assert_review(self, decision):
        case, path, body, claim = self.prepare_review(decision)
        token = claim["continuation_id"]
        foreign_call = self.post(
            path,
            "/review/effect",
            {**body, "platform_call_id": "other"},
            key="review-effect",
            continuation=token,
        )
        self.assertEqual(foreign_call.status_code, 403, foreign_call.text)
        for operation, key in (
            ("/review/effect", "review-effect"),
            ("/review/finish", "finish"),
        ):
            for _ in range(2):
                response = self.post(path, operation, body, key=key, continuation=token)
                self.assertEqual(response.status_code, 200, response.text)
        self.assertTrue(self.store.get(case.id).execution_complete)
        with self.store.connect() as connection:
            count = connection.execute(
                "SELECT count(*) AS total FROM order_resolution_actions WHERE case_id = %s",
                (case.id,),
            ).fetchone()["total"]
        self.assertEqual(count, int(decision == Decision.APPROVED))

    def test_recovery_rotates_continuation_and_fences_old_effect(self):
        case, path, body, claim = self.prepare_review(Decision.APPROVED)
        listing = "/api/internal/hosted/v1/review/recovery"
        self.assertEqual(self.client.get(listing).status_code, 401)
        self.assertEqual(
            self.client.get(listing, headers=self.headers(delegated=True)).status_code,
            401,
        )
        self.assertEqual(
            self.client.get(
                path + "/review/recover", headers=self.headers(subject=OWNER)
            ).status_code,
            401,
        )
        page = self.client.get(listing, params={"limit": 100}, headers=self.headers())
        self.assertIn(str(case.id), page.json()["case_ids"])
        self.assertEqual(page.headers["cache-control"], "no-store")
        initial = self.client.get(path + "/review/recover", headers=self.headers())
        self.assertEqual(initial.status_code, 200, initial.text)
        attempt = str(uuid4())
        recovery_request = {
            "expected_continuation_id": initial.json()["continuation_id"],
            "attempt_id": attempt,
        }
        recovered = self.post(path, "/review/recover", recovery_request)
        self.assertEqual(recovered.status_code, 200, recovered.text)
        self.assertEqual(recovered.headers["cache-control"], "no-store")
        self.assertEqual(recovered.json()["command"], body)
        self.assertEqual(recovered.json()["thread_id"], claim["thread_id"])
        self.assertEqual(recovered.json()["attempt_id"], attempt)
        self.assertEqual(
            self.client.get(path + "/review/recover", headers=self.headers()).json(),
            recovered.json(),
        )
        self.assertEqual(self.post(path, "/review/recover", recovery_request).status_code, 409)
        token = recovered.json()["continuation_id"]
        self.assertNotEqual(token, claim["continuation_id"])
        stale = self.post(
            path,
            "/review/effect",
            body,
            key="review-effect",
            continuation=claim["continuation_id"],
        )
        self.assertEqual(stale.status_code, 403, stale.text)
        self.assertEqual(
            self.post(path, "/review/finish", body, key="finish", continuation=token).status_code,
            403,
        )
        effect = self.post(path, "/review/effect", body, key="review-effect", continuation=token)
        self.assertEqual(effect.status_code, 200, effect.text)
        self.assertEqual(
            self.client.get(path + "/review/recover", headers=self.headers()).status_code,
            409,
        )
        finished = self.post(path, "/review/finish", body, key="finish", continuation=token)
        self.assertEqual(finished.status_code, 200, finished.text)
        self.assertTrue(self.store.get(case.id).execution_complete)

    def test_only_one_concurrent_recovery_rotation_wins(self):
        _, path, _, claim = self.prepare_review(Decision.APPROVED)
        requests = [
            {
                "expected_continuation_id": claim["continuation_id"],
                "attempt_id": str(uuid4()),
            }
            for _ in range(2)
        ]
        with ThreadPoolExecutor(max_workers=2) as workers:
            results = list(
                workers.map(lambda body: self.post(path, "/review/recover", body), requests)
            )
        self.assertEqual(sorted(r.status_code for r in results), [200, 409])
        winner = next(r.json() for r in results if r.status_code == 200)
        observed = self.client.get(path + "/review/recover", headers=self.headers())
        self.assertEqual(observed.json(), winner)

    def test_existing_effect_blocks_pre_effect_recovery(self):
        case, path, body, claim = self.prepare_review(Decision.APPROVED)
        with self.store.connect() as connection:
            connection.execute(
                """
                INSERT INTO order_resolution_effects
                    (case_id, proposal_version, action, destination_id, effect_key,
                     request_digest, request_body, status)
                VALUES (%s, %s, %s, %s, %s, %s, %s, 'unknown')
                """,
                (
                    case.id,
                    body["proposal_version"],
                    body["action"],
                    body["destination_id"],
                    f"synthetic:{case.id}",
                    "0" * 64,
                    b"synthetic",
                ),
            )
        attempt = {
            "expected_continuation_id": claim["continuation_id"],
            "attempt_id": str(uuid4()),
        }
        self.assertEqual(self.post(path, "/review/recover", attempt).status_code, 409)

    def test_effect_and_recovery_race_has_one_authorized_winner(self):
        _, path, body, claim = self.prepare_review(Decision.APPROVED)
        with ThreadPoolExecutor(max_workers=2) as workers:
            effect = workers.submit(
                self.post,
                path,
                "/review/effect",
                body,
                key="review-effect",
                continuation=claim["continuation_id"],
            )
            recovery = workers.submit(
                self.post,
                path,
                "/review/recover",
                {
                    "expected_continuation_id": claim["continuation_id"],
                    "attempt_id": str(uuid4()),
                },
            )
            effect, recovery = effect.result(), recovery.result()
        self.assertIn(
            (effect.status_code, recovery.status_code),
            ((200, 409), (403, 200)),
            (effect.text, recovery.text),
        )
