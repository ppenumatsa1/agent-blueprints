#!/usr/bin/env python3
"""Reconcile one opt-in development reviewer using Microsoft Graph."""

from __future__ import annotations

import argparse
import getpass
import hashlib
import json
import os
import re
import secrets
import shutil
import stat
import subprocess
import sys
import time
import warnings
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Callable
from urllib.error import HTTPError, URLError
from urllib.parse import quote, urlencode, urlsplit
from urllib.request import HTTPRedirectHandler, Request, build_opener
from uuid import UUID


GRAPH_ORIGIN = "https://graph.microsoft.com"
GRAPH_BASE = f"{GRAPH_ORIGIN}/v1.0"
SPEC_PATH = Path(__file__).with_name("reviewer.json")
ROLE = "Workflow.Approver"
MAX_RESPONSE_BYTES = 1_048_576
MAX_PAGES = 20


class ReviewerError(RuntimeError):
    pass


class GraphError(ReviewerError):
    def __init__(self, message: str, status: int | None = None):
        super().__init__(message)
        self.status = status


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def graph_url(value: str, *, expected_path: str | None = None) -> str:
    url = value if value.startswith("https://") else f"{GRAPH_BASE}{value}"
    try:
        parsed = urlsplit(url)
        port = parsed.port
    except ValueError:
        raise ReviewerError(
            "Microsoft Graph returned an invalid continuation URL."
        ) from None
    if (
        parsed.scheme != "https"
        or parsed.hostname != "graph.microsoft.com"
        or port not in (None, 443)
        or parsed.username is not None
        or parsed.password is not None
        or parsed.fragment
        or not parsed.path.startswith("/v1.0/")
        or (expected_path is not None and parsed.path != expected_path)
    ):
        raise ReviewerError("Microsoft Graph returned an invalid continuation URL.")
    return url


class GraphClient:
    def __init__(self, token: str):
        self._token = token
        self._opener = build_opener(NoRedirect())

    def request(
        self, method: str, path: str, body: dict[str, Any] | None = None
    ) -> dict[str, Any]:
        url = graph_url(path)
        route = urlsplit(url).path
        if method not in ("GET", "POST") or (
            method == "POST"
            and route != "/v1.0/users"
            and not re.fullmatch(
                r"/v1\.0/servicePrincipals/[0-9a-f-]{36}/appRoleAssignedTo", route
            )
        ):
            raise ReviewerError("This Graph operation is outside the reviewer scope.")
        if route.endswith("/appRoleAssignments") or route.endswith(
            "/appRoleAssignedTo"
        ):
            operation = "app-role assignment"
        elif route.startswith("/v1.0/users"):
            operation = "user"
        elif route.startswith("/v1.0/servicePrincipals"):
            operation = "service principal"
        elif route.startswith("/v1.0/applications"):
            operation = "application"
        else:
            operation = "organization"
        data = json.dumps(body).encode("utf-8") if body is not None else None
        headers = {
            "Authorization": f"Bearer {self._token}",
            "Accept": "application/json",
            "Content-Type": "application/json",
        }
        if method == "GET" and route.endswith("/appRoleAssignments"):
            headers["ConsistencyLevel"] = "eventual"
        request = Request(
            url,
            data=data,
            method=method,
            headers=headers,
        )
        try:
            with self._opener.open(request, timeout=30) as response:
                raw = response.read(MAX_RESPONSE_BYTES + 1)
        except HTTPError as error:
            status = error.code
            error.close()
            raise GraphError(
                f"Microsoft Graph {method} {operation} failed with HTTP {status}; verify "
                "permissions and reconcile any previous write before retrying.",
                status,
            ) from None
        except (URLError, TimeoutError, OSError):
            outcome = (
                "a write may have an unknown outcome."
                if method == "POST"
                else "the read did not complete."
            )
            raise GraphError(
                f"Microsoft Graph {method} {operation} could not be completed; {outcome}"
            ) from None
        if len(raw) > MAX_RESPONSE_BYTES:
            raise GraphError("Microsoft Graph response exceeded the size limit.")
        try:
            result = json.loads(raw)
        except (UnicodeDecodeError, json.JSONDecodeError):
            raise GraphError("Microsoft Graph returned invalid JSON.") from None
        if not isinstance(result, dict):
            raise GraphError("Microsoft Graph returned an unexpected response.")
        return result

    def get(self, path: str) -> dict[str, Any]:
        return self.request("GET", path)

    def post(self, path: str, body: dict[str, Any]) -> dict[str, Any]:
        return self.request("POST", path, body)

    def collection(self, path: str) -> list[dict[str, Any]]:
        url = graph_url(path)
        expected_path = urlsplit(url).path
        is_user_assignments = bool(
            re.fullmatch(
                r"/v1\.0/users/[0-9a-f-]{36}/appRoleAssignments", expected_path
            )
        )
        seen: set[str] = set()
        items: list[dict[str, Any]] = []
        expected_count: int | None = None
        for page_number in range(MAX_PAGES):
            if url in seen:
                raise ReviewerError("Microsoft Graph repeated a continuation URL.")
            seen.add(url)
            page = self.get(url)
            if is_user_assignments and page_number == 0:
                count = page.get("@odata.count")
                if type(count) is not int or count < 0:
                    raise GraphError(
                        "Microsoft Graph did not return an assignment count."
                    )
                expected_count = count
            values = page.get("value")
            if not isinstance(values, list) or not all(
                isinstance(item, dict) for item in values
            ):
                raise ReviewerError("Microsoft Graph returned an invalid collection.")
            items.extend(values)
            next_link = page.get("@odata.nextLink")
            if next_link is None:
                if is_user_assignments and len(items) != expected_count:
                    raise GraphError(
                        "Microsoft Graph assignment count changed or was incomplete."
                    )
                return items
            if not isinstance(next_link, str):
                raise ReviewerError("Microsoft Graph returned an invalid continuation.")
            url = graph_url(next_link, expected_path=expected_path)
        raise ReviewerError("Microsoft Graph collection exceeded the page limit.")


@dataclass(frozen=True)
class Spec:
    enabled: bool
    display_name: str
    mail_nickname: str


@dataclass(frozen=True)
class Target:
    tenant_id: str
    api_client_id: str
    requester_id: str
    reviewer_upn: str
    expected_reviewer_id: str | None


@dataclass(frozen=True)
class Snapshot:
    service_principal_id: str
    role_id: str
    reviewer_id: str | None
    assignment_present: bool


def fingerprint(*values: str) -> str:
    return hashlib.sha256(
        json.dumps(values, separators=(",", ":"), ensure_ascii=True).encode("utf-8")
    ).hexdigest()


class ReviewerJournal:
    def __init__(self, path: Path, target: Target):
        if not path.is_absolute():
            raise ReviewerError("The reviewer journal path must be absolute.")
        if path.is_symlink():
            raise ReviewerError("The reviewer journal cannot be a symbolic link.")
        self.path = path.parent.resolve() / path.name
        self.lock = self.path.with_name(self.path.name + ".lock")
        roots = [Path(__file__).resolve().parents[2]]
        roots.extend(
            parent
            for parent in Path(__file__).resolve().parents
            if (parent / ".git").exists()
        )
        if any(self.path.is_relative_to(root) for root in roots):
            raise ReviewerError(
                "The reviewer journal must be outside the project and checkout."
            )
        self.target_hash = fingerprint(
            target.tenant_id,
            target.api_client_id,
            target.reviewer_upn.casefold(),
            ROLE,
        )
        self.data: dict[str, Any] = {}

    def __enter__(self) -> ReviewerJournal:
        try:
            parent_stat = self.path.parent.stat()
            if (
                not stat.S_ISDIR(parent_stat.st_mode)
                or (os.name == "posix" and parent_stat.st_mode & 0o077)
                or (hasattr(os, "getuid") and parent_stat.st_uid != os.getuid())
            ):
                raise ReviewerError(
                    "The reviewer journal directory must be private to the operator."
                )
            self.lock.mkdir(mode=0o700)
        except FileExistsError:
            raise ReviewerError(
                "The reviewer journal is locked; inspect the previous operation before retrying."
            ) from None
        except OSError:
            raise ReviewerError(
                "The private reviewer journal cannot be opened."
            ) from None
        try:
            if self.path.is_symlink():
                raise ReviewerError("The reviewer journal cannot be a symbolic link.")
            if self.path.exists():
                details = self.path.stat()
                if (
                    not stat.S_ISREG(details.st_mode)
                    or (os.name == "posix" and details.st_mode & 0o077)
                    or (hasattr(os, "getuid") and details.st_uid != os.getuid())
                ):
                    raise ReviewerError(
                        "The reviewer journal must be private to the operator."
                    )
                try:
                    self.data = json.loads(self.path.read_text(encoding="utf-8"))
                except (OSError, UnicodeDecodeError, json.JSONDecodeError):
                    raise ReviewerError("The reviewer journal is invalid.") from None
                self._validate()
            else:
                self.data = {
                    "schema_version": "1",
                    "target_hash": self.target_hash,
                    "user": None,
                    "assignment": None,
                }
                self._save()
        except (ReviewerError, OSError):
            self.lock.rmdir()
            raise
        return self

    def __exit__(self, exc_type, exc_value, traceback) -> None:
        try:
            self.lock.rmdir()
        except OSError:
            raise ReviewerError(
                "The reviewer journal lock could not be released."
            ) from None

    def _validate(self) -> None:
        if (
            not isinstance(self.data, dict)
            or set(self.data) != {"schema_version", "target_hash", "user", "assignment"}
            or self.data["schema_version"] != "1"
            or self.data["target_hash"] != self.target_hash
        ):
            raise ReviewerError(
                "The reviewer journal does not match the selected target."
            )
        for key in ("user", "assignment"):
            record = self.data[key]
            if record is None:
                continue
            if (
                not isinstance(record, dict)
                or set(record) != {"status", "binding_hash"}
                or record["status"] not in ("pending", "confirmed", "rejected")
                or (record["status"] == "rejected" and key != "user")
                or not isinstance(record["binding_hash"], str)
                or not re.fullmatch(r"[a-f0-9]{64}", record["binding_hash"])
            ):
                raise ReviewerError(
                    "The reviewer journal contains an invalid operation."
                )

    def _save(self) -> None:
        temporary = self.path.with_name(f".{self.path.name}.{secrets.token_hex(8)}.tmp")
        try:
            descriptor = os.open(temporary, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
            with os.fdopen(descriptor, "w", encoding="utf-8") as handle:
                json.dump(self.data, handle, separators=(",", ":"), sort_keys=True)
                handle.flush()
                os.fsync(handle.fileno())
            os.replace(temporary, self.path)
            if os.name == "posix":
                directory = os.open(self.path.parent, os.O_RDONLY)
                try:
                    os.fsync(directory)
                finally:
                    os.close(directory)
        except OSError:
            raise ReviewerError(
                "The reviewer journal could not be persisted."
            ) from None
        finally:
            if temporary.exists():
                temporary.unlink()

    def require_new(
        self, operation: str, binding_hash: str, *, confirm_removed: bool = False
    ) -> None:
        record = self.data[operation]
        if record is None:
            return
        if record["binding_hash"] == binding_hash and (
            (operation == "user" and record["status"] == "rejected")
            or (
                operation == "assignment"
                and record["status"] == "confirmed"
                and confirm_removed
            )
        ):
            return
        raise ReviewerError(
            f"The prior {operation} write is not safely repeatable; inspect it first."
        )

    def pending(
        self, operation: str, binding_hash: str, *, confirm_removed: bool = False
    ) -> None:
        self.require_new(operation, binding_hash, confirm_removed=confirm_removed)
        self.data[operation] = {"status": "pending", "binding_hash": binding_hash}
        self._save()

    def rejected_user(self, binding_hash: str) -> None:
        record = self.data["user"]
        if record != {"status": "pending", "binding_hash": binding_hash}:
            raise ReviewerError("The rejected user creation has a different binding.")
        self.data["user"] = {"status": "rejected", "binding_hash": binding_hash}
        self._save()

    def confirmed(self, operation: str, binding_hash: str) -> None:
        record = self.data[operation]
        if record is not None and record["binding_hash"] != binding_hash:
            raise ReviewerError(
                f"The reviewer journal has a different {operation} binding."
            )
        self.data[operation] = {"status": "confirmed", "binding_hash": binding_hash}
        self._save()

    def confirm_user(self, upn: str, reviewer_id: str) -> None:
        record = self.data["user"]
        expected = (
            fingerprint(upn.casefold())
            if record and record["status"] == "pending"
            else fingerprint(upn.casefold(), reviewer_id)
        )
        if record is not None and record["binding_hash"] != expected:
            raise ReviewerError("The reviewer journal has a different user binding.")
        self.data["user"] = {
            "status": "confirmed",
            "binding_hash": fingerprint(upn.casefold(), reviewer_id),
        }
        self._save()


def guid(value: Any, label: str) -> str:
    try:
        parsed = UUID(value)
    except (ValueError, AttributeError, TypeError):
        raise ReviewerError(f"{label} must be a nonzero GUID.") from None
    if parsed.int == 0:
        raise ReviewerError(f"{label} must be a nonzero GUID.")
    return str(parsed)


def load_spec(path: Path) -> Spec:
    try:
        value = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, json.JSONDecodeError):
        raise ReviewerError("Reviewer specification cannot be read as JSON.") from None
    if not isinstance(value, dict) or set(value) != {
        "schema_version",
        "kind",
        "enabled",
        "scope",
        "display_name",
        "mail_nickname",
        "user_type",
        "account_enabled",
        "force_change_password",
        "app_role",
    }:
        raise ReviewerError("Reviewer specification has an unexpected shape.")
    if (
        value["schema_version"] != "1"
        or value["kind"] != "development-test-reviewer"
        or value["scope"] != "isolated-development"
        or value["app_role"] != ROLE
        or value["user_type"] != "Member"
        or value["account_enabled"] is not True
        or value["force_change_password"] is not True
        or not isinstance(value["enabled"], bool)
        or not isinstance(value["display_name"], str)
        or not 1 <= len(value["display_name"].strip()) <= 128
        or not isinstance(value["mail_nickname"], str)
        or not re.fullmatch(r"[A-Za-z0-9._-]{1,64}", value["mail_nickname"])
    ):
        raise ReviewerError(
            "Reviewer specification is not an isolated development reviewer."
        )
    return Spec(value["enabled"], value["display_name"], value["mail_nickname"])


def target_from_args(args: argparse.Namespace) -> Target:
    if not all(
        (args.tenant_id, args.api_client_id, args.requester_id, args.reviewer_upn)
    ):
        raise ReviewerError(
            "Tenant, existing API client, requester object ID and reviewer UPN are required."
        )
    upn = args.reviewer_upn
    if len(upn) > 256 or not re.fullmatch(
        r"[A-Za-z0-9._!#^~-]{1,64}@[A-Za-z0-9](?:[A-Za-z0-9.-]{0,251}[A-Za-z0-9])?",
        upn,
    ):
        raise ReviewerError("Reviewer UPN is invalid.")
    return Target(
        guid(args.tenant_id, "Tenant ID"),
        guid(args.api_client_id, "API client ID"),
        guid(args.requester_id, "Requester object ID"),
        upn,
        guid(args.expected_reviewer_id, "Expected reviewer object ID")
        if args.expected_reviewer_id
        else None,
    )


def az_json(*arguments: str) -> dict[str, Any]:
    executable = shutil.which("az")
    if not executable:
        raise ReviewerError("Azure CLI is required for a connected operation.")
    try:
        result = subprocess.run(
            [executable, *arguments, "--only-show-errors", "--output", "json"],
            capture_output=True,
            text=True,
            check=False,
            timeout=30,
        )
    except (OSError, subprocess.TimeoutExpired):
        raise ReviewerError("Azure CLI could not complete authentication.") from None
    if result.returncode:
        raise ReviewerError(
            "Azure CLI authentication failed; check the selected identity."
        )
    try:
        output = json.loads(result.stdout)
    except json.JSONDecodeError:
        raise ReviewerError("Azure CLI returned invalid authentication data.") from None
    if not isinstance(output, dict):
        raise ReviewerError("Azure CLI returned unexpected authentication data.")
    return output


def graph_client(target: Target) -> GraphClient:
    account = az_json("account", "show")
    user = account.get("user")
    if (
        str(account.get("tenantId", "")).casefold() != target.tenant_id
        or account.get("environmentName") != "AzureCloud"
        or not isinstance(user, dict)
        or user.get("type") != "user"
    ):
        raise ReviewerError(
            "Azure CLI must use a signed-in user in the explicitly selected public-cloud tenant."
        )
    credential = az_json(
        "account",
        "get-access-token",
        "--resource-type",
        "ms-graph",
        "--tenant",
        target.tenant_id,
    )
    token = credential.get("accessToken")
    if (
        not isinstance(token, str)
        or not token
        or credential.get("tokenType") != "Bearer"
    ):
        raise ReviewerError("Azure CLI did not return a Microsoft Graph bearer token.")
    return GraphClient(token)


def selected_path(path: str, *fields: str) -> str:
    return f"{path}?{urlencode({'$select': ','.join(fields)})}"


def checked_user(
    value: dict[str, Any],
    label: str,
    *,
    require_cloud_only: bool = True,
    allow_guest: bool = False,
) -> tuple[str, str]:
    identifier = guid(value.get("id"), f"{label} object ID")
    upn = value.get("userPrincipalName")
    if (
        not isinstance(upn, str)
        or value.get("userType")
        not in (("Member", "Guest") if allow_guest else ("Member",))
        or value.get("accountEnabled") is not True
        or (
            require_cloud_only
            and (
                "onPremisesSyncEnabled" not in value
                or (
                    value["onPremisesSyncEnabled"] is not False
                    and value["onPremisesSyncEnabled"] is not None
                )
            )
        )
    ):
        kind = "cloud-only " if require_cloud_only else ""
        types = "member or guest" if allow_guest else "member"
        raise ReviewerError(f"{label} must be an enabled {kind}Entra {types}.")
    return identifier, upn


def reviewer_lookup(client: GraphClient, target: Target) -> dict[str, Any] | None:
    path = selected_path(
        f"/users/{quote(target.reviewer_upn, safe='')}",
        "id",
        "userPrincipalName",
        "userType",
        "accountEnabled",
        "onPremisesSyncEnabled",
    )
    try:
        return client.get(path)
    except GraphError as error:
        if error.status == 404:
            return None
        raise


def assignments(
    client: GraphClient, reviewer_id: str, resource_id: str, role_id: str
) -> bool:
    query = urlencode({"$filter": f"resourceId eq {resource_id}", "$count": "true"})
    values = client.collection(f"/users/{reviewer_id}/appRoleAssignments?{query}")
    for item in values:
        if (
            str(item.get("resourceId", "")).casefold() != resource_id
            or str(item.get("appRoleId", "")).casefold() != role_id
            or str(item.get("principalId", "")).casefold() != reviewer_id
            or item.get("principalType") != "User"
        ):
            raise ReviewerError(
                "The reviewer has another or inherited assignment on this API; "
                "review it without removing it automatically."
            )
    if len(values) > 1:
        raise ReviewerError(
            "Duplicate reviewer assignments require manual reconciliation."
        )
    return bool(values)


def inspect_target(
    client: GraphClient,
    target: Target,
    *,
    require_adoption: bool,
    allow_guest_requester: bool = False,
) -> Snapshot:
    organizations = client.collection("/organization?$select=id,verifiedDomains")
    if (
        len(organizations) != 1
        or str(organizations[0].get("id", "")).casefold() != target.tenant_id
    ):
        raise ReviewerError(
            "Microsoft Graph tenant does not match the selected tenant."
        )
    domain = target.reviewer_upn.rsplit("@", 1)[1].casefold()
    domains = organizations[0].get("verifiedDomains")
    if not isinstance(domains, list) or not any(
        isinstance(item, dict)
        and str(item.get("name", "")).casefold() == domain
        and item.get("type") == "Managed"
        for item in domains
    ):
        raise ReviewerError("Reviewer UPN must use a verified managed tenant domain.")

    application = client.get(
        selected_path(
            f"/applications(appId='{target.api_client_id}')",
            "id",
            "appId",
            "signInAudience",
        )
    )
    service = client.get(
        selected_path(
            f"/servicePrincipals(appId='{target.api_client_id}')",
            "id",
            "appId",
            "appOwnerOrganizationId",
            "accountEnabled",
            "servicePrincipalType",
            "appRoles",
        )
    )
    if (
        str(application.get("appId", "")).casefold() != target.api_client_id
        or application.get("signInAudience") != "AzureADMyOrg"
        or str(service.get("appId", "")).casefold() != target.api_client_id
        or str(service.get("appOwnerOrganizationId", "")).casefold() != target.tenant_id
        or service.get("accountEnabled") is not True
        or service.get("servicePrincipalType") != "Application"
    ):
        raise ReviewerError(
            "The selected API must be an existing single-tenant application."
        )
    service_id = guid(service.get("id"), "API service principal object ID")
    roles = service.get("appRoles")
    if not isinstance(roles, list):
        raise ReviewerError("The API app roles could not be verified.")
    matches = [
        role for role in roles if isinstance(role, dict) and role.get("value") == ROLE
    ]
    if (
        len(matches) != 1
        or matches[0].get("isEnabled") is not True
        or not isinstance(matches[0].get("allowedMemberTypes"), list)
        or "User" not in matches[0].get("allowedMemberTypes", [])
    ):
        raise ReviewerError(
            "The API must expose exactly one enabled user approver role."
        )
    role_id = guid(matches[0].get("id"), "Approver role ID")
    if (
        sum(
            str(role.get("id", "")).casefold() == role_id
            for role in roles
            if isinstance(role, dict)
        )
        != 1
    ):
        raise ReviewerError("The approver role ID is not unique on the API.")

    requester = client.get(
        selected_path(
            f"/users/{target.requester_id}",
            "id",
            "userPrincipalName",
            "userType",
            "accountEnabled",
            "onPremisesSyncEnabled",
        )
    )
    requester_id, requester_upn = checked_user(
        requester,
        "Requester",
        require_cloud_only=False,
        allow_guest=allow_guest_requester,
    )
    if (
        requester_id != target.requester_id
        or requester_upn.casefold() == target.reviewer_upn.casefold()
    ):
        raise ReviewerError("The requester and reviewer must be distinct identities.")

    reviewer = reviewer_lookup(client, target)
    if reviewer is None:
        if target.expected_reviewer_id:
            raise ReviewerError(
                "The expected reviewer was not found; do not recreate it blindly."
            )
        return Snapshot(service_id, role_id, None, False)
    reviewer_id, reviewer_upn = checked_user(reviewer, "Reviewer")
    if (
        reviewer_upn.casefold() != target.reviewer_upn.casefold()
        or reviewer_id == requester_id
    ):
        raise ReviewerError(
            "The reviewer does not match the distinct requested identity."
        )
    if require_adoption and target.expected_reviewer_id != reviewer_id:
        raise ReviewerError(
            "An existing reviewer requires its independently verified object ID."
        )
    if target.expected_reviewer_id and target.expected_reviewer_id != reviewer_id:
        raise ReviewerError("The existing reviewer object ID does not match.")
    return Snapshot(
        service_id,
        role_id,
        reviewer_id,
        assignments(client, reviewer_id, service_id, role_id),
    )


def prompt_password() -> str:
    if not sys.stdin.isatty() or not sys.stderr.isatty():
        raise ReviewerError("Initial password entry requires an interactive terminal.")
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("error", getpass.GetPassWarning)
            password = getpass.getpass("Initial reviewer password (not echoed): ")
            confirmation = getpass.getpass("Confirm initial reviewer password: ")
    except getpass.GetPassWarning:
        raise ReviewerError(
            "Password entry cannot safely disable terminal echo."
        ) from None
    if password != confirmation or not 16 <= len(password) <= 256:
        raise ReviewerError("Passwords must match and contain 16 to 256 characters.")
    return password


def reconcile(
    client: GraphClient,
    spec: Spec,
    target: Target,
    journal: ReviewerJournal,
    password_provider: Callable[[], str],
    sleep: Callable[[float], None] = time.sleep,
    *,
    confirm_removed_assignment: bool = False,
    allow_guest_requester: bool = False,
) -> tuple[str, str, str]:
    snapshot = inspect_target(
        client,
        target,
        require_adoption=True,
        allow_guest_requester=allow_guest_requester,
    )
    reviewer_id = snapshot.reviewer_id
    user_status = "existing"
    if reviewer_id is None:
        user_binding = fingerprint(target.reviewer_upn.casefold())
        journal.require_new("user", user_binding)
        password = password_provider()
        try:
            journal.pending("user", user_binding)
            try:
                created = client.post(
                    "/users",
                    {
                        "accountEnabled": True,
                        "displayName": spec.display_name,
                        "mailNickname": spec.mail_nickname,
                        "userPrincipalName": target.reviewer_upn,
                        "passwordProfile": {
                            "forceChangePasswordNextSignIn": True,
                            "password": password,
                        },
                    },
                )
            except GraphError as error:
                if error.status == 400:
                    journal.rejected_user(user_binding)
                raise
        finally:
            del password
        reviewer_id = guid(created.get("id"), "Created reviewer object ID")
        if reviewer_id == target.requester_id:
            raise ReviewerError(
                "The created reviewer is not distinct from the requester."
            )
        reviewer = client.get(
            selected_path(
                f"/users/{reviewer_id}",
                "id",
                "userPrincipalName",
                "userType",
                "accountEnabled",
                "onPremisesSyncEnabled",
            )
        )
        verified_id, verified_upn = checked_user(reviewer, "Reviewer")
        if (
            verified_id != reviewer_id
            or verified_upn.casefold() != target.reviewer_upn.casefold()
        ):
            raise ReviewerError("The created reviewer could not be verified.")
        journal.confirm_user(target.reviewer_upn, reviewer_id)
        user_status = "created"
    else:
        journal.confirm_user(target.reviewer_upn, reviewer_id)

    present = snapshot.assignment_present or assignments(
        client, reviewer_id, snapshot.service_principal_id, snapshot.role_id
    )
    assignment_status = "existing"
    assignment_binding = fingerprint(
        reviewer_id, snapshot.service_principal_id, snapshot.role_id
    )
    if not present:
        journal.pending(
            "assignment", assignment_binding, confirm_removed=confirm_removed_assignment
        )
        result = client.post(
            f"/servicePrincipals/{snapshot.service_principal_id}/appRoleAssignedTo",
            {
                "principalId": reviewer_id,
                "resourceId": snapshot.service_principal_id,
                "appRoleId": snapshot.role_id,
            },
        )
        if (
            str(result.get("principalId", "")).casefold() != reviewer_id
            or str(result.get("resourceId", "")).casefold()
            != snapshot.service_principal_id
            or str(result.get("appRoleId", "")).casefold() != snapshot.role_id
        ):
            raise ReviewerError(
                "The assignment response could not be verified; inspect before retrying."
            )
        for attempt in range(5):
            if assignments(
                client, reviewer_id, snapshot.service_principal_id, snapshot.role_id
            ):
                break
            if attempt < 4:
                sleep(1)
        else:
            raise ReviewerError(
                "The assignment was accepted but not yet observable; inspect before retrying."
            )
        assignment_status = "created"
    journal.confirmed("assignment", assignment_binding)
    return user_status, assignment_status, reviewer_id


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--spec", type=Path, default=SPEC_PATH)
    parser.add_argument(
        "--enable", action="store_true", help="Opt in to the development reviewer."
    )
    parser.add_argument(
        "--inspect", action="store_true", help="Inspect Graph without changing it."
    )
    parser.add_argument(
        "--apply",
        action="store_true",
        help="Reconcile the selected development tenant.",
    )
    parser.add_argument("--confirm-isolated-development", action="store_true")
    parser.add_argument(
        "--owner-attested-personal-poc",
        action="store_true",
        help=(
            "Label the separately recorded owner attestation for a personal, "
            "single-operator synthetic POC; this does not verify isolation."
        ),
    )
    parser.add_argument("--tenant-id")
    parser.add_argument("--api-client-id")
    parser.add_argument("--requester-id")
    parser.add_argument("--reviewer-upn")
    parser.add_argument("--expected-reviewer-id")
    parser.add_argument(
        "--confirm-removed-assignment",
        action="store_true",
        help="After independent verification, restore a previously confirmed removed role.",
    )
    parser.add_argument("--show-reviewer-id", action="store_true")
    parser.add_argument("--journal", type=Path)
    args = parser.parse_args(argv)
    try:
        spec = load_spec(args.spec)
        if args.inspect and args.apply:
            raise ReviewerError("Choose either read-only inspection or apply.")
        if args.confirm_removed_assignment and not args.apply:
            raise ReviewerError("Confirming a removed assignment requires --apply.")
        if args.owner_attested_personal_poc and not (args.inspect or args.apply):
            raise ReviewerError(
                "The personal POC attestation applies only to connected operations."
            )
        enabled = spec.enabled or args.enable
        if not args.inspect and not args.apply:
            print(
                json.dumps(
                    {
                        "mode": "offline-preview",
                        "enabled": enabled,
                        "scope": "isolated-development",
                        "actions": [
                            "create member reviewer only if absent",
                            "add Workflow.Approver if absent; reject conflicting API assignments",
                        ]
                        if enabled
                        else [],
                        "live_state": "not inspected",
                    },
                    indent=2,
                )
            )
            return 0
        if not enabled:
            raise ReviewerError(
                "The reviewer is disabled; explicitly opt in with --enable."
            )
        if not args.confirm_isolated_development:
            raise ReviewerError(
                "Connected operations require --confirm-isolated-development."
            )
        if args.apply and not args.enable:
            raise ReviewerError(
                "Apply requires --enable and --confirm-isolated-development."
            )
        if args.apply and args.journal is None:
            raise ReviewerError("Apply requires a private journal outside the project.")
        target = target_from_args(args)
        client = graph_client(target)
        if args.inspect:
            snapshot = inspect_target(
                client,
                target,
                require_adoption=False,
                allow_guest_requester=args.owner_attested_personal_poc,
            )
            result: dict[str, Any] = {
                "mode": "read-only-inspection",
                "reviewer": "existing" if snapshot.reviewer_id else "absent",
                "assignment": ("existing" if snapshot.assignment_present else "absent")
                if snapshot.reviewer_id
                else "not applicable",
                "environment_isolation": (
                    "owner-attested; not independently verified"
                    if args.owner_attested_personal_poc
                    else "operator verification required"
                ),
            }
            if args.show_reviewer_id and snapshot.reviewer_id:
                result["reviewer_object_id"] = snapshot.reviewer_id
        else:
            with ReviewerJournal(args.journal, target) as journal:
                user, assignment, reviewer_id = reconcile(
                    client,
                    spec,
                    target,
                    journal,
                    prompt_password,
                    confirm_removed_assignment=args.confirm_removed_assignment,
                    allow_guest_requester=args.owner_attested_personal_poc,
                )
            result = {"mode": "applied", "reviewer": user, "assignment": assignment}
            if args.owner_attested_personal_poc:
                result["environment_isolation"] = (
                    "owner-attested; not independently verified"
                )
            if args.show_reviewer_id:
                result["reviewer_object_id"] = reviewer_id
        print(json.dumps(result, indent=2))
        return 0
    except ReviewerError as error:
        print(f"Reviewer setup failed: {error}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
