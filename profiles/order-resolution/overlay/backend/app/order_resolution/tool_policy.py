"""Strict, immutable tool-permission snapshots for the Order Resolution profile.

This evaluator only checks tool roles. Callers must independently authenticate
the principal and authorize the case, tenant, resource, and transport.
"""

from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from hashlib import sha256
from pathlib import Path

import yaml
from yaml.events import AliasEvent
from yaml.nodes import MappingNode, ScalarNode

_MAX_POLICY_BYTES = 65536
_POLICY_ID = "order-read-tools"
_POLICY_VERSION = "1"
_ROLE_CEILINGS = {
    "get_order_summary": frozenset({"Order.Support", "Order.Supervisor"}),
    "get_payment_summary": frozenset({"Order.Supervisor"}),
}
_KNOWN_ROLES = frozenset({"Order.Support", "Order.Supervisor"})


class PolicyError(ValueError):
    """The supplied policy is invalid or unsupported."""


class _StrictLoader(yaml.SafeLoader):
    def compose_node(self, parent, index):
        if self.check_event(AliasEvent):
            raise PolicyError("YAML aliases are not supported.")
        return super().compose_node(parent, index)

    def construct_mapping(self, node, deep=False):
        if not isinstance(node, MappingNode):
            raise PolicyError("Expected a mapping.")
        result = {}
        for key_node, value_node in node.value:
            if not isinstance(key_node, ScalarNode) or key_node.tag != "tag:yaml.org,2002:str":
                raise PolicyError("Policy mapping keys must be strings.")
            key = self.construct_object(key_node, deep=deep)
            if key in result:
                raise PolicyError("Duplicate policy mapping key.")
            result[key] = self.construct_object(value_node, deep=deep)
        return result


def _fields(value: object, expected: frozenset[str]) -> dict:
    if not isinstance(value, dict) or set(value) != expected:
        raise PolicyError("Policy contains missing or unknown fields.")
    return value


@dataclass(frozen=True, slots=True)
class ToolPolicy:
    """Snapshot loaded from a single byte sequence; digest hashes those exact bytes."""

    policy_id: str
    version: str
    digest: str
    _rules: tuple[tuple[str, frozenset[str]], ...]

    def matches(self, version: str | None, digest: str | None) -> bool:
        """Check the separately validated peer's policy version and byte digest."""
        return version == self.version and digest == self.digest

    def authorize(
        self,
        tool: str,
        trusted_roles: Iterable[str],
        *,
        expected_version: str | None = None,
        expected_digest: str | None = None,
    ) -> bool:
        """Return a role decision, optionally requiring both peer snapshot identifiers.

        Roles must originate from a trusted, authenticated authority, never the
        model or unverified transport metadata. Unrelated roles grant nothing.
        """
        if expected_version is not None or expected_digest is not None:
            if not self.matches(expected_version, expected_digest):
                return False
        if not isinstance(tool, str) or isinstance(trusted_roles, (str, bytes, Mapping)):
            return False
        try:
            roles = tuple(trusted_roles)
        except TypeError:
            return False
        if any(not isinstance(role, str) for role in roles):
            return False
        for name, allowed in self._rules:
            if name == tool:
                return bool(allowed.intersection(roles))
        return False


def load_policy_bytes(data: bytes) -> ToolPolicy:
    """Validate UTF-8 YAML and create an immutable snapshot, or raise PolicyError."""
    if not isinstance(data, bytes) or len(data) > _MAX_POLICY_BYTES:
        raise PolicyError("Policy must be bytes no larger than 65536 bytes.")
    try:
        text = data.decode("utf-8")
        document = yaml.load(text, Loader=_StrictLoader)
    except (UnicodeDecodeError, yaml.YAMLError, RecursionError) as exc:
        raise PolicyError("Invalid policy YAML.") from exc

    root = _fields(
        document,
        frozenset({"schema_version", "policy_id", "policy_version", "default_effect", "tools"}),
    )
    if type(root["schema_version"]) is not int or root["schema_version"] != 1:
        raise PolicyError("Unsupported policy schema version.")
    if root["policy_id"] != _POLICY_ID or root["policy_version"] != _POLICY_VERSION:
        raise PolicyError("Unsupported policy identity or version.")
    if root["default_effect"] != "deny":
        raise PolicyError("Policy must default to deny.")

    tools = _fields(root["tools"], frozenset(_ROLE_CEILINGS))
    rules = []
    for tool, ceiling in _ROLE_CEILINGS.items():
        definition = _fields(tools[tool], frozenset({"allowed_roles"}))
        roles = definition["allowed_roles"]
        if (
            not isinstance(roles, list)
            or any(not isinstance(role, str) for role in roles)
            or len(roles) != len(set(roles))
            or not set(roles) <= _KNOWN_ROLES
            or not set(roles) <= ceiling
        ):
            raise PolicyError("Invalid tool role grants.")
        rules.append((tool, frozenset(roles)))

    return ToolPolicy(
        _POLICY_ID, _POLICY_VERSION, "sha256:" + sha256(data).hexdigest(), tuple(rules)
    )


def load_policy_path(path: str | Path) -> ToolPolicy:
    """Load an explicit path once; file access failures propagate to the caller."""
    with Path(path).open("rb") as policy_file:
        return load_policy_bytes(policy_file.read(_MAX_POLICY_BYTES + 1))
