import contextlib
import importlib.util
import io
import json
import sys
import unittest
from pathlib import Path
from unittest.mock import Mock, patch
from urllib.parse import parse_qs, unquote, urlsplit
from uuid import UUID


SCRIPT = Path(__file__).resolve().parents[3] / "deployment" / "identity" / "reconcile_reviewer.py"
SPEC = importlib.util.spec_from_file_location("demo_identity_reconciler", SCRIPT)
reconciler = importlib.util.module_from_spec(SPEC)
sys.modules[SPEC.name] = reconciler
SPEC.loader.exec_module(reconciler)

TENANT = "10000000-0000-4000-8000-000000000001"
API = "20000000-0000-4000-8000-000000000002"
SERVICE = "30000000-0000-4000-8000-000000000003"
ALICE = "40000000-0000-4000-8000-000000000004"
ROLE_IDS = {
    "Workflow.User": "50000000-0000-4000-8000-000000000005",
    "Order.Support": "60000000-0000-4000-8000-000000000006",
    "Order.Supervisor": "70000000-0000-4000-8000-000000000007",
}


class FakeGraph:
    def __init__(self):
        self.users = {}
        self.grants = {}
        self.writes = []
        self.lost_user = False
        self.reject_user = False
        self.lost_assignment = False
        self.lost_delete = False
        self.lost_disable = False
        self.stale_assignments = False
        self.service = {
            "id": SERVICE,
            "appId": API,
            "appOwnerOrganizationId": TENANT,
            "accountEnabled": True,
            "servicePrincipalType": "Application",
            "appRoles": [
                {
                    "value": role,
                    "id": identifier,
                    "isEnabled": True,
                    "allowedMemberTypes": ["User"],
                }
                for role, identifier in ROLE_IDS.items()
            ],
        }

    def collection(self, path):
        if path.startswith("/organization"):
            return [
                {
                    "id": TENANT,
                    "verifiedDomains": [{"name": "example.invalid", "type": "Managed"}],
                }
            ]
        if path.startswith("/users?"):
            return list(self.users.values())
        if "/appRoleAssignments?" in path:
            if self.stale_assignments:
                return []
            query = parse_qs(urlsplit(path).query)
            resource_filter = query.get("$filter", [""])[0]
            return [
                grant
                for grant in self.grants.get(path.split("/")[2], [])
                if resource_filter == f"resourceId eq {grant['resourceId']}"
            ]
        raise AssertionError(path)

    def get(self, path):
        if path.startswith(f"/servicePrincipals/{SERVICE}/appRoleAssignedTo/"):
            receipt = urlsplit(path).path.rsplit("/", 1)[1]
            for grants in self.grants.values():
                for grant in grants:
                    if grant["id"] == receipt:
                        return dict(grant)
            raise reconciler.GraphError("not found", 404)
        if path.startswith("/applications("):
            return {"appId": API, "signInAudience": "AzureADMyOrg"}
        if path.startswith("/servicePrincipals("):
            return self.service
        if path.startswith("/users/"):
            upn = unquote(path.split("/")[2].split("?")[0])
            if upn in self.users:
                return self.users[upn]
            raise reconciler.GraphError("not found", 404)
        raise AssertionError(path)

    def post(self, path, body):
        self.writes.append((path, body))
        if path == "/users":
            if self.reject_user:
                self.reject_user = False
                raise reconciler.GraphError("bad request", 400)
            identifier = str(UUID(int=100 + len(self.users)))
            self.users[body["userPrincipalName"]] = {
                "id": identifier,
                "userPrincipalName": body["userPrincipalName"],
                "displayName": body["displayName"],
                "accountEnabled": body["accountEnabled"],
                "userType": "Member",
                "onPremisesSyncEnabled": None,
            }
            if self.lost_user:
                self.lost_user = False
                raise reconciler.GraphError("unknown outcome")
            return {"id": identifier}
        if path == f"/servicePrincipals/{SERVICE}/appRoleAssignedTo":
            grant = {
                "id": f"receipt_{sum(map(len, self.grants.values()))}",
                "principalId": body["principalId"],
                "principalType": "User",
                "resourceId": body["resourceId"],
                "appRoleId": body["appRoleId"],
            }
            self.grants.setdefault(body["principalId"], []).append(grant)
            if self.lost_assignment:
                self.lost_assignment = False
                raise reconciler.GraphError("unknown outcome")
            return grant
        raise AssertionError(path)

    def delete_demo_assignment(self, service, receipt):
        self.writes.append(("delete", receipt))
        for grants in self.grants.values():
            grants[:] = [item for item in grants if item["id"] != receipt]
        if self.lost_delete:
            self.lost_delete = False
            raise reconciler.GraphError("unknown outcome")

    def disable_demo_user(self, identifier):
        self.writes.append(("disable", identifier))
        for user in self.users.values():
            if user["id"] == identifier:
                user["accountEnabled"] = False
        if self.lost_disable:
            self.lost_disable = False
            raise reconciler.GraphError("unknown outcome")


def memory_journal():
    journal = object.__new__(reconciler.DemoJournal)
    journal.target_hash = "synthetic"
    journal.data = {
        "schema_version": "demo-1",
        "target_hash": journal.target_hash,
        "users": {},
        "assignments": {},
    }
    journal._save = Mock()
    return journal


class DemoIdentityTests(unittest.TestCase):
    def inspect(self, graph, adoptions=None):
        return reconciler.inspect_demo(
            graph, TENANT, API, SERVICE, "example.invalid", "demo-env", adoptions
        )

    def apply(self, graph, journal, adoptions=None):
        return reconciler.demo_apply(
            graph,
            journal,
            TENANT,
            API,
            SERVICE,
            "example.invalid",
            "demo-env",
            adoptions or {},
            lambda alias: "synthetic-secret-never-print",
        )

    def cleanup(self, graph, journal, aliases, apply=False):
        return reconciler.demo_cleanup(
            graph,
            journal,
            TENANT,
            API,
            SERVICE,
            "example.invalid",
            "demo-env",
            aliases,
            apply=apply,
        )

    def test_offline_plan_and_mutation_guards_are_network_free(self):
        with patch.object(
            reconciler, "graph_client", side_effect=AssertionError("network")
        ):
            with contextlib.redirect_stdout(io.StringIO()) as output:
                self.assertEqual(reconciler.main(["demo"]), 0)
            plan = json.loads(output.getvalue())
            self.assertEqual(
                [u["alias"] for u in plan["users"]], list(reconciler.DEMO_MATRIX)
            )
            self.assertEqual(plan["users"][-1]["roles"], [])
            self.assertFalse(plan["users"][-1]["account_enabled"])
            with contextlib.redirect_stderr(io.StringIO()):
                self.assertEqual(reconciler.main(["demo", "--apply"]), 1)
                self.assertEqual(reconciler.main(["demo", "--cleanup"]), 1)
                self.assertEqual(
                    reconciler.main(["demo", "--discard-generated-passwords"]), 1
                )
                self.assertEqual(
                    reconciler.main(
                        ["demo", "--inspect", "--discard-generated-passwords"]
                    ),
                    1,
                )
                self.assertEqual(
                    reconciler.main(
                        [
                            "demo",
                            "--apply",
                            "--cleanup",
                            "--discard-generated-passwords",
                        ]
                    ),
                    1,
                )

    def test_apply_rerun_is_noop_no_password_reset_and_dana_disabled(self):
        graph, journal = FakeGraph(), memory_journal()
        self.apply(graph, journal)
        self.assertEqual(len(graph.users), 4)
        self.assertEqual(sum(map(len, graph.grants.values())), 5)
        dana = graph.users["demo-env-dana@example.invalid"]
        self.assertFalse(dana["accountEnabled"])
        self.assertNotIn(dana["id"], graph.grants)
        for path, body in graph.writes:
            if path == "/users":
                self.assertTrue(
                    body["passwordProfile"]["forceChangePasswordNextSignIn"]
                )
        self.assertNotIn("synthetic-secret", json.dumps(journal.data))
        prior = len(graph.writes)
        self.apply(graph, journal)
        self.assertEqual(len(graph.writes), prior)

    def test_generic_apply_cleanup_preserves_shared_accounts_and_other_api_grants(self):
        graph, journal = FakeGraph(), memory_journal()

        def apply():
            return reconciler.demo_apply(
                graph,
                journal,
                TENANT,
                API,
                SERVICE,
                "example.invalid",
                "",
                {},
                lambda alias: "synthetic-generated-secret",
            )

        apply()
        creates = [body for path, body in graph.writes if path == "/users"]
        self.assertEqual(
            [
                (body["userPrincipalName"], body["displayName"], body["mailNickname"])
                for body in creates
            ],
            [
                (f"{alias}@example.invalid", alias.title(), alias)
                for alias in ("alice", "bob", "charlie", "dana")
            ],
        )
        self.assertFalse(graph.users["dana@example.invalid"]["accountEnabled"])
        self.assertEqual(sum(map(len, graph.grants.values())), 5)
        writes = len(graph.writes)
        apply()
        self.assertEqual(writes, len(graph.writes))
        alice = graph.users["alice@example.invalid"]
        other = {
            "id": "other_api_receipt",
            "principalId": alice["id"],
            "principalType": "User",
            "resourceId": TENANT,
            "appRoleId": ROLE_IDS["Workflow.User"],
        }
        graph.grants[alice["id"]].append(other)
        plan = reconciler.demo_cleanup(
            graph,
            journal,
            TENANT,
            API,
            SERVICE,
            "example.invalid",
            "",
            ["alice"],
            apply=False,
        )
        self.assertEqual(len(plan), 2)
        self.assertTrue(
            all(action["action"] == "remove owned assignment" for action in plan)
        )
        reconciler.demo_cleanup(
            graph,
            journal,
            TENANT,
            API,
            SERVICE,
            "example.invalid",
            "",
            ["alice"],
            apply=True,
        )
        self.assertEqual(graph.grants[alice["id"]], [other])
        self.assertTrue(alice["accountEnabled"])
        self.assertFalse(any(path == "disable" for path, _ in graph.writes))

    def test_generic_collision_requires_adoption_and_matching_display_name(self):
        graph, journal = FakeGraph(), memory_journal()
        graph.users["alice@example.invalid"] = {
            "id": ALICE,
            "userPrincipalName": "alice@example.invalid",
            "displayName": "Alice",
            "accountEnabled": True,
            "userType": "Member",
            "onPremisesSyncEnabled": None,
        }

        def apply(adoptions):
            return reconciler.demo_apply(
                graph,
                journal,
                TENANT,
                API,
                SERVICE,
                "example.invalid",
                "",
                adoptions,
                lambda alias: "synthetic-secret",
            )

        with self.assertRaisesRegex(reconciler.ReviewerError, "explicit adoption"):
            apply({})
        with self.assertRaisesRegex(reconciler.ReviewerError, "explicit adoption"):
            apply({"alice": TENANT})
        graph.users["alice@example.invalid"]["displayName"] = "Not Alice"
        with self.assertRaisesRegex(reconciler.ReviewerError, "account properties"):
            apply({"alice": ALICE})
        self.assertEqual(graph.writes, [])
        graph.users["alice@example.invalid"]["displayName"] = "Alice"
        other = {
            "id": "external_receipt",
            "principalId": ALICE,
            "principalType": "User",
            "resourceId": TENANT,
            "appRoleId": ROLE_IDS["Order.Supervisor"],
        }
        graph.grants[ALICE] = [other]
        apply({"alice": ALICE})
        self.assertEqual(journal.data["users"]["alice"]["status"], "adopted")
        self.assertIn(other, graph.grants[ALICE])

    def test_generic_lost_ack_requires_explicit_adoption_without_recreation(self):
        graph, journal = FakeGraph(), memory_journal()
        graph.lost_user = True

        def apply(adoptions):
            return reconciler.demo_apply(
                graph,
                journal,
                TENANT,
                API,
                SERVICE,
                "example.invalid",
                "",
                adoptions,
                lambda alias: "synthetic-secret",
            )

        with self.assertRaises(reconciler.GraphError):
            apply({})
        alice = graph.users["alice@example.invalid"]
        with self.assertRaisesRegex(reconciler.ReviewerError, "explicit adoption"):
            apply({})
        apply({"alice": alice["id"]})
        self.assertEqual(journal.data["users"]["alice"]["status"], "adopted")
        self.assertEqual(
            sum(
                path == "/users"
                and body["userPrincipalName"] == "alice@example.invalid"
                for path, body in graph.writes
            ),
            1,
        )

    def test_generic_and_prefixed_journal_bindings_are_distinct(self):
        path = Path("/private/nonexistent-demo-journal.json")
        prefixed = reconciler.DemoJournal(
            path, TENANT, API, SERVICE, "example.invalid", "demo-env"
        )
        generic = reconciler.DemoJournal(
            path, TENANT, API, SERVICE, "example.invalid", ""
        )
        self.assertEqual(
            prefixed.target_hash,
            reconciler.fingerprint(
                "demo-1", TENANT, API, SERVICE, "example.invalid", "demo-env"
            ),
        )
        self.assertNotEqual(prefixed.target_hash, generic.target_hash)
        generic.data = prefixed._initial_data()
        with self.assertRaisesRegex(reconciler.ReviewerError, "does not match"):
            generic._validate()
        prefixed.data = generic._initial_data()
        with self.assertRaisesRegex(reconciler.ReviewerError, "does not match"):
            prefixed._validate()

    def test_apply_and_rerun_confirm_receipts_despite_stale_assignment_index(self):
        graph, journal = FakeGraph(), memory_journal()
        graph.stale_assignments = True
        with patch.object(graph, "get", wraps=graph.get) as get:
            self.apply(graph, journal)
            prior = list(graph.writes)
            self.apply(graph, journal)
        self.assertEqual(graph.writes, prior)
        self.assertEqual(len(graph.users), 4)
        self.assertEqual(sum(map(len, graph.grants.values())), 5)
        self.assertTrue(
            all(
                record["status"] == "created"
                for record in journal.data["assignments"].values()
            )
        )
        receipt_reads = [
            call.args[0]
            for call in get.call_args_list
            if "/appRoleAssignedTo/" in call.args[0]
        ]
        self.assertEqual(len(receipt_reads), 10)
        self.assertTrue(
            all(
                parse_qs(urlsplit(path).query)["$select"]
                == ["id,principalId,resourceId,appRoleId,principalType"]
                for path in receipt_reads
            )
        )

    def test_absent_receipt_stops_writes_and_resumes_without_replay_on_stale_index(
        self,
    ):
        graph, journal = FakeGraph(), memory_journal()
        graph.stale_assignments = True
        get = graph.get

        def absent_receipt(path):
            if "/appRoleAssignedTo/" in path:
                raise reconciler.GraphError("not found", 404)
            return get(path)

        for status in ("received", "created"):
            with self.subTest(status=status):
                if status == "created":
                    self.apply(graph, journal)
                with patch.object(graph, "get", side_effect=absent_receipt):
                    for _ in range(2):
                        writes = len(graph.writes)
                        with self.assertRaisesRegex(
                            reconciler.ReviewerError,
                            "^The demo assignment receipt is not yet observable; inspect before retrying.$",
                        ):
                            self.apply(graph, journal)
                        record = journal.data["assignments"]["alice:Workflow.User"]
                        self.assertEqual(record["status"], status)
                        self.assertEqual(
                            len(graph.writes), 2 if writes == 0 else writes
                        )
                self.apply(graph, journal)
        self.assertEqual(len(graph.writes), 9)
        self.assertEqual(sum(map(len, graph.grants.values())), 5)

    def test_mismatched_receipt_fails_closed_before_further_writes_or_replay(self):
        changes = {
            "id": "different_receipt",
            "principalId": TENANT,
            "resourceId": API,
            "appRoleId": ROLE_IDS["Order.Supervisor"],
            "principalType": "Group",
        }
        for field in changes:
            for invalid in (changes[field], None):
                with self.subTest(field=field, invalid=invalid):
                    graph, journal = FakeGraph(), memory_journal()
                    graph.stale_assignments = True
                    get = graph.get

                    def mismatched_receipt(path):
                        result = get(path)
                        if "/appRoleAssignedTo/" in path:
                            result[field] = invalid
                        return result

                    with patch.object(graph, "get", side_effect=mismatched_receipt):
                        for _ in range(2):
                            with self.assertRaisesRegex(
                                reconciler.ReviewerError,
                                "^The assignment receipt could not be verified; inspect before retrying.$",
                            ):
                                self.apply(graph, journal)
                            self.assertEqual(len(graph.writes), 2)
                            self.assertEqual(
                                journal.data["assignments"]["alice:Workflow.User"][
                                    "status"
                                ],
                                "received",
                            )
                    self.apply(graph, journal)
                    self.assertEqual(len(graph.writes), 9)

    def test_unacknowledged_assignment_on_stale_index_cannot_be_replayed(self):
        graph, journal = FakeGraph(), memory_journal()
        graph.stale_assignments = graph.lost_assignment = True
        with self.assertRaises(reconciler.GraphError):
            self.apply(graph, journal)
        self.assertEqual(
            journal.data["assignments"]["alice:Workflow.User"]["status"], "pending"
        )
        with self.assertRaisesRegex(reconciler.ReviewerError, "missing or unresolved"):
            self.apply(graph, journal)
        self.assertEqual(len(graph.writes), 2)

    def test_invalid_post_receipt_stays_pending_and_cannot_be_replayed(self):
        for changes in (
            {"id": None},
            {"id": "../unsafe"},
            {"principalId": TENANT},
            {"principalType": None},
        ):
            with self.subTest(changes=changes):
                graph, journal = FakeGraph(), memory_journal()
                graph.stale_assignments = True
                post = graph.post

                def invalid_response(path, body):
                    response = post(path, body)
                    return (
                        {**response, **changes}
                        if path.endswith("/appRoleAssignedTo")
                        else response
                    )

                with patch.object(graph, "post", side_effect=invalid_response):
                    with self.assertRaisesRegex(
                        reconciler.ReviewerError,
                        "assignment receipt could not be verified",
                    ):
                        self.apply(graph, journal)
                self.assertEqual(
                    journal.data["assignments"]["alice:Workflow.User"]["status"],
                    "pending",
                )
                with self.assertRaisesRegex(
                    reconciler.ReviewerError, "missing or unresolved"
                ):
                    self.apply(graph, journal)
                self.assertEqual(len(graph.writes), 2)

    def test_lost_create_ack_requires_explicit_id_adoption_and_never_disables_adopted(
        self,
    ):
        graph, journal = FakeGraph(), memory_journal()
        graph.lost_user = True
        with self.assertRaises(reconciler.GraphError):
            self.apply(graph, journal)
        identifier = graph.users["demo-env-alice@example.invalid"]["id"]
        with self.assertRaisesRegex(reconciler.ReviewerError, "explicit adoption"):
            self.apply(graph, journal)
        self.apply(graph, journal, {"alice": identifier})
        self.assertEqual(journal.data["users"]["alice"]["status"], "adopted")
        planned = self.cleanup(graph, journal, ["alice"])
        self.assertFalse(
            any(action["action"] == "disable owned account" for action in planned)
        )
        self.cleanup(graph, journal, ["alice"], apply=True)
        self.assertTrue(graph.users["demo-env-alice@example.invalid"]["accountEnabled"])

    def test_definite_rejected_create_can_retry_without_claiming_unrelated_user(self):
        graph, journal = FakeGraph(), memory_journal()
        graph.reject_user = True
        with self.assertRaises(reconciler.GraphError):
            self.apply(graph, journal)
        self.assertEqual(
            journal.data["users"]["alice"], {"status": "rejected", "id": None}
        )
        self.assertFalse(graph.users)
        self.apply(graph, journal)
        self.assertEqual(journal.data["users"]["alice"]["status"], "created")
        self.assertNotIn("synthetic-secret", json.dumps(journal.data))

        graph, journal = FakeGraph(), memory_journal()
        graph.reject_user = True
        with self.assertRaises(reconciler.GraphError):
            self.apply(graph, journal)
        graph.users["demo-env-alice@example.invalid"] = {
            "id": ALICE,
            "userPrincipalName": "demo-env-alice@example.invalid",
            "accountEnabled": True,
            "userType": "Member",
            "onPremisesSyncEnabled": None,
        }
        with self.assertRaisesRegex(reconciler.ReviewerError, "explicit adoption"):
            self.apply(graph, journal)
        self.apply(graph, journal, {"alice": ALICE})
        self.assertEqual(journal.data["users"]["alice"]["status"], "adopted")

    def test_forbidden_create_can_retry_but_server_error_stays_pending(self):
        graph, journal = FakeGraph(), memory_journal()
        with patch.object(
            graph, "post", side_effect=reconciler.GraphError("forbidden", 403)
        ):
            with self.assertRaises(reconciler.GraphError):
                self.apply(graph, journal)
        self.assertEqual(
            journal.data["users"]["alice"], {"status": "rejected", "id": None}
        )
        self.apply(graph, journal)
        self.assertEqual(journal.data["users"]["alice"]["status"], "created")

        graph, journal = FakeGraph(), memory_journal()
        with patch.object(
            graph, "post", side_effect=reconciler.GraphError("server error", 500)
        ):
            with self.assertRaises(reconciler.GraphError):
                self.apply(graph, journal)
        self.assertEqual(
            journal.data["users"]["alice"], {"status": "pending", "id": None}
        )
        with self.assertRaisesRegex(reconciler.ReviewerError, "unresolved outcome"):
            self.apply(graph, journal)
        self.assertEqual(graph.writes, [])

    def test_lost_assignment_ack_never_claims_ownership_or_reposts(self):
        graph, journal = FakeGraph(), memory_journal()
        graph.lost_assignment = True
        with self.assertRaises(reconciler.GraphError):
            self.apply(graph, journal)
        count = len(graph.writes)
        self.apply(graph, journal)
        alice = graph.users["demo-env-alice@example.invalid"]["id"]
        self.assertEqual(
            journal.data["assignments"]["alice:Workflow.User"]["status"], "observed"
        )
        self.assertEqual(
            sum(1 for path, _ in graph.writes if path.endswith("appRoleAssignedTo")), 5
        )
        self.assertGreater(len(graph.writes), count)
        self.cleanup(graph, journal, ["alice"], apply=True)
        self.assertEqual(len(graph.grants[alice]), 1)
        self.assertEqual(graph.grants[alice][0]["appRoleId"], ROLE_IDS["Workflow.User"])

    def test_cleanup_is_scoped_dry_run_and_confirmed_ack(self):
        graph, journal = FakeGraph(), memory_journal()
        self.apply(graph, journal)
        bob = graph.users["demo-env-bob@example.invalid"]
        extra = {
            "id": "unrelated_receipt",
            "principalId": bob["id"],
            "principalType": "User",
            "resourceId": SERVICE,
            "appRoleId": "80000000-0000-4000-8000-000000000008",
        }
        graph.grants[bob["id"]].append(extra)
        writes = len(graph.writes)
        actions = self.cleanup(graph, journal, ["bob"])
        self.assertEqual(len(actions), 3)
        self.assertEqual(writes, len(graph.writes))
        self.cleanup(graph, journal, ["bob"], apply=True)
        self.assertFalse(bob["accountEnabled"])
        self.assertEqual(graph.grants[bob["id"]], [extra])
        self.assertTrue(graph.users["demo-env-alice@example.invalid"]["accountEnabled"])
        writes = len(graph.writes)
        self.cleanup(graph, journal, ["bob"], apply=True)
        self.assertEqual(writes, len(graph.writes))

    def test_lost_delete_ack_absent_or_present_remains_unresolved(self):
        graph, journal = FakeGraph(), memory_journal()
        self.apply(graph, journal)
        graph.lost_delete = True
        with self.assertRaises(reconciler.GraphError):
            self.cleanup(graph, journal, ["bob"], apply=True)
        record = journal.data["assignments"]["bob:Workflow.User"]
        self.assertEqual(record["status"], "delete_pending")
        writes = len(graph.writes)
        with self.assertRaisesRegex(reconciler.ReviewerError, "unresolved outcome"):
            self.cleanup(graph, journal, ["bob"], apply=True)
        self.assertEqual(record["status"], "delete_pending")
        self.assertTrue(graph.users["demo-env-bob@example.invalid"]["accountEnabled"])
        self.assertEqual(writes, len(graph.writes))
        graph.grants[record["principal"]].append(
            {
                "id": record["receipt"],
                "principalId": record["principal"],
                "principalType": "User",
                "resourceId": SERVICE,
                "appRoleId": record["role_id"],
            }
        )
        with self.assertRaisesRegex(reconciler.ReviewerError, "unresolved outcome"):
            self.cleanup(graph, journal, ["bob"], apply=True)
        self.assertEqual(writes, len(graph.writes))

    def test_cleanup_fails_when_previously_disabled_user_is_reenabled(self):
        graph, journal = FakeGraph(), memory_journal()
        self.apply(graph, journal)
        self.cleanup(graph, journal, ["alice"], apply=True)
        graph.users["demo-env-alice@example.invalid"]["accountEnabled"] = True
        writes = len(graph.writes)
        for apply in (False, True):
            with self.assertRaisesRegex(
                reconciler.ReviewerError, "Previously disabled"
            ):
                self.cleanup(graph, journal, ["alice"], apply=apply)
        self.assertEqual(writes, len(graph.writes))

    def test_pending_user_without_readback_blocks_retry(self):
        graph, journal = FakeGraph(), memory_journal()
        journal.put_user("alice", "pending", None)
        with self.assertRaisesRegex(reconciler.ReviewerError, "unresolved outcome"):
            self.apply(graph, journal)
        self.assertEqual(graph.writes, [])

    def test_missing_pending_assignment_blocks_before_any_other_write(self):
        graph, journal = FakeGraph(), memory_journal()
        graph.lost_assignment = True
        with self.assertRaises(reconciler.GraphError):
            self.apply(graph, journal)
        principal = journal.data["users"]["alice"]["id"]
        graph.grants[principal].clear()
        count = len(graph.writes)
        with self.assertRaisesRegex(reconciler.ReviewerError, "missing or unresolved"):
            self.apply(graph, journal)
        self.assertEqual(count, len(graph.writes))

    def test_journal_rejects_rebound_targets_and_duplicate_users(self):
        journal = memory_journal()
        journal.put_user("alice", "created", ALICE)
        with self.assertRaisesRegex(reconciler.ReviewerError, "distinct IDs"):
            journal.put_user("bob", "adopted", ALICE)
        journal.data["users"].pop("bob")
        journal.data["target_hash"] = "different"
        with self.assertRaisesRegex(reconciler.ReviewerError, "does not match"):
            journal._validate()

    def test_lost_disable_ack_is_reconciled_without_repeat(self):
        graph, journal = FakeGraph(), memory_journal()
        self.apply(graph, journal)
        graph.lost_disable = True
        with self.assertRaises(reconciler.GraphError):
            self.cleanup(graph, journal, ["alice"], apply=True)
        self.cleanup(graph, journal, ["alice"], apply=True)
        self.assertEqual(sum(1 for path, _ in graph.writes if path == "disable"), 1)
        self.assertEqual(journal.data["users"]["alice"]["status"], "disabled")

    def test_cleanup_refuses_to_repeat_unresolved_delete_or_disable(self):
        graph, journal = FakeGraph(), memory_journal()
        self.apply(graph, journal)
        record = journal.data["assignments"]["alice:Workflow.User"]
        journal.put_assignment(
            "alice",
            record["role"],
            record["principal"],
            record["role_id"],
            "delete_pending",
            record["receipt"],
        )
        writes = len(graph.writes)
        with self.assertRaisesRegex(reconciler.ReviewerError, "unresolved outcome"):
            self.cleanup(graph, journal, ["alice"], apply=True)
        self.assertEqual(writes, len(graph.writes))
        journal.data["assignments"]["alice:Workflow.User"]["status"] = "created"
        user = journal.data["users"]["alice"]
        journal.put_user("alice", "disable_pending", user["id"])
        with self.assertRaisesRegex(reconciler.ReviewerError, "do not retry"):
            self.cleanup(graph, journal, ["alice"], apply=True)
        self.assertEqual(writes, len(graph.writes))

    def test_graph_cleanup_methods_are_narrow_and_accept_no_content(self):
        client = reconciler.GraphClient("synthetic-token")
        client._opener = Mock()
        client._opener.open.return_value = io.BytesIO(b"")
        with self.assertRaises(reconciler.ReviewerError):
            client.disable_demo_user(ALICE)
        client._opener.open.assert_not_called()
        client.allow_demo_cleanup = True
        client.disable_demo_user(ALICE)
        response = io.BytesIO(b"")
        response.status = 204
        client._opener.open.return_value = response
        client.delete_demo_assignment(SERVICE, "valid_receipt")
        response = io.BytesIO(b"")
        response.status = 200
        client._opener.open.return_value = response
        with self.assertRaisesRegex(reconciler.GraphError, "unconfirmed"):
            client.delete_demo_assignment(SERVICE, "valid_receipt")
        with self.assertRaises(reconciler.ReviewerError):
            client.request("PATCH", f"/users/{ALICE}", {"accountEnabled": True})
        with self.assertRaises(reconciler.ReviewerError):
            client.delete_demo_assignment(SERVICE, "../other")
        self.assertEqual(client._opener.open.call_count, 3)

    def test_cli_apply_is_mocked_and_output_redacts_password(self):
        graph, journal = FakeGraph(), memory_journal()
        arguments = [
            "demo",
            "--apply",
            "--confirm-isolated-development",
            "--tenant-id",
            TENANT,
            "--api-client-id",
            API,
            "--service-principal-id",
            SERVICE,
            "--domain",
            "example.invalid",
            "--prefix",
            "demo-env",
            "--journal",
            "/private/demo.json",
        ]
        with (
            patch.object(reconciler, "graph_client", return_value=graph),
            patch.object(
                reconciler, "DemoJournal", return_value=contextlib.nullcontext(journal)
            ),
            patch.object(
                reconciler, "prompt_password", return_value="never-print-this-secret"
            ),
            contextlib.redirect_stdout(io.StringIO()) as output,
        ):
            self.assertEqual(reconciler.main(arguments), 0)
        self.assertEqual(json.loads(output.getvalue())["mode"], "applied")
        self.assertNotIn("never-print-this-secret", output.getvalue())
        self.assertNotIn("never-print-this-secret", json.dumps(journal.data))

    def test_cli_automated_creation_discards_distinct_initial_passwords(self):
        graph, journal = FakeGraph(), memory_journal()
        arguments = [
            "demo",
            "--apply",
            "--discard-generated-passwords",
            "--confirm-isolated-development",
            "--tenant-id",
            TENANT,
            "--api-client-id",
            API,
            "--service-principal-id",
            SERVICE,
            "--domain",
            "example.invalid",
            "--prefix",
            "demo-env",
            "--journal",
            "/private/demo.json",
        ]
        generated = [f"synthetic-random-{index}" for index in range(4)]
        with (
            patch.object(reconciler, "graph_client", return_value=graph),
            patch.object(
                reconciler, "DemoJournal", return_value=contextlib.nullcontext(journal)
            ),
            patch.object(reconciler, "prompt_password", side_effect=AssertionError),
            patch.object(reconciler.secrets, "token_urlsafe", side_effect=generated),
            contextlib.redirect_stdout(io.StringIO()) as output,
        ):
            self.assertEqual(reconciler.main(arguments), 0)
        result = json.loads(output.getvalue())
        self.assertIn("administrator reset", result["credential_setup"])
        requests = [body for path, body in graph.writes if path == "/users"]
        self.assertEqual(
            [item["passwordProfile"]["password"] for item in requests],
            [f"Aa9!{value}" for value in generated],
        )
        self.assertTrue(
            all(
                item["passwordProfile"]["forceChangePasswordNextSignIn"]
                for item in requests
            )
        )
        for value in generated:
            self.assertNotIn(value, output.getvalue())
            self.assertNotIn(value, json.dumps(journal.data))
        self.assertFalse(graph.users["demo-env-dana@example.invalid"]["accountEnabled"])

    def test_generic_cli_is_explicit_and_retains_discarded_password_behavior(self):
        graph, journal = FakeGraph(), memory_journal()
        arguments = [
            "demo",
            "--apply",
            "--generic-names",
            "--discard-generated-passwords",
            "--confirm-isolated-development",
            "--tenant-id",
            TENANT,
            "--api-client-id",
            API,
            "--service-principal-id",
            SERVICE,
            "--domain",
            "example.invalid",
            "--journal",
            "/private/demo.json",
        ]
        with (
            patch.object(reconciler, "graph_client", return_value=graph),
            patch.object(
                reconciler, "DemoJournal", return_value=contextlib.nullcontext(journal)
            ) as journal_class,
            patch.object(reconciler, "prompt_password", side_effect=AssertionError),
            patch.object(
                reconciler.secrets, "token_urlsafe", return_value="fake-password"
            ),
            contextlib.redirect_stdout(io.StringIO()) as output,
        ):
            self.assertEqual(reconciler.main(arguments), 0)
        self.assertEqual(journal_class.call_args.args[-1], "")
        self.assertIn(
            "administrator reset", json.loads(output.getvalue())["credential_setup"]
        )
        self.assertNotIn("fake-password", output.getvalue())
        self.assertNotIn("fake-password", json.dumps(journal.data))
        self.assertIn("alice@example.invalid", graph.users)
        with (
            patch.object(
                reconciler, "graph_client", side_effect=AssertionError("network")
            ),
            contextlib.redirect_stderr(io.StringIO()),
        ):
            self.assertEqual(reconciler.main([*arguments, "--prefix", "demo-env"]), 1)

    def test_collision_requires_matching_explicit_adoption(self):
        graph = FakeGraph()
        graph.users["demo-env-alice@example.invalid"] = {
            "id": ALICE,
            "userPrincipalName": "demo-env-alice@example.invalid",
            "accountEnabled": True,
            "userType": "Member",
            "onPremisesSyncEnabled": None,
        }
        with self.assertRaisesRegex(reconciler.ReviewerError, "explicit adoption"):
            self.inspect(graph)
        with self.assertRaisesRegex(reconciler.ReviewerError, "explicit adoption"):
            self.inspect(graph, {"alice": TENANT})
        _, users, _ = self.inspect(graph, {"alice": ALICE})
        self.assertEqual(users["alice"]["id"], ALICE)
        graph.grants[ALICE] = [
            {
                "principalId": ALICE,
                "principalType": "User",
                "resourceId": SERVICE,
                "appRoleId": ROLE_IDS["Order.Supervisor"],
            }
        ]
        with self.assertRaisesRegex(reconciler.ReviewerError, "conflicting"):
            self.inspect(graph, {"alice": ALICE})

    def test_target_and_role_mismatch_fail_closed(self):
        graph = FakeGraph()
        graph.service["id"] = TENANT
        with self.assertRaisesRegex(reconciler.ReviewerError, "do not match"):
            self.inspect(graph)
        graph.service["id"] = SERVICE
        graph.service["appRoles"][1]["allowedMemberTypes"] = ["User", "Application"]
        with self.assertRaisesRegex(reconciler.ReviewerError, "user-only"):
            self.inspect(graph)

    def test_dana_must_be_disabled_and_have_no_api_roles(self):
        graph = FakeGraph()
        graph.users["demo-env-dana@example.invalid"] = {
            "id": ALICE,
            "userPrincipalName": "demo-env-dana@example.invalid",
            "accountEnabled": True,
            "userType": "Member",
            "onPremisesSyncEnabled": None,
        }
        with self.assertRaisesRegex(reconciler.ReviewerError, "account properties"):
            self.inspect(graph, {"dana": ALICE})
        graph.users["demo-env-dana@example.invalid"]["accountEnabled"] = False
        graph.grants[ALICE] = [
            {
                "principalId": ALICE,
                "principalType": "User",
                "resourceId": SERVICE,
                "appRoleId": ROLE_IDS["Workflow.User"],
            }
        ]
        with self.assertRaisesRegex(reconciler.ReviewerError, "conflicting"):
            self.inspect(graph, {"dana": ALICE})

    def test_graph_collection_consumes_and_validates_pages(self):
        client = reconciler.GraphClient("not-a-real-token")
        responses = [
            {
                "value": [{"id": "first"}],
                "@odata.nextLink": "https://graph.microsoft.com/v1.0/users?$skiptoken=second",
            },
            {"value": [{"id": "second"}]},
        ]
        with patch.object(client, "get", side_effect=responses):
            self.assertEqual(len(client.collection("/users")), 2)
        with patch.object(
            client,
            "get",
            return_value={
                "value": [],
                "@odata.nextLink": "https://example.invalid/v1.0/users",
            },
        ):
            with self.assertRaises(reconciler.ReviewerError):
                client.collection("/users")


if __name__ == "__main__":
    unittest.main()
