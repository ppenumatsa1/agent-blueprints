import base64
import contextlib
import importlib.util
import io
import json
import sys
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import MagicMock, patch
from urllib.parse import parse_qs, unquote, urlsplit
from urllib.error import HTTPError


IDENTITY = Path(__file__).resolve().parents[3] / "deployment" / "identity"
sys.path.insert(0, str(IDENTITY))
SPEC = importlib.util.spec_from_file_location(
    "delete_owned_demo_users", IDENTITY / "delete_owned_demo_users.py"
)
delete = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(delete)
r = delete.r

TENANT = "10000000-0000-4000-8000-000000000001"
API = "20000000-0000-4000-8000-000000000002"
SERVICE = "30000000-0000-4000-8000-000000000003"
ALICE = "40000000-0000-4000-8000-000000000004"
OTHER = "40000000-0000-4000-8000-000000000005"
ROLES = {
    "Workflow.User": "50000000-0000-4000-8000-000000000005",
    "Order.Support": "60000000-0000-4000-8000-000000000006",
    "Order.Supervisor": "70000000-0000-4000-8000-000000000007",
}
DOMAIN = "example.invalid"
PREFIX = "demo-one"
UPN = f"{PREFIX}-alice@{DOMAIN}"


class FakeGraph:
    def __init__(self):
        self.user = {
            "id": ALICE,
            "userPrincipalName": UPN,
            "userType": "Member",
            "accountEnabled": True,
            "onPremisesSyncEnabled": None,
            "assignedLicenses": [],
        }
        self.grants = []
        self.members = []
        self.owned = []
        self.reads = []
        self.writes = []
        self.deleted = False
        self.ambiguous = False
        self.fail_route = None
        self.deleted_item = {
            "id": ALICE,
            "@odata.type": "#microsoft.graph.user",
            "userPrincipalName": "renamed-by-graph@example.invalid",
            "deletedDateTime": "2025-01-02T03:04:05Z",
        }

    def collection(self, path):
        self.reads.append(path)
        if self.fail_route and self.fail_route in path:
            raise r.GraphError("failure", 403)
        if path.startswith("/organization"):
            return [
                {"id": TENANT, "verifiedDomains": [{"name": DOMAIN, "type": "Managed"}]}
            ]
        if path.endswith("/transitiveMemberOf"):
            return self.members
        if path.endswith("/ownedObjects"):
            return self.owned
        if "/appRoleAssignments?" in path:
            return self.grants
        raise AssertionError("Unexpected fake Graph collection")

    def get(self, path):
        self.reads.append(path)
        if self.fail_route and self.fail_route in path:
            raise r.GraphError("failure", 403)
        if path.startswith("/applications("):
            return {"appId": API, "signInAudience": "AzureADMyOrg"}
        if path.startswith("/servicePrincipals("):
            return {
                "id": SERVICE,
                "appId": API,
                "appOwnerOrganizationId": TENANT,
                "accountEnabled": True,
                "servicePrincipalType": "Application",
                "appRoles": [
                    {
                        "value": name,
                        "id": identifier,
                        "isEnabled": True,
                        "allowedMemberTypes": ["User"],
                    }
                    for name, identifier in ROLES.items()
                ],
            }
        if path.startswith("/directory/deletedItems/"):
            if self.deleted:
                return dict(self.deleted_item)
            raise r.GraphError("not found", 404)
        if path.startswith("/users/"):
            selected = unquote(urlsplit(path).path.rsplit("/", 1)[-1])
            if not self.deleted and selected in (ALICE, UPN):
                return dict(self.user)
            raise r.GraphError("not found", 404)
        if "/appRoleAssignedTo/" in path:
            return self.grants[0]
        raise AssertionError("Unexpected fake Graph route")

    def soft_delete(self, alias, identifier):
        self.writes.append(identifier)
        self.deleted = True
        if self.ambiguous:
            raise r.GraphError("unknown")


class Journal:
    def __init__(self):
        self.data = {"users": {}}

    def record(self, alias, identifier, status):
        self.data["users"][alias] = {"id": identifier, "status": status}


class DeletionTests(unittest.TestCase):
    def setUp(self):
        self.graph = FakeGraph()
        self.source = SimpleNamespace(
            data={
                "users": {"alice": {"status": "created", "id": ALICE}},
                "assignments": {},
            }
        )
        self.journal = Journal()

    def run_deletion(self, apply=False, aliases=None):
        return delete.execute(
            self.graph,
            self.source,
            self.journal,
            TENANT,
            API,
            SERVICE,
            DOMAIN,
            PREFIX,
            aliases or ["alice"],
            apply=apply,
        )

    def run_reconciliation(self, aliases=None):
        return delete.reconcile(
            self.graph,
            self.source,
            self.journal,
            TENANT,
            API,
            SERVICE,
            DOMAIN,
            PREFIX,
            aliases or ["alice"],
        )

    def test_plan_and_confirmed_repeat(self):
        self.assertEqual(self.run_deletion()[0]["action"], "would-soft-delete")
        self.assertEqual(self.graph.writes, [])
        self.assertEqual(self.run_deletion(True)[0]["action"], "soft-delete")
        self.assertEqual(self.run_deletion(True)[0]["action"], "already-confirmed")
        self.assertEqual(self.graph.writes, [ALICE])

    def test_binding_and_ownership_refused(self):
        for field, value in (
            ("id", OTHER),
            ("userPrincipalName", "collision@example.invalid"),
        ):
            with self.subTest(field=field):
                original = self.graph.user[field]
                self.graph.user[field] = value
                with self.assertRaises(r.ReviewerError):
                    self.run_deletion(True)
                self.graph.user[field] = original
        self.source.data["users"]["alice"]["status"] = "adopted"
        with self.assertRaises(r.ReviewerError):
            self.run_deletion(True)
        self.assertEqual(self.graph.writes, [])

    def test_unexpected_privileges_fail_closed(self):
        for field, value in (
            ("grants", [{"id": "unknown"}]),
            ("members", [{"id": "membership"}]),
            ("owned", [{"id": "owned object"}]),
        ):
            with self.subTest(field=field):
                setattr(self.graph, field, value)
                with self.assertRaises(r.ReviewerError):
                    self.run_deletion(True)
                setattr(self.graph, field, [])
        self.graph.user["assignedLicenses"] = [{"skuId": "license"}]
        with self.assertRaises(r.ReviewerError):
            self.run_deletion(True)
        self.graph.user["assignedLicenses"] = []
        for route in (
            "/users/",
            "/transitiveMemberOf",
            "/ownedObjects",
            "/appRoleAssignments",
        ):
            with self.subTest(unavailable=route):
                self.graph.fail_route = route
                with self.assertRaises(r.GraphError):
                    self.run_deletion(True)
        self.assertEqual(self.graph.writes, [])

    def test_least_privilege_scope_and_actual_reads(self):
        payload = (
            base64.urlsafe_b64encode(json.dumps({"scp": "User.ReadWrite.All"}).encode())
            .decode()
            .rstrip("=")
        )
        delete.verify_scopes(f"header.{payload}.signature")
        with self.assertRaises(r.ReviewerError):
            delete.verify_scopes("header.e30.signature")
        self.run_deletion()
        routes = self.graph.reads
        self.assertTrue(any(f"/users/{ALICE}?" in path for path in routes))
        self.assertTrue(any("demo-one-alice%40" in path for path in routes))
        self.assertIn(f"/users/{ALICE}/transitiveMemberOf", routes)
        self.assertIn(f"/users/{ALICE}/ownedObjects", routes)
        self.assertIn(f"/users/{ALICE}/appRoleAssignments?$count=true", routes)
        self.assertFalse(
            any(
                "roleManagement" in path or "privilegedAccess" in path
                for path in routes
            )
        )

    def test_assignment_collection_rejects_incomplete_count(self):
        client = delete.DeleteClient("token", self.source, self.journal, ["alice"])
        client.get = lambda path: {"value": []}
        with self.assertRaises(r.GraphError):
            client.collection(f"/users/{ALICE}/appRoleAssignments?$count=true")
        client.get = lambda path: {"value": [], "@odata.count": 1}
        with self.assertRaises(r.GraphError):
            client.collection(f"/users/{ALICE}/appRoleAssignments?$count=true")

    def test_output_discloses_limitations_for_plan_and_apply(self):
        source = MagicMock()
        source.path = Path("/private/source")
        deletion = MagicMock()
        deletion.path = Path("/private/deletion")
        payload = (
            base64.urlsafe_b64encode(json.dumps({"scp": "User.ReadWrite.All"}).encode())
            .decode()
            .rstrip("=")
        )
        token = f"header.{payload}.signature"
        args = [
            "--tenant-id",
            TENANT,
            "--api-client-id",
            API,
            "--service-principal-id",
            SERVICE,
            "--domain",
            DOMAIN,
            "--prefix",
            PREFIX,
            "--source-journal",
            "/private/source",
            "--deletion-journal",
            "/private/deletion",
            "--alias",
            "alice",
            "--confirm-isolated-development",
            "--confirm-personal-single-writer",
        ]
        with (
            patch.object(Path, "is_file", return_value=True),
            patch.object(r, "DemoJournal", return_value=source),
            patch.object(delete, "DeleteJournal", return_value=deletion),
            patch.object(r, "graph_client", return_value=SimpleNamespace(_token=token)),
            patch.object(delete, "DeleteClient", return_value=self.graph),
        ):
            with patch.object(delete, "execute", return_value=[]):
                for extra in ([], ["--apply"]):
                    with contextlib.redirect_stdout(io.StringIO()) as output:
                        code = delete.main(args + extra)
                    self.assertEqual(code, 0)
                    result = json.loads(output.getvalue())
                    self.assertEqual(result["mode"], "applied" if extra else "plan")
                    self.assertIn("PIM eligible", result["limitations"][0])
                    self.assertIn("Hidden membership", result["limitations"][1])
                    self.assertNotIn(TENANT, output.getvalue())
                    self.assertNotIn(token, output.getvalue())
            with contextlib.redirect_stderr(io.StringIO()):
                self.assertEqual(
                    delete.main(
                        [
                            arg
                            for arg in args
                            if arg != "--confirm-personal-single-writer"
                        ]
                    ),
                    1,
                )

    def test_reconcile_cli_is_read_only_and_exclusive(self):
        source = MagicMock()
        source.path = Path("/private/source")
        source.data = self.source.data
        deletion = MagicMock()
        deletion.path = Path("/private/deletion")
        deletion.data = self.journal.data
        deletion.record.side_effect = self.journal.record
        self.journal.record("alice", ALICE, "pending")
        self.graph.deleted = True
        payload = (
            base64.urlsafe_b64encode(json.dumps({"scp": "User.ReadWrite.All"}).encode())
            .decode()
            .rstrip("=")
        )
        args = [
            "--tenant-id",
            TENANT,
            "--api-client-id",
            API,
            "--service-principal-id",
            SERVICE,
            "--domain",
            DOMAIN,
            "--prefix",
            PREFIX,
            "--source-journal",
            "/private/source",
            "--deletion-journal",
            "/private/deletion",
            "--alias",
            "alice",
            "--confirm-isolated-development",
            "--confirm-personal-single-writer",
            "--reconcile",
        ]
        with (
            patch.object(Path, "is_file", return_value=True),
            patch.object(r, "DemoJournal", return_value=source),
            patch.object(delete, "DeleteJournal", return_value=deletion),
            patch.object(
                r,
                "graph_client",
                return_value=SimpleNamespace(_token=f"header.{payload}.signature"),
            ) as auth,
            patch.object(delete, "DeleteClient", return_value=self.graph),
        ):
            with contextlib.redirect_stderr(io.StringIO()):
                self.assertEqual(delete.main(args + ["--apply"]), 1)
            auth.assert_not_called()
            with contextlib.redirect_stdout(io.StringIO()) as output:
                self.assertEqual(delete.main(args), 0)
        result = json.loads(output.getvalue())
        self.assertEqual(result["mode"], "reconciled")
        self.assertIn("PIM eligible", result["limitations"][0])
        self.assertEqual(self.journal.data["users"]["alice"]["status"], "confirmed")
        self.assertEqual(self.graph.writes, [])

    def test_owned_assignment_requires_exact_receipt(self):
        self.source.data["assignments"]["alice:Workflow.User"] = {
            "alias": "alice",
            "role": "Workflow.User",
            "principal": ALICE,
            "role_id": ROLES["Workflow.User"],
            "status": "created",
            "receipt": "owned",
        }
        self.graph.grants = [
            {
                "id": "owned",
                "principalId": ALICE,
                "principalType": "User",
                "resourceId": SERVICE,
                "appRoleId": ROLES["Workflow.User"],
            }
        ]
        self.assertEqual(self.run_deletion()[0]["action"], "would-soft-delete")
        self.assertIn(
            f"/servicePrincipals/{SERVICE}/appRoleAssignedTo/owned",
            self.graph.reads,
        )
        self.graph.fail_route = "/appRoleAssignedTo/"
        with self.assertRaises(r.GraphError):
            self.run_deletion(True)
        self.graph.fail_route = None
        self.graph.grants[0]["resourceId"] = OTHER
        with self.assertRaises(r.ReviewerError):
            self.run_deletion(True)

    def test_ambiguous_write_never_retried(self):
        self.graph.ambiguous = True
        with self.assertRaises(r.GraphError):
            self.run_deletion(True)
        self.assertEqual(self.journal.data["users"]["alice"]["status"], "pending")
        with self.assertRaises(r.ReviewerError):
            self.run_deletion(True)
        self.assertEqual(self.graph.writes, [ALICE])

    def test_reconcile_pending_renamed_upn_and_resume_without_retry(self):
        self.journal.record("alice", ALICE, "pending")
        self.graph.deleted = True
        self.graph.deleted_item.pop("userPrincipalName")
        self.assertEqual(self.run_reconciliation()[0]["action"], "reconciled")
        self.assertEqual(self.journal.data["users"]["alice"]["status"], "confirmed")
        self.assertEqual(self.graph.writes, [])
        self.assertEqual(self.run_reconciliation()[0]["action"], "already-confirmed")
        self.assertEqual(self.run_deletion(True)[0]["action"], "already-confirmed")
        self.assertEqual(self.graph.writes, [])
        deleted_reads = [
            path
            for path in self.graph.reads
            if path.startswith("/directory/deletedItems/")
        ]
        self.assertTrue(deleted_reads)
        self.assertEqual(
            parse_qs(urlsplit(deleted_reads[0]).query)["$select"],
            ["id,deletedDateTime,displayName,userPrincipalName"],
        )

    def test_unverified_pending_never_confirmed_or_retried(self):
        self.journal.record("alice", ALICE, "pending")
        self.graph.deleted = True
        valid = dict(self.graph.deleted_item)
        for field, value in (
            ("id", OTHER),
            ("@odata.type", "#microsoft.graph.group"),
            ("@odata.type", None),
            ("deletedDateTime", None),
            ("deletedDateTime", ""),
            ("deletedDateTime", "garbage"),
            ("deletedDateTime", "2025-01-01"),
            ("deletedDateTime", "9999-12-31T23:59:59Z"),
        ):
            with self.subTest(field=field, value=value):
                self.graph.deleted_item = {**valid, field: value}
                with self.assertRaises(r.ReviewerError):
                    self.run_reconciliation()
                self.assertEqual(
                    self.journal.data["users"]["alice"]["status"], "pending"
                )
                with self.assertRaises(r.ReviewerError):
                    self.run_deletion(True)
        self.graph.deleted_item = dict(valid)
        self.graph.deleted_item.pop("deletedDateTime")
        with self.assertRaises(r.ReviewerError):
            self.run_reconciliation()
        self.assertEqual(self.journal.data["users"]["alice"]["status"], "pending")
        self.graph.deleted_item = valid
        self.graph.fail_route = "/directory/deletedItems/"
        with self.assertRaises(r.GraphError):
            self.run_reconciliation()
        self.assertEqual(self.journal.data["users"]["alice"]["status"], "pending")
        self.assertEqual(self.graph.writes, [])

    def test_reconcile_refuses_active_user_or_unbound_journal(self):
        self.journal.record("alice", ALICE, "pending")
        with self.assertRaises(r.ReviewerError):
            self.run_reconciliation()
        self.assertEqual(self.journal.data["users"]["alice"]["status"], "pending")
        self.graph.deleted = True
        self.journal.data["users"]["alice"]["id"] = OTHER
        with self.assertRaises(r.ReviewerError):
            self.run_reconciliation()
        self.assertEqual(self.graph.writes, [])

    def test_reconcile_refuses_original_upn_collision(self):
        self.journal.record("alice", ALICE, "pending")
        self.graph.deleted = True
        get = self.graph.get

        def colliding_upn(path):
            if unquote(urlsplit(path).path) == f"/users/{UPN}":
                return {"id": OTHER}
            return get(path)

        self.graph.get = colliding_upn
        with self.assertRaises(r.ReviewerError):
            self.run_reconciliation()
        self.assertEqual(self.journal.data["users"]["alice"]["status"], "pending")
        self.assertEqual(self.graph.writes, [])

    def test_apply_skips_confirmed_and_deletes_remaining_selection(self):
        bob_upn = f"{PREFIX}-bob@{DOMAIN}"

        class TwoUsers(FakeGraph):
            def __init__(self):
                super().__init__()
                self.deleted = True
                self.bob_deleted = False

            def get(self, path):
                route = unquote(urlsplit(path).path)
                if route == f"/directory/deletedItems/{OTHER}":
                    if self.bob_deleted:
                        return {**self.deleted_item, "id": OTHER}
                    raise r.GraphError("not found", 404)
                if route in (f"/users/{OTHER}", f"/users/{bob_upn}"):
                    if self.bob_deleted:
                        raise r.GraphError("not found", 404)
                    return {**self.user, "id": OTHER, "userPrincipalName": bob_upn}
                return super().get(path)

            def soft_delete(self, alias, identifier):
                self.writes.append(identifier)
                self.bob_deleted = True

        self.graph = TwoUsers()
        self.journal.record("alice", ALICE, "confirmed")
        self.source.data["users"]["bob"] = {"status": "created", "id": OTHER}
        actions = self.run_deletion(True, ["alice", "bob"])
        self.assertEqual(
            [item["action"] for item in actions], ["already-confirmed", "soft-delete"]
        )
        self.assertEqual(self.graph.writes, [OTHER])
        self.assertEqual(self.journal.data["users"]["bob"]["status"], "confirmed")

    def test_reconcile_rejects_missing_or_invalid_status(self):
        for record in (None, {"id": ALICE, "status": "rejected"}):
            with self.subTest(record=record):
                self.journal.data["users"] = {} if record is None else {"alice": record}
                with self.assertRaises(r.ReviewerError):
                    self.run_reconciliation()
        self.assertEqual(self.graph.writes, [])

    def test_entire_selection_checked_before_writes(self):
        self.source.data["users"]["bob"] = {"status": "adopted", "id": OTHER}
        with self.assertRaises(r.ReviewerError):
            self.run_deletion(True, ["alice", "bob"])
        self.assertEqual(self.graph.writes, [])

    def test_source_and_deletion_journal_binding(self):
        with patch.object(r.ReviewerJournal, "__init__", return_value=None):
            journal = delete.DeleteJournal(
                Path("/unused"), TENANT, API, SERVICE, DOMAIN, PREFIX
            )
        journal.data = journal._initial_data()
        journal.data["users"]["alice"] = {"id": ALICE, "status": "pending"}
        journal._validate()
        journal.data["target_hash"] = "wrong"
        with self.assertRaises(r.ReviewerError):
            journal._validate()

    def test_transport_refuses_unselected_or_unbound_user(self):
        client = delete.DeleteClient("token", self.source, self.journal, ["alice"])
        client._opener = SimpleNamespace(
            open=lambda *args, **kwargs: self.fail("unexpected request")
        )
        with self.assertRaises(r.ReviewerError):
            client.soft_delete("alice", ALICE)
        self.journal.record("alice", ALICE, "pending")
        with self.assertRaises(r.ReviewerError):
            client.soft_delete("alice", OTHER)
        with self.assertRaises(r.ReviewerError):
            client.soft_delete("bob", ALICE)

    def test_transport_only_sends_selected_id_and_sanitizes_errors(self):
        self.journal.record("alice", ALICE, "pending")
        client = delete.DeleteClient(
            "secret-token", self.source, self.journal, ["alice"]
        )
        requests = []

        class Response:
            status = 204

            def __enter__(self):
                return self

            def __exit__(self, *args):
                pass

            def read(self, size):
                return b""

        def open_request(request, timeout):
            requests.append(request)
            return Response()

        client._opener = SimpleNamespace(open=open_request)
        client.soft_delete("alice", ALICE)
        self.assertEqual(
            requests[0].full_url, f"https://graph.microsoft.com/v1.0/users/{ALICE}"
        )
        self.assertEqual(requests[0].method, "DELETE")
        self.assertIsNone(requests[0].data)

        def failing(*args, **kwargs):
            raise HTTPError(
                "https://private.example", 403, "secret-token", {}, io.BytesIO()
            )

        client._opener = SimpleNamespace(open=failing)
        with self.assertRaises(r.GraphError) as error:
            client.soft_delete("alice", ALICE)
        self.assertIn("HTTP 403", str(error.exception))
        self.assertNotIn("secret", str(error.exception))
        self.assertNotIn(ALICE, str(error.exception))


if __name__ == "__main__":
    unittest.main()
