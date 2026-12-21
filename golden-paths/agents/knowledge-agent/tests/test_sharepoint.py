import hashlib
import json
import runpy
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import Mock, patch

from knowledge_agent.sharepoint import Preparation, PreparationError


class FixturePreparationTests(TestCase):
    def setUp(self) -> None:
        self.directory = TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        self.state = Path(self.directory.name) / "fixture.json"
        self.config = {
            "fixture_id": "10000000-0000-4000-8000-000000000001",
            "site_id": "synthetic-site",
            "sharepoint_host": "synthetic.sharepoint.com",
            "primary_object_id": "20000000-0000-4000-8000-000000000002",
            "employee_a_object_id": "30000000-0000-4000-8000-000000000003",
            "employee_b_object_id": "40000000-0000-4000-8000-000000000004",
        }
        self.graph = Mock()
        self.graph.get.side_effect = [
            {"id": self.config["primary_object_id"]},
            {"webUrl": "https://synthetic.sharepoint.com/"},
            {"value": []},
        ]

    def test_wrong_operator_stops_before_writes(self) -> None:
        self.graph.get.side_effect = [
            {"id": self.config["employee_a_object_id"]},
            {"webUrl": "https://synthetic.sharepoint.com/"},
        ]
        with self.assertRaises(PreparationError):
            Preparation(self.graph, self.config, self.state).libraries()
        self.graph.write.assert_not_called()

    def test_unowned_name_collision_is_not_adopted(self) -> None:
        self.graph.get.side_effect = [
            {"id": self.config["primary_object_id"]},
            {"webUrl": "https://synthetic.sharepoint.com/"},
            {
                "value": [
                    {
                        "id": "unowned",
                        "displayName": f"KnowledgeAgent-HR-{self.config['fixture_id']}",
                    }
                ]
            },
        ]
        with self.assertRaises(PreparationError):
            Preparation(self.graph, self.config, self.state).libraries()
        self.graph.write.assert_not_called()

    def test_uncertain_create_persists_intent_and_never_replays(self) -> None:
        self.graph.write.side_effect = PreparationError("Unconfirmed")
        preparation = Preparation(self.graph, self.config, self.state)
        with self.assertRaises(PreparationError):
            preparation.libraries()
        state = json.loads(self.state.read_text())
        self.assertEqual(state["operations"]["library:HR"]["status"], "pending")
        self.graph.reset_mock()
        self.graph.get.side_effect = [
            {"id": self.config["primary_object_id"]},
            {"webUrl": "https://synthetic.sharepoint.com/"},
            {"value": []},
        ]
        with self.assertRaisesRegex(PreparationError, "no automatic replay"):
            Preparation(self.graph, self.config, self.state).libraries()
        self.graph.write.assert_not_called()

    def test_confirmed_effect_is_not_reapplied_and_config_cannot_change(self) -> None:
        self.graph.write.return_value = {"id": "new-library"}
        preparation = Preparation(self.graph, self.config, self.state)
        self.assertEqual(
            preparation.effect("one", "POST", "/sites/site/lists", b"{}"), {"id": "new-library"}
        )
        Preparation(self.graph, self.config, self.state).effect(
            "one", "POST", "/sites/site/lists", b"{}"
        )
        self.graph.write.assert_called_once()
        changed = {**self.config, "site_id": "different-site"}
        with self.assertRaisesRegex(PreparationError, "different configuration"):
            Preparation(self.graph, changed, self.state)

    def test_acl_request_is_bound_to_agreed_people_not_email_invitations(self) -> None:
        def receipt(method: str, path: str, payload: bytes, content_type: str) -> dict:
            body = json.loads(payload)
            return {
                "value": [
                    {
                        "id": "grant",
                        "roles": body["roles"],
                        "grantedToV2": {"user": {"id": recipient["objectId"]}},
                    }
                    for recipient in body["recipients"]
                ]
            }

        self.graph.write.side_effect = receipt
        preparation = Preparation(self.graph, self.config, self.state)
        preparation.invite("acl", "/sites/site/lists/list/drive/root", "HR")
        first = json.loads(self.graph.write.call_args_list[0].args[2])
        self.assertEqual(first["recipients"], [{"objectId": self.config["primary_object_id"]}])
        self.assertEqual(first["roles"], ["write"])
        body = json.loads(self.graph.write.call_args_list[1].args[2])
        self.assertEqual(
            body["recipients"],
            [{"objectId": self.config["employee_a_object_id"]}],
        )
        self.assertEqual(body["roles"], ["read"])
        self.assertFalse(body["retainInheritedPermissions"])
        self.assertFalse(body["sendInvitation"])

    def test_empty_or_partial_permission_receipt_is_not_success(self) -> None:
        self.graph.write.return_value = {"value": [{"error": {"code": "denied"}}]}
        preparation = Preparation(self.graph, self.config, self.state)
        with self.assertRaises(PreparationError):
            preparation.invite("acl", "/sites/site/lists/list/drive/root", "HR")
        self.assertEqual(
            json.loads(self.state.read_text())["operations"]["acl:operator"]["status"], "pending"
        )

    def test_missing_employee_receipt_stops_before_upload(self) -> None:
        corpus = Path(self.directory.name) / "corpus"
        corpus.mkdir()
        data = b"synthetic fixture bytes"
        (corpus / "hr.pdf").write_bytes(data)
        (corpus / "manifest.json").write_text(
            json.dumps(
                {
                    "documents": [
                        {
                            "name": "hr.pdf",
                            "department": "HR",
                            "output_sha256": hashlib.sha256(data).hexdigest(),
                        }
                    ]
                }
            )
        )
        self.graph.write.side_effect = [
            {
                "value": [
                    {
                        "id": "operator",
                        "roles": ["write"],
                        "grantedToV2": {"user": {"id": self.config["primary_object_id"]}},
                    }
                ]
            },
            {
                "value": [
                    {
                        "id": "wrong-person",
                        "roles": ["read"],
                        "grantedToV2": {"user": {"id": self.config["primary_object_id"]}},
                    }
                ]
            },
        ]
        preparation = Preparation(self.graph, self.config, self.state)
        with patch.object(preparation, "libraries", return_value={"HR": "list"}):
            with self.assertRaisesRegex(PreparationError, "recipients differ"):
                preparation.upload(corpus)
        self.assertFalse(any(call.args[0] == "PUT" for call in self.graph.write.call_args_list))
        state = json.loads(self.state.read_text())
        self.assertEqual(state["operations"]["library-acl:HR:readers"]["status"], "pending")

    def test_private_paths_reject_sibling_inside_linked_worktree(self) -> None:
        checkout = Path(self.directory.name) / "checkout"
        tools = checkout / "agents" / "knowledge" / "tools"
        tools.mkdir(parents=True)
        (checkout / ".git").write_text("gitdir: synthetic-linked-worktree")
        original = Path(__file__).parent.parent / "tools" / "provision_sharepoint.py"
        script = tools / original.name
        script.write_bytes(original.read_bytes())
        with patch(
            "sys.argv",
            [
                str(script),
                "--config",
                str(checkout / "private-config.json"),
                "--state",
                str(checkout / "private-state.json"),
            ],
        ):
            with self.assertRaisesRegex(ValueError, "outside the entire checkout"):
                runpy.run_path(str(script), run_name="__main__")
