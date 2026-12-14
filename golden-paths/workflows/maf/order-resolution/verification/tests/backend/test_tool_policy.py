import hashlib
import unittest
from dataclasses import FrozenInstanceError
from pathlib import Path

from app.order_resolution.tool_policy import (
    PolicyError,
    load_policy_bytes,
    load_policy_path,
)

ASSET = (
    Path(__file__).resolve().parents[3] / "backend" / "app/order_resolution/assets/order-tools.yaml"
)


class ToolPolicyTests(unittest.TestCase):
    def setUp(self):
        self.data = ASSET.read_bytes()
        self.policy = load_policy_bytes(self.data)

    def test_role_matrix_and_unrelated_roles(self):
        cases = [
            ("get_order_summary", ["Workflow.User", "Order.Support"], True),
            ("get_payment_summary", ["Workflow.User", "Order.Support"], False),
            ("get_order_summary", ["Order.Supervisor"], True),
            ("get_payment_summary", ["Order.Supervisor"], True),
            ("get_order_summary", ["Workflow.User"], False),
            ("get_payment_summary", [], False),
            ("get_payment_summary", ["Order.Unknown"], False),
            ("get_payment_summary", ["Order.Unknown", "Order.Supervisor"], True),
            ("unknown_tool", ["Order.Supervisor"], False),
        ]
        for tool, roles, expected in cases:
            with self.subTest(tool=tool, roles=roles):
                self.assertEqual(self.policy.authorize(tool, roles), expected)

    def test_malformed_runtime_arguments_fail_closed(self):
        for roles in (
            None,
            "Order.Supervisor",
            b"Order.Supervisor",
            {"Order.Supervisor": True},
            [None],
        ):
            with self.subTest(roles=roles):
                self.assertFalse(self.policy.authorize("get_payment_summary", roles))
        self.assertFalse(self.policy.authorize(None, ["Order.Supervisor"]))

    def test_path_digest_and_snapshot_agreement(self):
        path_policy = load_policy_path(ASSET)
        digest = "sha256:" + hashlib.sha256(self.data).hexdigest()
        self.assertEqual(path_policy, self.policy)
        self.assertEqual(path_policy.version, "1")
        self.assertEqual(path_policy.digest, digest)
        self.assertTrue(path_policy.matches("1", digest))
        self.assertTrue(
            path_policy.authorize(
                "get_order_summary",
                ["Order.Support"],
                expected_version="1",
                expected_digest=digest,
            )
        )
        for version, peer_digest in [
            ("2", digest),
            ("1", "sha256:" + "0" * 64),
            (None, digest),
            ("1", None),
        ]:
            with self.subTest(version=version, digest=peer_digest):
                self.assertFalse(
                    path_policy.authorize(
                        "get_order_summary",
                        ["Order.Support"],
                        expected_version=version,
                        expected_digest=peer_digest,
                    )
                )
        self.assertNotEqual(load_policy_bytes(self.data + b"\n").digest, digest)
        with self.assertRaises(FrozenInstanceError):
            path_policy.version = "2"
        with self.assertRaises(FileNotFoundError):
            load_policy_path(ASSET.parent / "missing.yaml")

    def test_empty_permissions_and_restrictive_subsets_deny(self):
        empty = self.data.replace(b"[Order.Support, Order.Supervisor]", b"[]")
        empty = empty.replace(b"[Order.Supervisor]", b"[]")
        policy = load_policy_bytes(empty)
        self.assertFalse(
            policy.authorize("get_order_summary", ["Order.Support", "Order.Supervisor"])
        )
        self.assertFalse(policy.authorize("get_payment_summary", ["Order.Supervisor"]))
        reduced = load_policy_bytes(
            self.data.replace(b"[Order.Support, Order.Supervisor]", b"[Order.Support]")
        )
        self.assertFalse(reduced.authorize("get_order_summary", ["Order.Supervisor"]))

    def test_invalid_policy_is_rejected(self):
        invalid = {
            "empty": b"",
            "invalid utf8": b"\xff",
            "oversize": b" " * 65537,
            "not a mapping": b"[]",
            "syntax": b"tools: [",
            "multiple documents": self.data + b"---\n{}\n",
            "duplicate root": self.data + b"policy_id: order-read-tools\n",
            "duplicate tool": self.data + b"  get_order_summary:\n    allowed_roles: []\n",
            "duplicate field": self.data.replace(
                b"allowed_roles: [Order.Supervisor]",
                b"allowed_roles: [Order.Supervisor]\n    allowed_roles: []",
            ),
            "unknown root": self.data + b"extra: true\n",
            "missing root": self.data.replace(b"default_effect: deny\n", b""),
            "unknown tool": self.data + b"  other:\n    allowed_roles: []\n",
            "missing tool": self.data.replace(
                b"  get_payment_summary:\n    allowed_roles: [Order.Supervisor]\n", b""
            ),
            "unknown tool field": self.data.replace(
                b"  get_payment_summary:\n",
                b"  get_payment_summary:\n    extra: true\n",
            ),
            "unknown role": self.data.replace(b"[Order.Supervisor]", b"[Unknown.Role]"),
            "privilege expansion": self.data.replace(b"[Order.Supervisor]", b"[Order.Support]"),
            "duplicate role": self.data.replace(
                b"[Order.Supervisor]", b"[Order.Supervisor, Order.Supervisor]"
            ),
            "bad role type": self.data.replace(b"[Order.Supervisor]", b"[true]"),
            "not a role list": self.data.replace(b"[Order.Supervisor]", b"Order.Supervisor"),
            "bad schema": self.data.replace(b"schema_version: 1", b"schema_version: 2"),
            "boolean schema": self.data.replace(b"schema_version: 1", b"schema_version: true"),
            "bad version": self.data.replace(b'policy_version: "1"', b'policy_version: "2"'),
            "numeric version": self.data.replace(b'policy_version: "1"', b"policy_version: 1"),
            "bad identity": self.data.replace(b"order-read-tools", b"other"),
            "bad default": self.data.replace(b"default_effect: deny", b"default_effect: allow"),
            "alias": self.data.replace(b"[Order.Supervisor]", b"*roles").replace(
                b"[Order.Support, Order.Supervisor]",
                b"&roles [Order.Support, Order.Supervisor]",
            ),
            "merge key": self.data.replace(
                b"  get_payment_summary:\n", b"  get_payment_summary:\n    <<: {}\n"
            ),
            "unsafe tag": b"!!python/object/apply:os.system ['true']",
            "nonstring key": self.data + b"true: false\n",
        }
        for name, data in invalid.items():
            with self.subTest(name=name), self.assertRaises(PolicyError):
                load_policy_bytes(data)


if __name__ == "__main__":
    unittest.main()
