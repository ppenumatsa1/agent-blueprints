import contextlib
import importlib.util
import io
import json
import os
import secrets
import stat
import sys
import tempfile
import unittest
import warnings
from dataclasses import replace
from pathlib import Path
from unittest.mock import Mock, patch
from urllib.error import HTTPError, URLError
from urllib.parse import parse_qs, urlsplit


SCRIPT = Path(__file__).resolve().parents[3] / "deployment" / "identity" / "reconcile_reviewer.py"
SPEC = importlib.util.spec_from_file_location("reconcile_reviewer", SCRIPT)
reviewer = importlib.util.module_from_spec(SPEC)
assert SPEC.loader is not None
sys.modules[SPEC.name] = reviewer
SPEC.loader.exec_module(reviewer)

TENANT = "10000000-0000-4000-8000-000000000001"
API = "20000000-0000-4000-8000-000000000002"
SERVICE = "30000000-0000-4000-8000-000000000003"
REQUESTER = "40000000-0000-4000-8000-000000000004"
REVIEWER = "50000000-0000-4000-8000-000000000005"
ROLE_ID = "60000000-0000-4000-8000-000000000006"
OTHER_ROLE = "70000000-0000-4000-8000-000000000007"
ASSIGNMENT_ID = "c3ludGhldGljLXJldmlld2VyLWFzc2lnbm1lbnQ"
UPN = "reviewer@example.invalid"


def user(identifier, upn, **changes):
    value = {
        "id": identifier,
        "userPrincipalName": upn,
        "userType": "Member",
        "accountEnabled": True,
        "onPremisesSyncEnabled": None,
    }
    value.update(changes)
    return value


def assignment(role_id=ROLE_ID, principal_id=REVIEWER, **changes):
    value = {
        "id": ASSIGNMENT_ID,
        "principalId": principal_id,
        "principalType": "User",
        "resourceId": SERVICE,
        "appRoleId": role_id,
    }
    value.update(changes)
    return value


class FakeGraph:
    def __init__(self, existing=None):
        self.reviewer = existing
        self.requester = user(REQUESTER, "requester@example.invalid")
        self.organization = {
            "id": TENANT,
            "verifiedDomains": [{"name": "example.invalid", "type": "Managed"}],
        }
        self.application = {"appId": API, "signInAudience": "AzureADMyOrg"}
        self.service = {
            "id": SERVICE,
            "appId": API,
            "appOwnerOrganizationId": TENANT,
            "accountEnabled": True,
            "servicePrincipalType": "Application",
            "appRoles": [
                {
                    "id": ROLE_ID,
                    "value": "Workflow.Approver",
                    "isEnabled": True,
                    "allowedMemberTypes": ["User"],
                }
            ],
        }
        self.grants = []
        self.posts = []

    def get(self, path):
        if path.startswith(f"/servicePrincipals/{SERVICE}/appRoleAssignedTo/"):
            receipt = path.split("?", 1)[0].rsplit("/", 1)[1]
            for grant in self.grants:
                if grant.get("id") == receipt:
                    return dict(grant)
            raise reviewer.GraphError("Not found", 404)
        if path.startswith("/applications("):
            return self.application
        if path.startswith("/servicePrincipals("):
            return self.service
        if path.startswith(f"/users/{REQUESTER}?"):
            return self.requester
        if path.startswith(f"/users/{REVIEWER}?"):
            return self.reviewer
        if path.startswith("/users/reviewer%40"):
            if self.reviewer is None:
                raise reviewer.GraphError("Not found", 404)
            return self.reviewer
        raise AssertionError(f"Unexpected read: {path}")

    def collection(self, path):
        if path.startswith("/organization?"):
            return [self.organization]
        if path.startswith(f"/users/{REVIEWER}/appRoleAssignments?"):
            return list(self.grants)
        raise AssertionError(f"Unexpected collection: {path}")

    def post(self, path, body):
        self.posts.append((path, body))
        if path == "/users":
            self.reviewer = user(REVIEWER, UPN)
            return {"id": REVIEWER}
        if path == f"/servicePrincipals/{SERVICE}/appRoleAssignedTo":
            grant = assignment()
            self.grants.append(grant)
            return grant
        raise AssertionError(f"Unexpected write: {path}")


class ReviewerReconciliationTests(unittest.TestCase):
    def setUp(self):
        self.spec = reviewer.load_spec(reviewer.SPEC_PATH)
        self.target = reviewer.Target(TENANT, API, REQUESTER, UPN, None)
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)

    def execute(self, graph, target, password, path=None):
        if path is None:
            path = Path(self.temporary.name) / f"{secrets.token_hex(8)}.json"
        with reviewer.ReviewerJournal(path, target) as journal:
            return reviewer.reconcile(
                graph, self.spec, target, journal, password, lambda _: None
            )

    def test_preview_is_offline_and_disabled_by_default(self):
        with patch.object(
            reviewer, "graph_client", side_effect=AssertionError("network")
        ):
            for arguments, enabled in (([], False), (["--enable"], True)):
                with (
                    self.subTest(enabled=enabled),
                    contextlib.redirect_stdout(io.StringIO()) as output,
                ):
                    self.assertEqual(reviewer.main(arguments), 0)
                    plan = json.loads(output.getvalue())
                    self.assertEqual(plan["mode"], "offline-preview")
                    self.assertEqual(plan["enabled"], enabled)
                    self.assertEqual(plan["live_state"], "not inspected")
                    self.assertEqual(bool(plan["actions"]), enabled)

    def test_apply_requires_explicit_development_confirmation_before_authentication(
        self,
    ):
        with (
            patch.object(
                reviewer, "graph_client", side_effect=AssertionError("network")
            ),
            contextlib.redirect_stderr(io.StringIO()),
        ):
            self.assertEqual(reviewer.main(["--apply"]), 1)
            self.assertEqual(reviewer.main(["--apply", "--enable"]), 1)
            self.assertEqual(reviewer.main(["--inspect", "--enable"]), 1)
            self.assertEqual(
                reviewer.main(
                    ["--apply", "--enable", "--confirm-isolated-development"]
                ),
                1,
            )

    def test_connected_inspection_and_apply_use_only_the_fake_graph(self):
        graph = FakeGraph()
        secret = secrets.token_urlsafe(24)
        path = Path(self.temporary.name) / "cli.json"
        target = [
            "--enable",
            "--confirm-isolated-development",
            "--tenant-id",
            TENANT,
            "--api-client-id",
            API,
            "--requester-id",
            REQUESTER,
            "--reviewer-upn",
            UPN,
        ]
        with patch.object(reviewer, "graph_client", return_value=graph):
            with contextlib.redirect_stdout(io.StringIO()) as output:
                self.assertEqual(reviewer.main([*target, "--inspect"]), 0)
                inspection = json.loads(output.getvalue())
            self.assertEqual(inspection["reviewer"], "absent")
            self.assertEqual(graph.posts, [])
            with (
                patch.object(reviewer, "prompt_password", return_value=secret),
                contextlib.redirect_stdout(io.StringIO()) as output,
            ):
                self.assertEqual(
                    reviewer.main(
                        [
                            *target,
                            "--apply",
                            "--journal",
                            str(path),
                        ]
                    ),
                    0,
                )
                result = json.loads(output.getvalue())
            self.assertEqual(result["reviewer"], "created")
            self.assertEqual(result["assignment"], "created")
            self.assertNotIn(secret, output.getvalue())
            self.assertNotIn(secret, path.read_text(encoding="utf-8"))

    def test_owner_attestation_labels_inspection_without_bypassing_guards(self):
        graph = FakeGraph()
        target = [
            "--enable",
            "--confirm-isolated-development",
            "--owner-attested-personal-poc",
            "--tenant-id",
            TENANT,
            "--api-client-id",
            API,
            "--requester-id",
            REQUESTER,
            "--reviewer-upn",
            UPN,
        ]
        with patch.object(reviewer, "graph_client", return_value=graph) as client:
            with contextlib.redirect_stderr(io.StringIO()):
                self.assertEqual(
                    reviewer.main(
                        ["--inspect", "--enable", "--owner-attested-personal-poc"]
                    ),
                    1,
                )
                self.assertEqual(
                    reviewer.main(["--enable", "--owner-attested-personal-poc"]), 1
                )
            client.assert_not_called()
            with contextlib.redirect_stdout(io.StringIO()) as output:
                self.assertEqual(reviewer.main([*target, "--inspect"]), 0)
            self.assertEqual(
                json.loads(output.getvalue())["environment_isolation"],
                "owner-attested; not independently verified",
            )
            self.assertEqual(graph.posts, [])
            graph.service["appRoles"][0]["isEnabled"] = False
            with contextlib.redirect_stderr(io.StringIO()):
                self.assertEqual(reviewer.main([*target, "--inspect"]), 1)
            self.assertEqual(graph.posts, [])

    def test_owner_attestation_is_reported_for_apply(self):
        graph = FakeGraph()
        path = Path(self.temporary.name) / "owner-attested.json"
        target = [
            "--enable",
            "--confirm-isolated-development",
            "--owner-attested-personal-poc",
            "--tenant-id",
            TENANT,
            "--api-client-id",
            API,
            "--requester-id",
            REQUESTER,
            "--reviewer-upn",
            UPN,
            "--apply",
            "--journal",
            str(path),
        ]
        with (
            patch.object(reviewer, "graph_client", return_value=graph),
            patch.object(
                reviewer, "prompt_password", return_value=secrets.token_urlsafe(24)
            ),
            contextlib.redirect_stdout(io.StringIO()) as output,
        ):
            self.assertEqual(reviewer.main(target), 0)
        self.assertEqual(
            json.loads(output.getvalue())["environment_isolation"],
            "owner-attested; not independently verified",
        )
        self.assertEqual(
            [url for url, _ in graph.posts],
            [
                "/users",
                f"/servicePrincipals/{SERVICE}/appRoleAssignedTo",
            ],
        )

    def test_guest_requester_is_allowed_only_for_the_owner_attested_poc(self):
        graph = FakeGraph()
        graph.requester = user(
            REQUESTER, "requester_external#EXT#@example.invalid", userType="Guest"
        )
        target = [
            "--enable",
            "--confirm-isolated-development",
            "--tenant-id",
            TENANT,
            "--api-client-id",
            API,
            "--requester-id",
            REQUESTER,
            "--reviewer-upn",
            UPN,
        ]
        with patch.object(reviewer, "graph_client", return_value=graph):
            with contextlib.redirect_stderr(io.StringIO()):
                self.assertEqual(reviewer.main([*target, "--inspect"]), 1)
            with contextlib.redirect_stdout(io.StringIO()):
                self.assertEqual(
                    reviewer.main(
                        [*target, "--owner-attested-personal-poc", "--inspect"]
                    ),
                    0,
                )
            graph.requester["accountEnabled"] = False
            with contextlib.redirect_stderr(io.StringIO()):
                self.assertEqual(
                    reviewer.main(
                        [*target, "--owner-attested-personal-poc", "--inspect"]
                    ),
                    1,
                )
            self.assertEqual(graph.posts, [])
            graph.requester["accountEnabled"] = True
            with (
                patch.object(
                    reviewer, "prompt_password", return_value=secrets.token_urlsafe(24)
                ),
                contextlib.redirect_stdout(io.StringIO()),
            ):
                self.assertEqual(
                    reviewer.main(
                        [
                            *target,
                            "--owner-attested-personal-poc",
                            "--apply",
                            "--journal",
                            str(Path(self.temporary.name) / "guest-requester.json"),
                        ]
                    ),
                    0,
                )
        self.assertEqual(len(graph.posts), 2)

    def test_specification_rejects_production_or_unexpected_secret_fields(self):
        source = json.loads(reviewer.SPEC_PATH.read_text(encoding="utf-8"))
        path = Path(self.temporary.name) / "spec.json"
        for case, update in enumerate(
            (
                {"scope": "production"},
                {"password": None},
                {"user_type": "Guest"},
                {"force_change_password": False},
            )
        ):
            with self.subTest(case=case):
                path.write_text(json.dumps({**source, **update}), encoding="utf-8")
                with self.assertRaises(reviewer.ReviewerError):
                    reviewer.load_spec(path)

    def test_graph_authentication_rejects_wrong_tenant_or_non_user(self):
        for account in (
            {
                "tenantId": OTHER_ROLE,
                "environmentName": "AzureCloud",
                "user": {"type": "user"},
            },
            {
                "tenantId": TENANT,
                "environmentName": "AzureCloud",
                "user": {"type": "servicePrincipal"},
            },
        ):
            with (
                self.subTest(account=account),
                patch.object(reviewer, "az_json", return_value=account) as az,
                self.assertRaises(reviewer.ReviewerError),
            ):
                reviewer.graph_client(self.target)
            az.assert_called_once_with("account", "show")

    def test_creation_then_rerun_preserves_password_and_assigns_only_approver(self):
        graph = FakeGraph()
        secret = secrets.token_urlsafe(24)
        path = Path(self.temporary.name) / "reviewer.json"
        first = self.execute(graph, self.target, lambda: secret, path)
        self.assertEqual(first, ("created", "created", REVIEWER))
        self.assertEqual(
            [path for path, _ in graph.posts],
            ["/users", f"/servicePrincipals/{SERVICE}/appRoleAssignedTo"],
        )
        self.assertEqual(
            set(graph.posts[0][1]),
            {
                "accountEnabled",
                "displayName",
                "mailNickname",
                "userPrincipalName",
                "passwordProfile",
            },
        )
        self.assertEqual(
            graph.posts[0][1]["passwordProfile"],
            {"forceChangePasswordNextSignIn": True, "password": secret},
        )
        self.assertEqual(
            graph.posts[1][1],
            {"principalId": REVIEWER, "resourceId": SERVICE, "appRoleId": ROLE_ID},
        )
        rerun = replace(self.target, expected_reviewer_id=REVIEWER)
        unused_password = Mock(side_effect=AssertionError("password reset attempted"))
        self.assertEqual(
            self.execute(graph, rerun, unused_password, path),
            ("existing", "existing", REVIEWER),
        )
        unused_password.assert_not_called()
        self.assertEqual(len(graph.posts), 2)
        self.assertNotIn(secret, path.read_text(encoding="utf-8"))
        self.assertNotIn(UPN, path.read_text(encoding="utf-8"))
        if os.name == "posix":
            self.assertEqual(stat.S_IMODE(path.stat().st_mode), 0o600)

    def test_existing_reviewer_requires_exact_independently_verified_id(self):
        graph = FakeGraph(user(REVIEWER, UPN))
        for expected in (None, OTHER_ROLE):
            with (
                self.subTest(expected=expected),
                self.assertRaises(reviewer.ReviewerError),
            ):
                self.execute(
                    graph,
                    replace(self.target, expected_reviewer_id=expected),
                    Mock(side_effect=AssertionError("password")),
                )
        self.assertEqual(graph.posts, [])

    def test_distinct_actors_and_member_reviewer_are_required(self):
        existing = user(REVIEWER, UPN)
        unknown_sync = user(REVIEWER, UPN)
        del unknown_sync["onPremisesSyncEnabled"]
        cases = [
            (
                FakeGraph(existing),
                replace(self.target, reviewer_upn="requester@example.invalid"),
            ),
            (
                FakeGraph(user(REQUESTER, UPN)),
                replace(self.target, expected_reviewer_id=REQUESTER),
            ),
            (
                FakeGraph(user(REVIEWER, UPN, userType="Guest")),
                replace(self.target, expected_reviewer_id=REVIEWER),
            ),
            (
                FakeGraph(user(REVIEWER, UPN, accountEnabled=False)),
                replace(self.target, expected_reviewer_id=REVIEWER),
            ),
            (
                FakeGraph(user(REVIEWER, UPN, onPremisesSyncEnabled=True)),
                replace(self.target, expected_reviewer_id=REVIEWER),
            ),
            (
                FakeGraph(unknown_sync),
                replace(self.target, expected_reviewer_id=REVIEWER),
            ),
        ]
        for graph, target in cases:
            with self.subTest(target=target), self.assertRaises(reviewer.ReviewerError):
                self.execute(
                    graph,
                    target,
                    Mock(side_effect=AssertionError("password")),
                )
            self.assertEqual(graph.posts, [])

    def test_wrong_tenant_or_api_role_fails_before_any_write(self):
        scenarios = []
        graph = FakeGraph()
        graph.organization["id"] = OTHER_ROLE
        scenarios.append(graph)
        graph = FakeGraph()
        graph.organization["verifiedDomains"][0]["type"] = "Federated"
        scenarios.append(graph)
        graph = FakeGraph()
        graph.service["appOwnerOrganizationId"] = OTHER_ROLE
        scenarios.append(graph)
        graph = FakeGraph()
        graph.application["signInAudience"] = "AzureADMultipleOrgs"
        scenarios.append(graph)
        graph = FakeGraph()
        graph.service["appRoles"][0]["isEnabled"] = False
        scenarios.append(graph)
        graph = FakeGraph()
        graph.service["appRoles"][0]["allowedMemberTypes"] = ["Application"]
        scenarios.append(graph)
        graph = FakeGraph()
        graph.service["appRoles"].append({"id": ROLE_ID, "value": "Another.Role"})
        scenarios.append(graph)
        for graph in scenarios:
            with (
                self.subTest(service=graph.service),
                self.assertRaises(reviewer.ReviewerError),
            ):
                self.execute(
                    graph,
                    self.target,
                    Mock(side_effect=AssertionError("password")),
                )
            self.assertEqual(graph.posts, [])

    def test_other_or_duplicate_api_assignments_are_not_changed(self):
        for grants in (
            [assignment(role_id=OTHER_ROLE)],
            [assignment(principal_id=OTHER_ROLE, principalType="Group")],
            [assignment(), assignment()],
        ):
            graph = FakeGraph(user(REVIEWER, UPN))
            graph.grants = grants
            with self.subTest(grants=grants), self.assertRaises(reviewer.ReviewerError):
                self.execute(
                    graph,
                    replace(self.target, expected_reviewer_id=REVIEWER),
                    Mock(side_effect=AssertionError("password")),
                )
            self.assertEqual(graph.posts, [])

    def test_ambiguous_assignment_write_is_not_replayed(self):
        graph = FakeGraph(user(REVIEWER, UPN))
        original_post = graph.post

        def accepted_then_disconnected(path, body):
            original_post(path, body)
            raise reviewer.GraphError("The write outcome is unknown.")

        graph.post = Mock(side_effect=accepted_then_disconnected)
        target = replace(self.target, expected_reviewer_id=REVIEWER)
        path = Path(self.temporary.name) / "ambiguous-assignment.json"
        with self.assertRaises(reviewer.GraphError):
            self.execute(graph, target, lambda: "unused", path)
        self.assertEqual(graph.post.call_count, 1)
        self.assertEqual(
            self.execute(graph, target, lambda: "unused", path),
            ("existing", "existing", REVIEWER),
        )
        self.assertEqual(graph.post.call_count, 1)

    def test_unobserved_ambiguous_write_cannot_be_replayed(self):
        graph = FakeGraph(user(REVIEWER, UPN))
        graph.post = Mock(
            side_effect=reviewer.GraphError("The write outcome is unknown.")
        )
        target = replace(self.target, expected_reviewer_id=REVIEWER)
        path = Path(self.temporary.name) / "unobserved-assignment.json"
        with self.assertRaises(reviewer.GraphError):
            self.execute(graph, target, lambda: "unused", path)
        with self.assertRaisesRegex(reviewer.ReviewerError, "not safely repeatable"):
            self.execute(graph, target, lambda: "unused", path)
        self.assertEqual(graph.post.call_count, 1)
        with reviewer.ReviewerJournal(path, target) as journal:
            with self.assertRaisesRegex(
                reviewer.ReviewerError, "not safely repeatable"
            ):
                reviewer.reconcile(
                    graph,
                    self.spec,
                    target,
                    journal,
                    lambda: "unused",
                    lambda _: None,
                    confirm_removed_assignment=True,
                )
        self.assertEqual(graph.post.call_count, 1)

    def test_exact_resource_receipt_confirms_despite_stale_user_assignment_index(self):
        graph = FakeGraph(user(REVIEWER, UPN))
        collection = graph.collection
        graph.collection = Mock(
            side_effect=lambda path: []
            if "/appRoleAssignments?" in path
            else collection(path)
        )
        graph.get = Mock(wraps=graph.get)
        target = replace(self.target, expected_reviewer_id=REVIEWER)
        path = Path(self.temporary.name) / "stale-index.json"
        self.assertEqual(
            self.execute(graph, target, lambda: "unused", path),
            ("existing", "created", REVIEWER),
        )
        receipt_path = graph.get.call_args.args[0]
        self.assertEqual(
            urlsplit(receipt_path).path,
            f"/servicePrincipals/{SERVICE}/appRoleAssignedTo/{ASSIGNMENT_ID}",
        )
        self.assertEqual(
            parse_qs(urlsplit(receipt_path).query)["$select"],
            ["id,principalId,resourceId,appRoleId,principalType"],
        )
        self.assertEqual(
            json.loads(path.read_text(encoding="utf-8"))["assignment"]["status"],
            "confirmed",
        )
        self.assertEqual(len(graph.posts), 1)

    def test_invalid_assignment_receipts_remain_pending_and_cannot_be_replayed(self):
        invalid_receipts = [
            None,
            [],
            {},
            *(
                {key: value for key, value in assignment().items() if key != field}
                for field in assignment()
            ),
            *(assignment(**{field: None}) for field in assignment()),
            *(assignment(id=value) for value in ("", "../escape", "a?b", "a" * 257)),
            assignment(id="different-receipt"),
            assignment(principal_id=REQUESTER),
            assignment(resourceId=OTHER_ROLE),
            assignment(role_id=OTHER_ROLE),
            assignment(principalType="Group"),
        ]
        for stage in ("post", "get"):
            for index, invalid in enumerate(invalid_receipts):
                if stage == "post" and invalid == assignment(id="different-receipt"):
                    continue
                with self.subTest(stage=stage, invalid=invalid):
                    graph = FakeGraph(user(REVIEWER, UPN))
                    target = replace(self.target, expected_reviewer_id=REVIEWER)
                    path = Path(self.temporary.name) / f"{stage}-{index}.json"
                    post, get, collection = graph.post, graph.get, graph.collection

                    def response(route, body):
                        post(route, body)
                        return invalid if stage == "post" else assignment()

                    graph.post = Mock(side_effect=response)
                    graph.get = Mock(
                        side_effect=lambda route: invalid
                        if "/appRoleAssignedTo/" in route
                        else get(route)
                    )
                    graph.collection = Mock(
                        side_effect=lambda route: []
                        if "/appRoleAssignments?" in route
                        else collection(route)
                    )
                    with self.assertRaisesRegex(
                        reviewer.ReviewerError,
                        "^The assignment receipt could not be verified; inspect before retrying.$",
                    ):
                        self.execute(graph, target, lambda: "unused", path)
                    self.assertEqual(
                        json.loads(path.read_text(encoding="utf-8"))["assignment"][
                            "status"
                        ],
                        "pending",
                    )
                    if stage == "post":
                        self.assertFalse(
                            any(
                                "/appRoleAssignedTo/" in call.args[0]
                                for call in graph.get.call_args_list
                            )
                        )
                    with self.assertRaisesRegex(
                        reviewer.ReviewerError, "not safely repeatable"
                    ):
                        self.execute(graph, target, lambda: "unused", path)
                    self.assertEqual(graph.post.call_count, 1)

    def test_unobservable_resource_receipt_remains_pending_without_replay(self):
        graph = FakeGraph(user(REVIEWER, UPN))
        get, collection = graph.get, graph.collection

        def missing_receipt(route):
            if "/appRoleAssignedTo/" in route:
                raise reviewer.GraphError("Not found", 404)
            return get(route)

        graph.get = Mock(side_effect=missing_receipt)
        graph.collection = Mock(
            side_effect=lambda route: []
            if "/appRoleAssignments?" in route
            else collection(route)
        )
        target = replace(self.target, expected_reviewer_id=REVIEWER)
        path = Path(self.temporary.name) / "missing-receipt.json"
        with self.assertRaisesRegex(
            reviewer.ReviewerError,
            "^The assignment was accepted but not yet observable; inspect before retrying.$",
        ):
            self.execute(graph, target, lambda: "unused", path)
        self.assertEqual(
            sum(
                "/appRoleAssignedTo/" in call.args[0]
                for call in graph.get.call_args_list
            ),
            5,
        )
        self.assertEqual(
            json.loads(path.read_text(encoding="utf-8"))["assignment"]["status"],
            "pending",
        )
        with self.assertRaisesRegex(reviewer.ReviewerError, "not safely repeatable"):
            self.execute(graph, target, lambda: "unused", path)
        self.assertEqual(len(graph.posts), 1)

    def test_removed_confirmed_assignment_requires_explicit_reconciliation(self):
        graph = FakeGraph(user(REVIEWER, UPN))
        target = replace(self.target, expected_reviewer_id=REVIEWER)
        path = Path(self.temporary.name) / "removed-assignment.json"
        self.assertEqual(
            self.execute(graph, target, lambda: "unused", path),
            ("existing", "created", REVIEWER),
        )
        graph.grants.clear()
        with self.assertRaisesRegex(reviewer.ReviewerError, "not safely repeatable"):
            self.execute(graph, target, lambda: "unused", path)
        self.assertEqual(len(graph.posts), 1)
        with reviewer.ReviewerJournal(path, target) as journal:
            result = reviewer.reconcile(
                graph,
                self.spec,
                target,
                journal,
                Mock(side_effect=AssertionError("password reset attempted")),
                lambda _: None,
                confirm_removed_assignment=True,
            )
        self.assertEqual(result, ("existing", "created", REVIEWER))
        self.assertEqual(len(graph.posts), 2)

    def test_rejected_user_creation_can_be_retried_without_replaying_unknown_writes(
        self,
    ):
        graph = FakeGraph()
        post = graph.post
        path = Path(self.temporary.name) / "rejected-user.json"
        request_id = "80000000-0000-4000-8000-000000000008"
        password = secrets.token_urlsafe(24)
        client = reviewer.GraphClient("synthetic-token")
        client._opener = Mock()
        client._opener.open.side_effect = HTTPError(
            "https://graph.microsoft.com/v1.0/users",
            400,
            "error",
            {"request-id": request_id},
            io.BytesIO(password.encode()),
        )
        graph.post = client.post
        with self.assertRaises(reviewer.GraphError) as caught:
            self.execute(graph, self.target, lambda: password, path)
        journal_contents = path.read_text(encoding="utf-8")
        journal_data = json.loads(journal_contents)
        self.assertEqual(journal_data["schema_version"], "2")
        record = journal_data["user"]
        self.assertEqual(record["status"], "rejected")
        self.assertEqual(record["request_id"], request_id)
        self.assertNotIn(password, journal_contents)
        self.assertNotIn(password, str(caught.exception))
        with reviewer.ReviewerJournal(path, self.target):
            pass
        graph.post = post
        self.assertEqual(
            self.execute(graph, self.target, lambda: secrets.token_urlsafe(24), path),
            ("created", "created", REVIEWER),
        )

        unknown = FakeGraph()
        unknown.post = Mock(side_effect=reviewer.GraphError("unknown"))
        unknown_path = Path(self.temporary.name) / "unknown-user.json"
        with self.assertRaises(reviewer.GraphError):
            self.execute(
                unknown, self.target, lambda: secrets.token_urlsafe(24), unknown_path
            )
        unused_password = Mock(side_effect=AssertionError("password prompt repeated"))
        with self.assertRaisesRegex(reviewer.ReviewerError, "not safely repeatable"):
            self.execute(unknown, self.target, unused_password, unknown_path)
        unused_password.assert_not_called()
        self.assertEqual(unknown.post.call_count, 1)

    def test_rejected_journal_rejects_malformed_request_id(self):
        graph = FakeGraph()
        path = Path(self.temporary.name) / "malformed-request-id.json"
        graph.post = Mock(side_effect=reviewer.GraphError("rejected", 400))
        with self.assertRaises(reviewer.GraphError):
            self.execute(graph, self.target, lambda: secrets.token_urlsafe(24), path)
        data = json.loads(path.read_text(encoding="utf-8"))
        data["schema_version"] = "2"
        for invalid in (None, "not-a-guid", "00000000-0000-0000-0000-000000000000"):
            with self.subTest(invalid=invalid):
                data["user"]["request_id"] = invalid
                path.write_text(json.dumps(data), encoding="utf-8")
                with self.assertRaisesRegex(
                    reviewer.ReviewerError, "invalid operation"
                ):
                    with reviewer.ReviewerJournal(path, self.target):
                        pass
        data["schema_version"] = "1"
        data["user"]["request_id"] = "80000000-0000-4000-8000-000000000008"
        path.write_text(json.dumps(data), encoding="utf-8")
        with self.assertRaisesRegex(reviewer.ReviewerError, "invalid operation"):
            with reviewer.ReviewerJournal(path, self.target):
                pass

    def test_partial_user_creation_never_repeats_a_pending_assignment(self):
        graph = FakeGraph()
        original_post = graph.post
        path = Path(self.temporary.name) / "partial.json"

        def fail_assignment(url, body):
            if url != "/users":
                raise reviewer.GraphError("The assignment outcome is unknown.")
            return original_post(url, body)

        graph.post = Mock(side_effect=fail_assignment)
        with self.assertRaises(reviewer.GraphError):
            self.execute(graph, self.target, lambda: secrets.token_urlsafe(24), path)
        self.assertIsNotNone(graph.reviewer)
        self.assertEqual(graph.post.call_count, 2)
        adopted = replace(self.target, expected_reviewer_id=REVIEWER)
        password = Mock(side_effect=AssertionError("password reset attempted"))
        with self.assertRaisesRegex(reviewer.ReviewerError, "not safely repeatable"):
            self.execute(graph, adopted, password, path)
        password.assert_not_called()
        self.assertEqual(graph.post.call_count, 2)

    def test_ambiguous_user_creation_is_adopted_only_with_exact_id(self):
        graph = FakeGraph()
        original_post = graph.post
        secret = secrets.token_urlsafe(24)
        path = Path(self.temporary.name) / "ambiguous-user.json"

        def accepted_then_disconnected(url, body):
            original_post(url, body)
            raise reviewer.GraphError("The write outcome is unknown.")

        graph.post = Mock(side_effect=accepted_then_disconnected)
        with self.assertRaises(reviewer.GraphError):
            self.execute(graph, self.target, lambda: secret, path)
        with self.assertRaisesRegex(reviewer.ReviewerError, "independently verified"):
            self.execute(graph, self.target, lambda: secret, path)
        graph.post = original_post
        adopted = replace(self.target, expected_reviewer_id=REVIEWER)
        self.assertEqual(
            self.execute(
                graph, adopted, Mock(side_effect=AssertionError("password")), path
            ),
            ("existing", "created", REVIEWER),
        )
        self.assertEqual(sum(url == "/users" for url, _ in graph.posts), 1)
        self.assertNotIn(secret, path.read_text(encoding="utf-8"))

    def test_journal_prevents_concurrent_writers(self):
        path = Path(self.temporary.name) / "locked.json"
        with reviewer.ReviewerJournal(path, self.target):
            with self.assertRaisesRegex(reviewer.ReviewerError, "locked"):
                with reviewer.ReviewerJournal(path, self.target):
                    self.fail("A second writer acquired the journal.")

    def test_journal_rejects_a_different_target_and_symbolic_link(self):
        path = Path(self.temporary.name) / "bound.json"
        with reviewer.ReviewerJournal(path, self.target):
            pass
        different_requester = replace(self.target, requester_id=OTHER_ROLE)
        with reviewer.ReviewerJournal(path, different_requester):
            pass
        different = replace(self.target, api_client_id=OTHER_ROLE)
        with self.assertRaisesRegex(reviewer.ReviewerError, "does not match"):
            with reviewer.ReviewerJournal(path, different):
                self.fail("A different target reused the journal.")
        link = Path(self.temporary.name) / "link.json"
        link.symlink_to(path)
        with self.assertRaisesRegex(reviewer.ReviewerError, "symbolic link"):
            reviewer.ReviewerJournal(link, self.target)
        with self.assertRaisesRegex(reviewer.ReviewerError, "outside the project"):
            reviewer.ReviewerJournal(
                SCRIPT.parents[2] / "reviewer-journal.json", self.target
            )

    def test_cancelled_password_prompt_does_not_claim_user_creation(self):
        graph = FakeGraph()
        path = Path(self.temporary.name) / "cancelled.json"
        with self.assertRaises(reviewer.ReviewerError):
            self.execute(
                graph,
                self.target,
                Mock(side_effect=reviewer.ReviewerError("cancelled")),
                path,
            )
        self.assertEqual(json.loads(path.read_text(encoding="utf-8"))["user"], None)
        self.assertEqual(graph.posts, [])

    def test_password_prompt_refuses_getpass_echo_fallback(self):
        fallback = Mock(return_value=secrets.token_urlsafe(24))

        def warn_before_echo(_prompt):
            warnings.warn(
                "Password input may be echoed", reviewer.getpass.GetPassWarning
            )
            return fallback()

        with (
            patch.object(reviewer.sys, "stdin", Mock(isatty=Mock(return_value=True))),
            patch.object(reviewer.sys, "stderr", Mock(isatty=Mock(return_value=True))),
            patch.object(reviewer.getpass, "getpass", side_effect=warn_before_echo),
            self.assertRaisesRegex(reviewer.ReviewerError, "echo"),
        ):
            reviewer.prompt_password()
        fallback.assert_not_called()

    def test_graph_errors_do_not_expose_request_or_response_secrets(self):
        secret = secrets.token_urlsafe(24)
        request_id = "80000000-0000-4000-8000-000000000008"
        client = reviewer.GraphClient(secrets.token_urlsafe(24))
        client._opener = Mock()
        client._opener.open.side_effect = HTTPError(
            "https://graph.microsoft.com/v1.0/users",
            400,
            "error",
            {"request-id": request_id},
            io.BytesIO(secret.encode()),
        )
        with self.assertRaises(reviewer.GraphError) as caught:
            client.post("/users", {"passwordProfile": {"password": secret}})
        self.assertNotIn(secret, str(caught.exception))
        self.assertNotIn(request_id, str(caught.exception))
        self.assertEqual(caught.exception.request_id, request_id)
        self.assertEqual(client._opener.open.call_count, 1)

    def test_graph_rejects_untrusted_request_id_header(self):
        client = reviewer.GraphClient("synthetic-token")
        client._opener = Mock()
        client._opener.open.side_effect = HTTPError(
            "https://graph.microsoft.com/v1.0/users",
            400,
            "error",
            {"request-id": "sensitive-or-invalid"},
            io.BytesIO(b""),
        )
        with self.assertRaises(reviewer.GraphError) as caught:
            client.post("/users", {})
        self.assertIsNone(caught.exception.request_id)
        self.assertNotIn("sensitive-or-invalid", str(caught.exception))

    def test_graph_rejections_give_fixed_remediation_without_echoing_details(self):
        secret = secrets.token_urlsafe(24)
        examples = (
            (
                400,
                "The specified password does not comply with password complexity requirements.",
                "password_policy",
            ),
            (
                400,
                "Another object with the same value for property userPrincipalName already exists.",
                "duplicate_user",
            ),
            (
                400,
                "The domain portion of the userPrincipalName property is invalid.",
                "upn_domain",
            ),
            (
                403,
                "Insufficient privileges to complete the operation.",
                "authorization",
            ),
            (401, "Access token is expired.", "authentication"),
            (400, "An unknown validation failed.", "unclassified"),
        )
        for status, message, reason in examples:
            with self.subTest(reason=reason):
                client = reviewer.GraphClient("synthetic-token")
                client._opener = Mock()
                client._opener.open.side_effect = HTTPError(
                    "https://graph.microsoft.com/v1.0/users",
                    status,
                    "error",
                    {},
                    io.BytesIO(
                        json.dumps(
                            {"error": {"message": f"{message} {secret} {UPN}"}}
                        ).encode()
                    ),
                )
                with self.assertRaises(reviewer.GraphError) as caught:
                    client.post("/users", {"passwordProfile": {"password": secret}})
                self.assertEqual(caught.exception.reason_code, reason)
                self.assertIn(f"({reason})", str(caught.exception))
                self.assertNotIn(secret, str(caught.exception))
                self.assertNotIn(UPN, str(caught.exception))
                self.assertEqual(client._opener.open.call_count, 1)

    def test_graph_body_request_id_is_private_and_never_retains_secret_matches(self):
        request_id = "80000000-0000-4000-8000-000000000008"
        for password in (secrets.token_urlsafe(24), request_id.replace("-", "")):
            with self.subTest(matches_secret=password == request_id.replace("-", "")):
                client = reviewer.GraphClient("synthetic-token")
                client._opener = Mock()
                client._opener.open.side_effect = HTTPError(
                    "https://graph.microsoft.com/v1.0/users",
                    400,
                    "error",
                    {},
                    io.BytesIO(
                        json.dumps(
                            {"error": {"innerError": {"request-id": request_id}}}
                        ).encode()
                    ),
                )
                with self.assertRaises(reviewer.GraphError) as caught:
                    client.post("/users", {"passwordProfile": {"password": password}})
                self.assertEqual(
                    caught.exception.request_id,
                    None if password == request_id.replace("-", "") else request_id,
                )
                self.assertNotIn(request_id, str(caught.exception))

    def test_graph_oversized_error_is_unclassified_and_response_is_closed(self):
        client = reviewer.GraphClient("synthetic-token")
        client._opener = Mock()
        body = io.BytesIO(b"x" * (reviewer.MAX_RESPONSE_BYTES + 2))
        client._opener.open.side_effect = HTTPError(
            "https://graph.microsoft.com/v1.0/users",
            400,
            "error",
            {},
            body,
        )
        with self.assertRaises(reviewer.GraphError) as caught:
            client.post("/users", {})
        self.assertEqual(caught.exception.reason_code, "unclassified")
        self.assertTrue(body.closed)

    def test_graph_does_not_retain_request_id_matching_a_secret(self):
        request_id = "80000000-0000-4000-8000-000000000008"
        for token, password in (
            ("synthetic-token", request_id.replace("-", "")),
            (f"synthetic-token-{request_id}", "synthetic-password"),
        ):
            with self.subTest(token_has_id=request_id in token):
                client = reviewer.GraphClient(token)
                client._opener = Mock()
                client._opener.open.side_effect = HTTPError(
                    "https://graph.microsoft.com/v1.0/users",
                    400,
                    "error",
                    {"request-id": request_id},
                    io.BytesIO(b""),
                )
                with self.assertRaises(reviewer.GraphError) as caught:
                    client.post("/users", {"passwordProfile": {"password": password}})
                self.assertIsNone(caught.exception.request_id)

    def test_graph_user_password_is_only_in_the_request_body(self):
        secret = secrets.token_urlsafe(24)
        client = reviewer.GraphClient("synthetic-token")
        client._opener = Mock()
        client._opener.open.return_value = io.BytesIO(b'{"id":"synthetic"}')
        client.post("/users", {"passwordProfile": {"password": secret}})
        request = client._opener.open.call_args.args[0]
        self.assertEqual(
            json.loads(request.data)["passwordProfile"]["password"], secret
        )
        self.assertNotIn(secret, request.full_url)
        self.assertNotIn(secret, repr(request.header_items()))

    def test_pagination_rejects_an_untrusted_next_link(self):
        client = reviewer.GraphClient("synthetic-token")
        client.get = Mock(
            return_value={
                "value": [],
                "@odata.count": 0,
                "@odata.nextLink": "https://example.invalid/v1.0/users?next=1",
            }
        )
        with self.assertRaises(reviewer.ReviewerError):
            client.collection(f"/users/{REVIEWER}/appRoleAssignments?$count=true")
        self.assertEqual(client.get.call_count, 1)

    def test_assignment_reads_use_advanced_query_on_each_page_and_require_count(self):
        client = reviewer.GraphClient("synthetic-token")
        client._opener = Mock()
        next_url = (
            f"https://graph.microsoft.com/v1.0/users/{REVIEWER}"
            "/appRoleAssignments?$count=true&$skiptoken=next"
        )
        client._opener.open.side_effect = [
            io.BytesIO(
                json.dumps(
                    {
                        "value": [assignment()],
                        "@odata.count": 2,
                        "@odata.nextLink": next_url,
                    }
                ).encode()
            ),
            io.BytesIO(
                json.dumps({"value": [assignment(role_id=OTHER_ROLE)]}).encode()
            ),
        ]
        with self.assertRaisesRegex(reviewer.ReviewerError, "another or inherited"):
            reviewer.assignments(client, REVIEWER, SERVICE, ROLE_ID)
        calls = client._opener.open.call_args_list
        self.assertEqual(len(calls), 2)
        first = calls[0].args[0]
        self.assertEqual(
            parse_qs(urlsplit(first.full_url).query).get("$count"), ["true"]
        )
        for call in calls:
            self.assertEqual(call.args[0].get_header("Consistencylevel"), "eventual")

        client._opener.open.side_effect = [
            io.BytesIO(json.dumps({"value": []}).encode())
        ]
        with self.assertRaisesRegex(reviewer.GraphError, "count"):
            reviewer.assignments(client, REVIEWER, SERVICE, ROLE_ID)
        client._opener.open.side_effect = [
            io.BytesIO(json.dumps({"value": [], "@odata.count": 1}).encode())
        ]
        with self.assertRaisesRegex(reviewer.GraphError, "incomplete"):
            reviewer.assignments(client, REVIEWER, SERVICE, ROLE_ID)

    def test_graph_client_rejects_unrelated_writes_before_network(self):
        client = reviewer.GraphClient("synthetic-token")
        client._opener = Mock()
        for method, path in (
            ("PATCH", f"/users/{REVIEWER}"),
            ("POST", "/applications"),
            ("DELETE", f"/users/{REVIEWER}"),
        ):
            with self.subTest(method=method), self.assertRaises(reviewer.ReviewerError):
                client.request(method, path, {})
        client._opener.open.assert_not_called()

    def test_failed_network_write_has_an_explicit_unknown_outcome(self):
        client = reviewer.GraphClient("synthetic-token")
        client._opener = Mock()
        client._opener.open.side_effect = URLError("unavailable")
        with self.assertRaisesRegex(reviewer.GraphError, "unknown outcome"):
            client.post("/users", {})
        self.assertEqual(client._opener.open.call_count, 1)


if __name__ == "__main__":
    unittest.main()
