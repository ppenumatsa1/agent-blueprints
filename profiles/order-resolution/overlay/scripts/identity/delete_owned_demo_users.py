#!/usr/bin/env python3
"""Plan or journal soft deletion of explicitly selected, created demo users."""

from __future__ import annotations

import argparse
import base64
import json
import re
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import quote
from urllib.request import Request

import reconcile_reviewer as r


class DeleteClient(r.GraphClient):
    """Keep the reconciler's request allowlist unchanged."""

    def __init__(self, token, source, deletion, aliases):
        super().__init__(token)
        self.source = source
        self.deletion = deletion
        self.aliases = frozenset(aliases)

    def soft_delete(self, alias: str, identifier: str) -> None:
        identifier = r.guid(identifier, "Demo user ID")
        if (
            alias not in self.aliases
            or alias not in r.DEMO_MATRIX
            or self.source.data["users"].get(alias)
            != {"status": "created", "id": identifier}
            or self.deletion.data["users"].get(alias)
            != {"status": "pending", "id": identifier}
        ):
            raise r.ReviewerError("Deletion is outside the selected journal binding.")
        request = Request(
            r.graph_url(f"/users/{identifier}"),
            method="DELETE",
            headers={"Authorization": f"Bearer {self._token}"},
        )
        try:
            with self._opener.open(request, timeout=30) as response:
                status = response.status
                body = response.read(r.MAX_RESPONSE_BYTES + 1)
        except HTTPError as error:
            status = error.code
            error.close()
            raise r.GraphError(
                f"Graph deletion failed with HTTP {status}; outcome requires reconciliation.",
                status,
            ) from None
        except (URLError, TimeoutError, OSError):
            raise r.GraphError(
                "Graph deletion outcome is unknown; do not retry."
            ) from None
        if status != 204 or body:
            raise r.GraphError("Graph deletion outcome is unconfirmed; do not retry.")


def verify_scopes(token: str) -> None:
    # This only rejects insufficient tokens; Graph itself authenticates the token.
    try:
        payload = token.split(".")[1]
        claims = json.loads(
            base64.urlsafe_b64decode(payload + "=" * (-len(payload) % 4))
        )
        scopes = set(claims["scp"].split())
    except (IndexError, KeyError, TypeError, ValueError, AttributeError):
        raise r.ReviewerError("Cannot verify delegated deletion permission.") from None
    if "User.ReadWrite.All" not in scopes:
        raise r.ReviewerError("Required delegated deletion permission is missing.")


class DeleteJournal(r.ReviewerJournal):
    def __init__(
        self, path: Path, tenant: str, api: str, service: str, domain: str, prefix: str
    ):
        super().__init__(
            path, r.Target(tenant, api, tenant, f"{prefix}@{domain}", None)
        )
        self.target_hash = r.fingerprint(
            "demo-delete-1", tenant, api, service, domain, prefix
        )

    def _initial_data(self):
        return {
            "schema_version": "demo-delete-1",
            "target_hash": self.target_hash,
            "users": {},
        }

    def _validate(self):
        data = self.data
        if (
            not isinstance(data, dict)
            or set(data) != {"schema_version", "target_hash", "users"}
            or data["schema_version"] != "demo-delete-1"
            or data["target_hash"] != self.target_hash
            or not isinstance(data["users"], dict)
        ):
            raise r.ReviewerError("Deletion journal target or format is invalid.")
        ids = set()
        for alias, item in data["users"].items():
            if (
                alias not in r.DEMO_MATRIX
                or not isinstance(item, dict)
                or set(item) != {"id", "status"}
                or item["status"] not in ("pending", "confirmed")
            ):
                raise r.ReviewerError("Deletion journal record is invalid.")
            identifier = r.guid(item["id"], "Journal user ID")
            if identifier != item["id"] or identifier in ids:
                raise r.ReviewerError("Deletion journal IDs are invalid.")
            ids.add(identifier)

    def record(self, alias: str, identifier: str, status: str):
        self.data["users"][alias] = {"id": identifier, "status": status}
        self._validate()
        self._save()


def inspect_target(client, tenant, api, service_id, domain):
    orgs = client.collection("/organization?$select=id,verifiedDomains")
    if (
        len(orgs) != 1
        or str(orgs[0].get("id", "")).casefold() != tenant
        or not isinstance(orgs[0].get("verifiedDomains"), list)
        or not any(
            isinstance(d, dict)
            and str(d.get("name", "")).casefold() == domain
            and d.get("type") == "Managed"
            for d in orgs[0]["verifiedDomains"]
        )
    ):
        raise r.ReviewerError("Tenant or managed domain does not match.")
    app = client.get(
        r.selected_path(f"/applications(appId='{api}')", "appId", "signInAudience")
    )
    service = client.get(
        r.selected_path(
            f"/servicePrincipals(appId='{api}')",
            "id",
            "appId",
            "appOwnerOrganizationId",
            "accountEnabled",
            "servicePrincipalType",
            "appRoles",
        )
    )
    if (
        str(app.get("appId", "")).casefold() != api
        or app.get("signInAudience") != "AzureADMyOrg"
        or str(service.get("id", "")).casefold() != service_id
        or str(service.get("appId", "")).casefold() != api
        or str(service.get("appOwnerOrganizationId", "")).casefold() != tenant
        or service.get("accountEnabled") is not True
        or service.get("servicePrincipalType") != "Application"
        or not isinstance(service.get("appRoles"), list)
    ):
        raise r.ReviewerError("API target does not match.")
    roles = {}
    for name in ("Workflow.User", "Order.Support", "Order.Supervisor"):
        matches = [
            v
            for v in service["appRoles"]
            if isinstance(v, dict) and v.get("value") == name
        ]
        if (
            len(matches) != 1
            or matches[0].get("isEnabled") is not True
            or matches[0].get("allowedMemberTypes") != ["User"]
        ):
            raise r.ReviewerError("API roles cannot be verified.")
        role_id = r.guid(matches[0].get("id"), "Role ID")
        if (
            sum(
                str(x.get("id", "")).casefold() == role_id
                for x in service["appRoles"]
                if isinstance(x, dict)
            )
            != 1
        ):
            raise r.ReviewerError("API role IDs are not unique.")
        roles[name] = role_id
    return roles


def absent(client, path):
    try:
        client.get(path)
    except r.GraphError as error:
        if error.status == 404:
            return True
        raise
    return False


def confirmed_deleted(client, identifier, upn):
    if not absent(client, f"/users/{identifier}") or not absent(
        client, f"/users/{quote(upn, safe='')}"
    ):
        raise r.ReviewerError("Deleted identity or UPN is active; reconcile manually.")
    deleted = client.get(
        r.selected_path(
            f"/directory/deletedItems/{identifier}",
            "id",
            "deletedDateTime",
            "displayName",
            "userPrincipalName",
        )
    )
    deleted_at = deleted.get("deletedDateTime")
    try:
        if not isinstance(deleted_at, str) or not deleted_at:
            raise ValueError
        when = datetime.fromisoformat(deleted_at.replace("Z", "+00:00"))
        if when.tzinfo is None or when.utcoffset() is None:
            raise ValueError
        if when > datetime.now(timezone.utc) + timedelta(minutes=5):
            raise ValueError
    except (ValueError, OverflowError):
        raise r.ReviewerError(
            "Deleted identity timestamp cannot be verified."
        ) from None
    if (
        str(deleted.get("id", "")).casefold() != identifier
        or deleted.get("@odata.type") != "#microsoft.graph.user"
    ):
        raise r.ReviewerError("Deleted identity cannot be verified.")


def inspect_user(client, source, alias, identifier, upn, service, roles):
    fields = (
        "id",
        "userPrincipalName",
        "userType",
        "accountEnabled",
        "onPremisesSyncEnabled",
        "assignedLicenses",
    )
    by_id = client.get(r.selected_path(f"/users/{identifier}", *fields))
    by_upn = client.get(r.selected_path(f"/users/{quote(upn, safe='')}", *fields))
    for user in (by_id, by_upn):
        if (
            str(user.get("id", "")).casefold() != identifier
            or str(user.get("userPrincipalName", "")).casefold() != upn
            or user.get("userType") != "Member"
            or type(user.get("accountEnabled")) is not bool
            or "onPremisesSyncEnabled" not in user
            or (
                user["onPremisesSyncEnabled"] is not False
                and user["onPremisesSyncEnabled"] is not None
            )
            or user.get("assignedLicenses") != []
        ):
            raise r.ReviewerError(
                "User binding, account properties or licenses do not match."
            )
    if client.collection(f"/users/{identifier}/transitiveMemberOf"):
        raise r.ReviewerError("User has directory memberships.")
    if client.collection(f"/users/{identifier}/ownedObjects"):
        raise r.ReviewerError("User owns directory objects.")
    observed = client.collection(f"/users/{identifier}/appRoleAssignments?$count=true")
    expected = {}
    for record in source.data["assignments"].values():
        if record["alias"] != alias:
            continue
        if (
            record["principal"] != identifier
            or record["role_id"] != roles[record["role"]]
        ):
            raise r.ReviewerError("Assignment journal binding does not match.")
        if record["status"] not in ("created", "deleted"):
            raise r.ReviewerError("Assignment ownership or outcome is unresolved.")
        if record["status"] == "created":
            expected[record["receipt"]] = record
    if len(observed) != len(expected):
        raise r.ReviewerError("Assignment inventory does not match owned receipts.")
    seen = set()
    for grant in observed:
        receipt = grant.get("id")
        if not isinstance(receipt, str) or receipt not in expected or receipt in seen:
            raise r.ReviewerError("Unexpected assignment detected.")
        record = expected[receipt]
        r.checked_assignment_receipt(
            grant, identifier, service, record["role_id"], receipt
        )
        direct = client.get(f"/servicePrincipals/{service}/appRoleAssignedTo/{receipt}")
        r.checked_assignment_receipt(
            direct, identifier, service, record["role_id"], receipt
        )
        seen.add(receipt)


def execute(
    client, source, deletion, tenant, api, service, domain, prefix, aliases, *, apply
):
    if (
        not aliases
        or len(set(aliases)) != len(aliases)
        or any(a not in r.DEMO_MATRIX for a in aliases)
    ):
        raise r.ReviewerError("Select distinct explicit demo aliases.")
    roles = inspect_target(client, tenant, api, service, domain)
    for alias in aliases:
        user = source.data["users"].get(alias)
        if not user or user["status"] != "created":
            raise r.ReviewerError("Selected user lacks confirmed created ownership.")
        identifier = r.guid(user["id"], "Journal user ID")
        record = deletion.data["users"].get(alias)
        if record and (record["id"] != identifier or record["status"] == "pending"):
            raise r.ReviewerError(
                "Deletion binding or prior outcome requires reconciliation."
            )
        upn = f"{prefix}-{alias}@{domain}"
        if record:
            confirmed_deleted(client, identifier, upn)
        else:
            inspect_user(client, source, alias, identifier, upn, service, roles)
    actions = []
    for alias in aliases:
        user = source.data["users"][alias]
        identifier = user["id"]
        if alias in deletion.data["users"]:
            actions.append({"alias": alias, "action": "already-confirmed"})
            continue
        actions.append(
            {"alias": alias, "action": "soft-delete" if apply else "would-soft-delete"}
        )
        if apply:
            # Refresh all safety checks immediately before each irreversible request.
            roles = inspect_target(client, tenant, api, service, domain)
            inspect_user(
                client,
                source,
                alias,
                identifier,
                f"{prefix}-{alias}@{domain}",
                service,
                roles,
            )
            deletion.record(alias, identifier, "pending")
            client.soft_delete(alias, identifier)
            confirmed_deleted(client, identifier, f"{prefix}-{alias}@{domain}")
            deletion.record(alias, identifier, "confirmed")
    return actions


def reconcile(client, source, deletion, tenant, api, service, domain, prefix, aliases):
    if (
        not aliases
        or len(set(aliases)) != len(aliases)
        or any(alias not in r.DEMO_MATRIX for alias in aliases)
    ):
        raise r.ReviewerError("Select distinct explicit demo aliases.")
    inspect_target(client, tenant, api, service, domain)
    pending = []
    actions = []
    for alias in aliases:
        user = source.data["users"].get(alias)
        record = deletion.data["users"].get(alias)
        if (
            not user
            or user["status"] != "created"
            or not record
            or record["status"] not in ("pending", "confirmed")
        ):
            raise r.ReviewerError("Reconciliation requires a journaled deletion.")
        identifier = r.guid(user["id"], "Journal user ID")
        if record["id"] != identifier:
            raise r.ReviewerError("Deletion journal binding does not match.")
        confirmed_deleted(client, identifier, f"{prefix}-{alias}@{domain}")
        if record["status"] == "pending":
            pending.append((alias, identifier))
            actions.append({"alias": alias, "action": "reconciled"})
        else:
            actions.append({"alias": alias, "action": "already-confirmed"})
    for alias, identifier in pending:
        deletion.record(alias, identifier, "confirmed")
    return actions


class Parser(argparse.ArgumentParser):
    def error(self, message):
        raise r.ReviewerError("Invalid command arguments.")


def main(argv=None):
    parser = Parser(description=__doc__)
    for name in (
        "tenant-id",
        "api-client-id",
        "service-principal-id",
        "domain",
        "prefix",
    ):
        parser.add_argument(f"--{name}", required=True)
    parser.add_argument("--source-journal", type=Path, required=True)
    parser.add_argument("--deletion-journal", type=Path, required=True)
    parser.add_argument("--alias", action="append", required=True)
    parser.add_argument("--confirm-isolated-development", action="store_true")
    parser.add_argument("--confirm-personal-single-writer", action="store_true")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--apply", action="store_true")
    mode.add_argument("--reconcile", action="store_true")
    try:
        args = parser.parse_args(argv)
        if not args.confirm_isolated_development:
            raise r.ReviewerError(
                "Explicit isolated-development confirmation is required."
            )
        if not args.confirm_personal_single_writer:
            raise r.ReviewerError(
                "Explicit personal single-writer tenant confirmation is required."
            )
        tenant = r.guid(args.tenant_id, "Tenant ID")
        api = r.guid(args.api_client_id, "API client ID")
        service = r.guid(args.service_principal_id, "Service principal ID")
        domain, prefix = args.domain.casefold(), args.prefix.casefold()
        if (
            not re.fullmatch(r"[a-z0-9](?:[a-z0-9-]{1,28}[a-z0-9])", prefix)
            or not re.fullmatch(r"[a-z0-9](?:[a-z0-9.-]{0,251}[a-z0-9])?", domain)
            or ".." in domain
        ):
            raise r.ReviewerError("Invalid prefix or domain.")
        if not args.source_journal.is_file():
            raise r.ReviewerError("Existing ownership journal required.")
        if args.reconcile and not args.deletion_journal.is_file():
            raise r.ReviewerError("Existing deletion journal required.")
        source = r.DemoJournal(
            args.source_journal, tenant, api, service, domain, prefix
        )
        deletion = DeleteJournal(
            args.deletion_journal, tenant, api, service, domain, prefix
        )
        if source.path == deletion.path:
            raise r.ReviewerError("Ownership and deletion journals must be distinct.")
        if (
            not args.alias
            or len(set(args.alias)) != len(args.alias)
            or any(a not in r.DEMO_MATRIX for a in args.alias)
        ):
            raise r.ReviewerError("Select distinct explicit demo aliases.")
        with source, deletion:
            base = r.graph_client(
                r.Target(tenant, api, tenant, f"{prefix}@{domain}", None)
            )
            verify_scopes(base._token)
            client = DeleteClient(base._token, source, deletion, args.alias)
            if args.reconcile:
                actions = reconcile(
                    client,
                    source,
                    deletion,
                    tenant,
                    api,
                    service,
                    domain,
                    prefix,
                    args.alias,
                )
            else:
                actions = execute(
                    client,
                    source,
                    deletion,
                    tenant,
                    api,
                    service,
                    domain,
                    prefix,
                    args.alias,
                    apply=args.apply,
                )
        print(
            json.dumps(
                {
                    "mode": "reconciled"
                    if args.reconcile
                    else "applied"
                    if args.apply
                    else "plan",
                    "actions": actions,
                    "limitations": [
                        "PIM eligible and future assignments were not checked.",
                        "Hidden membership inventory is not proven complete.",
                        "Graph inventory can be eventually consistent and may change between reads and deletion.",
                    ],
                    "assumption": "Owner-attested personal single-writer isolated development tenant.",
                }
            )
        )
        return 0
    except r.ReviewerError as error:
        print(
            f"Deletion stopped: {error} Inspect private evidence before retrying.",
            file=sys.stderr,
        )
        return 1
    except OSError:
        print("Deletion stopped: private journal access failed.", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
