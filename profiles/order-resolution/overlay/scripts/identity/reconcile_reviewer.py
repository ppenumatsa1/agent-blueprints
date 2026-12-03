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


def graph_request_id(value: Any) -> str | None:
    if not isinstance(value, str):
        return None
    try:
        parsed = UUID(value)
    except ValueError:
        return None
    return str(parsed) if parsed.int else None


class GraphError(ReviewerError):
    def __init__(
        self,
        message: str,
        status: int | None = None,
        request_id: str | None = None,
        reason_code: str | None = None,
    ):
        super().__init__(message)
        self.status = status
        self.request_id = graph_request_id(request_id)
        self.reason_code = reason_code


def graph_failure_reason(status: int, detail: Any) -> tuple[str, str]:
    """Project untrusted Graph errors to fixed, privacy-safe remediation."""
    if status == 401:
        return "authentication", "Sign in again to the selected tenant."
    if status == 403:
        return "authorization", (
            "Verify both the signed-in user's active directory role and the "
            "client's delegated Graph permissions; Azure resource Owner is not sufficient."
        )
    if not isinstance(detail, dict):
        return "unclassified", "Inspect the private request ID and Entra audit status."
    message = detail.get("message")
    message = message.casefold() if isinstance(message, str) else ""
    if (
        status == 400
        and "password" in message
        and any(
            word in message
            for word in ("complexity", "password policy", "password policies", "banned")
        )
    ):
        return "password_policy", (
            "Entra rejected the initial password. Choose a new unique password "
            "that meets tenant complexity and banned-password rules; do not share it."
        )
    if (
        status == 400
        and "userprincipalname" in message
        and any(word in message for word in ("already exists", "same value"))
    ):
        return "duplicate_user", (
            "Read back the proposed user and reconcile it; do not blindly recreate it."
        )
    if (
        status == 400
        and "domain" in message
        and any(word in message for word in ("verified", "invalid", "not exist"))
    ):
        return "upn_domain", "Use a verified managed domain in the selected tenant."
    return "unclassified", "Inspect the private request ID and Entra audit status."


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
        self.allow_demo_cleanup = False

    def request(
        self, method: str, path: str, body: dict[str, Any] | None = None
    ) -> dict[str, Any]:
        url = graph_url(path)
        route = urlsplit(url).path
        cleanup_disable = (
            self.allow_demo_cleanup
            and method == "PATCH"
            and re.fullmatch(r"/v1\.0/users/[0-9a-f-]{36}", route)
            and body == {"accountEnabled": False}
        )
        cleanup_assignment = (
            self.allow_demo_cleanup
            and method == "DELETE"
            and re.fullmatch(
                r"/v1\.0/servicePrincipals/[0-9a-f-]{36}/appRoleAssignedTo/[A-Za-z0-9_-]{1,256}",
                route,
            )
            and body is None
        )
        if not (method in ("GET", "POST") or cleanup_disable or cleanup_assignment) or (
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
                status = (
                    getattr(response, "status", None) if method == "DELETE" else None
                )
                raw = response.read(MAX_RESPONSE_BYTES + 1)
        except HTTPError as error:
            status = error.code
            request_id = (
                graph_request_id(error.headers.get("request-id"))
                if error.headers is not None
                else None
            )
            detail: Any = None
            try:
                error_body = error.read(MAX_RESPONSE_BYTES + 1)
                if len(error_body) <= MAX_RESPONSE_BYTES:
                    parsed_error = json.loads(error_body)
                    if isinstance(parsed_error, dict):
                        detail = parsed_error.get("error")
            except (OSError, UnicodeDecodeError, json.JSONDecodeError):
                pass
            finally:
                error.close()
            if request_id is None and isinstance(detail, dict):
                inner = detail.get("innerError")
                if isinstance(inner, dict):
                    request_id = graph_request_id(inner.get("request-id"))
            if request_id:
                compact_id = request_id.replace("-", "")
                request_data = data.decode("utf-8") if data is not None else ""
                if any(
                    compact_id in value.casefold().replace("-", "")
                    for value in (self._token, request_data)
                ):
                    request_id = None
            reason_code, remediation = graph_failure_reason(status, detail)
            raise GraphError(
                f"Microsoft Graph {method} {operation} failed with HTTP {status} "
                f"({reason_code}). {remediation} Reconcile any previous write before retrying.",
                status,
                request_id,
                reason_code,
            ) from None
        except (URLError, TimeoutError, OSError):
            outcome = (
                "a write may have an unknown outcome."
                if method != "GET"
                else "the read did not complete."
            )
            raise GraphError(
                f"Microsoft Graph {method} {operation} could not be completed; {outcome}"
            ) from None
        if len(raw) > MAX_RESPONSE_BYTES:
            raise GraphError("Microsoft Graph response exceeded the size limit.")
        if method == "DELETE":
            if status != 204 or raw:
                raise GraphError("Microsoft Graph deletion outcome is unconfirmed.")
            return {}
        if not raw and method == "PATCH":
            return {}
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

    def disable_demo_user(self, identifier: str) -> None:
        self.request(
            "PATCH",
            f"/users/{guid(identifier, 'Demo user ID')}",
            {"accountEnabled": False},
        )

    def delete_demo_assignment(self, service_id: str, receipt: str) -> None:
        if not re.fullmatch(r"[A-Za-z0-9_-]{1,256}", receipt):
            raise ReviewerError("Invalid demo assignment receipt.")
        self.request(
            "DELETE",
            f"/servicePrincipals/{guid(service_id, 'Service principal ID')}/appRoleAssignedTo/{receipt}",
        )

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
                self.data = self._initial_data()
                self._save()
        except (ReviewerError, OSError):
            self.lock.rmdir()
            raise
        return self

    def _initial_data(self) -> dict[str, Any]:
        return {
            "schema_version": "1",
            "target_hash": self.target_hash,
            "user": None,
            "assignment": None,
        }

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
            or self.data["schema_version"] not in ("1", "2")
            or self.data["target_hash"] != self.target_hash
        ):
            raise ReviewerError(
                "The reviewer journal does not match the selected target."
            )
        for key in ("user", "assignment"):
            record = self.data[key]
            if record is None:
                continue
            allowed_keys = {"status", "binding_hash"}
            if (
                isinstance(record, dict)
                and key == "user"
                and record.get("status") == "rejected"
                and "request_id" in record
            ):
                normalized = graph_request_id(record["request_id"])
                if (
                    self.data["schema_version"] != "2"
                    or normalized is None
                    or normalized != record["request_id"]
                ):
                    raise ReviewerError(
                        "The reviewer journal contains an invalid operation."
                    )
                allowed_keys.add("request_id")
            if (
                not isinstance(record, dict)
                or set(record) != allowed_keys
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

    def rejected_user(self, binding_hash: str, request_id: str | None = None) -> None:
        record = self.data["user"]
        if record != {"status": "pending", "binding_hash": binding_hash}:
            raise ReviewerError("The rejected user creation has a different binding.")
        rejected = {"status": "rejected", "binding_hash": binding_hash}
        if request_id is not None:
            normalized = graph_request_id(request_id)
            if normalized is None:
                raise ReviewerError("The Graph request ID is invalid.")
            rejected["request_id"] = normalized
            self.data["schema_version"] = "2"
        self.data["user"] = rejected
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


def checked_assignment_receipt(
    value: Any,
    reviewer_id: str,
    resource_id: str,
    role_id: str,
    expected_id: str | None = None,
) -> str:
    if (
        not isinstance(value, dict)
        or not isinstance(value.get("id"), str)
        or not re.fullmatch(r"[A-Za-z0-9_-]{1,256}", value["id"])
        or (expected_id is not None and value["id"] != expected_id)
        or value.get("principalType") != "User"
        or any(
            not isinstance(value.get(field), str) or value[field].casefold() != expected
            for field, expected in (
                ("principalId", reviewer_id),
                ("resourceId", resource_id),
                ("appRoleId", role_id),
            )
        )
    ):
        raise ReviewerError(
            "The assignment receipt could not be verified; inspect before retrying."
        )
    return value["id"]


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


def prompt_password(label: str = "reviewer") -> str:
    if not sys.stdin.isatty() or not sys.stderr.isatty():
        raise ReviewerError("Initial password entry requires an interactive terminal.")
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("error", getpass.GetPassWarning)
            password = getpass.getpass(f"Initial {label} password (not echoed): ")
            confirmation = getpass.getpass(f"Confirm initial {label} password: ")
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
                    journal.rejected_user(user_binding, error.request_id)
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
        receipt = checked_assignment_receipt(
            result, reviewer_id, snapshot.service_principal_id, snapshot.role_id
        )
        receipt_path = selected_path(
            f"/servicePrincipals/{snapshot.service_principal_id}/appRoleAssignedTo/{receipt}",
            "id",
            "principalId",
            "resourceId",
            "appRoleId",
            "principalType",
        )
        for attempt in range(5):
            try:
                observed = client.get(receipt_path)
            except GraphError as error:
                if error.status != 404:
                    raise
            else:
                checked_assignment_receipt(
                    observed,
                    reviewer_id,
                    snapshot.service_principal_id,
                    snapshot.role_id,
                    receipt,
                )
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


DEMO_SPEC_PATH = Path(__file__).with_name("demo-users.json")
DEMO_MATRIX = {
    "alice": (True, ("Workflow.User", "Order.Support")),
    "bob": (True, ("Workflow.User", "Order.Supervisor")),
    "charlie": (True, ("Workflow.User",)),
    "dana": (False, ()),
}


def load_demo_spec(path: Path) -> dict[str, tuple[bool, tuple[str, ...]]]:
    try:
        value = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, json.JSONDecodeError):
        raise ReviewerError("Demo specification cannot be read as JSON.") from None
    if (
        not isinstance(value, dict)
        or set(value) != {"schema_version", "kind", "scope", "users"}
        or (value["schema_version"], value["kind"], value["scope"])
        != ("1", "order-resolution-demo-users", "isolated-development")
        or not isinstance(value["users"], list)
    ):
        raise ReviewerError("Demo specification has an unexpected shape.")
    matrix = {}
    for item in value["users"]:
        if not isinstance(item, dict) or set(item) != {
            "alias",
            "account_enabled",
            "roles",
        }:
            raise ReviewerError("Demo user specification has an unexpected shape.")
        alias, enabled, roles = item["alias"], item["account_enabled"], item["roles"]
        if (
            not isinstance(alias, str)
            or alias in matrix
            or type(enabled) is not bool
            or not isinstance(roles, list)
            or not all(isinstance(role, str) for role in roles)
        ):
            raise ReviewerError("Demo user specification is invalid.")
        matrix[alias] = (enabled, tuple(roles))
    if matrix != DEMO_MATRIX:
        raise ReviewerError("Demo specification must match the approved actor matrix.")
    return matrix


class DemoJournal(ReviewerJournal):
    """Reuse the protected, locked and atomically persisted reviewer journal."""

    def __init__(
        self, path: Path, tenant: str, api: str, service: str, domain: str, prefix: str
    ):
        super().__init__(
            path, Target(tenant, api, tenant, f"{prefix or 'alice'}@{domain}", None)
        )
        self.target_hash = (
            fingerprint("demo-1", tenant, api, service, domain, prefix)
            if prefix
            else fingerprint("demo-generic-1", tenant, api, service, domain)
        )

    def _initial_data(self) -> dict[str, Any]:
        return {
            "schema_version": "demo-1",
            "target_hash": self.target_hash,
            "users": {},
            "assignments": {},
        }

    def _validate(self) -> None:
        data = self.data
        if (
            not isinstance(data, dict)
            or set(data) != {"schema_version", "target_hash", "users", "assignments"}
            or data["schema_version"] != "demo-1"
            or data["target_hash"] != self.target_hash
            or not isinstance(data["users"], dict)
            or not isinstance(data["assignments"], dict)
        ):
            raise ReviewerError("The demo journal does not match the selected target.")
        ids = set()
        for alias, item in data["users"].items():
            if (
                alias not in DEMO_MATRIX
                or not isinstance(item, dict)
                or set(item) != {"status", "id"}
                or item["status"]
                not in (
                    "pending",
                    "rejected",
                    "received",
                    "created",
                    "adopted",
                    "disable_pending",
                    "disabled",
                )
                or (
                    item["status"] in ("pending", "rejected") and item["id"] is not None
                )
            ):
                raise ReviewerError("The demo journal contains an invalid user record.")
            if item["status"] not in ("pending", "rejected"):
                identifier = guid(item["id"], "Journal user ID")
                if identifier in ids:
                    raise ReviewerError("Demo journal users must have distinct IDs.")
                ids.add(identifier)
        for key, item in data["assignments"].items():
            if (
                not isinstance(item, dict)
                or set(item)
                != {"alias", "role", "principal", "role_id", "status", "receipt"}
                or item["alias"] not in DEMO_MATRIX
                or item["role"] not in DEMO_MATRIX[item["alias"]][1]
                or key != f"{item['alias']}:{item['role']}"
                or item["status"]
                not in (
                    "pending",
                    "received",
                    "created",
                    "observed",
                    "delete_pending",
                    "deleted",
                )
            ):
                raise ReviewerError(
                    "The demo journal contains an invalid assignment record."
                )
            guid(item["principal"], "Journal principal ID")
            guid(item["role_id"], "Journal role ID")
            user = data["users"].get(item["alias"])
            if (
                not user
                or user["id"] != item["principal"]
                or user["status"] in ("pending", "rejected")
            ):
                raise ReviewerError(
                    "A demo assignment does not match its journal user."
                )
            if item["status"] in ("received", "created", "delete_pending", "deleted"):
                if not isinstance(item["receipt"], str) or not re.fullmatch(
                    r"[A-Za-z0-9_-]{1,256}", item["receipt"]
                ):
                    raise ReviewerError(
                        "The demo journal contains an invalid assignment receipt."
                    )
            elif item["receipt"] is not None:
                raise ReviewerError(
                    "The demo journal contains an invalid assignment receipt."
                )

    def put_user(self, alias: str, status: str, identifier: str | None) -> None:
        self.data["users"][alias] = {"status": status, "id": identifier}
        self._validate()
        self._save()

    def put_assignment(
        self,
        alias: str,
        role: str,
        principal: str,
        role_id: str,
        status: str,
        receipt: str | None,
    ) -> None:
        self.data["assignments"][f"{alias}:{role}"] = {
            "alias": alias,
            "role": role,
            "principal": principal,
            "role_id": role_id,
            "status": status,
            "receipt": receipt,
        }
        self._validate()
        self._save()


def demo_local_name(prefix: str, alias: str) -> str:
    return f"{prefix}-{alias}" if prefix else alias


def inspect_demo(
    client: GraphClient,
    tenant: str,
    api: str,
    service_id: str,
    domain: str,
    prefix: str,
    adoptions: dict[str, str] | None = None,
    *,
    cleanup: bool = False,
) -> tuple[
    dict[str, str], dict[str, dict[str, Any] | None], dict[str, list[dict[str, Any]]]
]:
    organizations = client.collection("/organization?$select=id,verifiedDomains")
    if (
        len(organizations) != 1
        or str(organizations[0].get("id", "")).casefold() != tenant
    ):
        raise ReviewerError(
            "Microsoft Graph tenant does not match the selected tenant."
        )
    domains = organizations[0].get("verifiedDomains")
    if not isinstance(domains, list) or not any(
        isinstance(item, dict)
        and str(item.get("name", "")).casefold() == domain
        and item.get("type") == "Managed"
        for item in domains
    ):
        raise ReviewerError("Demo domain must be a verified managed tenant domain.")
    application = client.get(
        selected_path(f"/applications(appId='{api}')", "id", "appId", "signInAudience")
    )
    service = client.get(
        selected_path(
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
        str(application.get("appId", "")).casefold() != api
        or application.get("signInAudience") != "AzureADMyOrg"
        or str(service.get("id", "")).casefold() != service_id
        or str(service.get("appId", "")).casefold() != api
        or str(service.get("appOwnerOrganizationId", "")).casefold() != tenant
        or service.get("accountEnabled") is not True
        or service.get("servicePrincipalType") != "Application"
    ):
        raise ReviewerError(
            "The selected API application and service principal do not match."
        )
    roles = service.get("appRoles")
    if not isinstance(roles, list):
        raise ReviewerError("The API app roles could not be verified.")
    role_ids = {}
    for role in ("Workflow.User", "Order.Support", "Order.Supervisor"):
        matches = [
            item
            for item in roles
            if isinstance(item, dict) and item.get("value") == role
        ]
        if (
            len(matches) != 1
            or matches[0].get("isEnabled") is not True
            or matches[0].get("allowedMemberTypes") != ["User"]
        ):
            raise ReviewerError("A required demo role is missing or not user-only.")
        role_ids[role] = guid(matches[0].get("id"), "Demo role ID")
        if (
            sum(
                str(item.get("id", "")).casefold() == role_ids[role]
                for item in roles
                if isinstance(item, dict)
            )
            != 1
        ):
            raise ReviewerError("A required demo role ID is not unique.")

    def inventory_for(filter_expression: str) -> list[dict[str, Any]]:
        query = urlencode(
            {
                "$filter": filter_expression,
                "$select": "id,userPrincipalName,displayName,userType,accountEnabled,onPremisesSyncEnabled",
            }
        )
        return client.collection(f"/users?{query}")

    inventory = (
        inventory_for(f"startswith(userPrincipalName,'{prefix}-')") if prefix else None
    )
    adoptions = adoptions or {}
    users = {}
    grants = {}
    for alias, (enabled, _) in DEMO_MATRIX.items():
        upn = f"{demo_local_name(prefix, alias)}@{domain}"
        candidates = (
            inventory
            if inventory is not None
            else inventory_for(f"userPrincipalName eq '{upn}'")
        )
        matches = [
            item
            for item in candidates
            if str(item.get("userPrincipalName", "")).casefold() == upn
        ]
        if len(matches) > 1:
            raise ReviewerError(f"Duplicate demo user UPN for {alias}.")
        # A direct lookup catches an eventually-consistent inventory omission.
        try:
            direct = client.get(
                selected_path(
                    f"/users/{quote(upn, safe='')}",
                    "id",
                    "userPrincipalName",
                    "displayName",
                    "userType",
                    "accountEnabled",
                    "onPremisesSyncEnabled",
                )
            )
        except GraphError as error:
            if error.status != 404:
                raise
            direct = None
        if matches and (direct is None or matches[0].get("id") != direct.get("id")):
            raise ReviewerError(
                f"Inconsistent demo inventory for {alias}; retry inspection."
            )
        if direct is not None:
            identifier = guid(direct.get("id"), "Demo user object ID")
            if adoptions.get(alias) != identifier:
                raise ReviewerError(
                    f"Existing demo user {alias} collides; explicit adoption with its expected object ID is required."
                )
            if (
                str(direct.get("userPrincipalName", "")).casefold() != upn
                or (not prefix and direct.get("displayName") != alias.title())
                or direct.get("userType") != "Member"
                or (not cleanup and direct.get("accountEnabled") is not enabled)
                or (cleanup and type(direct.get("accountEnabled")) is not bool)
                or "onPremisesSyncEnabled" not in direct
                or (
                    direct["onPremisesSyncEnabled"] is not False
                    and direct["onPremisesSyncEnabled"] is not None
                )
            ):
                raise ReviewerError(
                    f"Demo user {alias} has incompatible account properties."
                )
            query = urlencode(
                {"$filter": f"resourceId eq {service_id}", "$count": "true"}
            )
            assigned = client.collection(
                f"/users/{identifier}/appRoleAssignments?{query}"
            )
            allowed = {role_ids[role] for role in DEMO_MATRIX[alias][1]}
            seen = set()
            for item in assigned:
                role_id = str(item.get("appRoleId", "")).casefold()
                if (
                    str(item.get("resourceId", "")).casefold() != service_id
                    or str(item.get("principalId", "")).casefold() != identifier
                    or item.get("principalType") != "User"
                    or (not cleanup and role_id not in allowed)
                    or (not cleanup and role_id in seen)
                ):
                    raise ReviewerError(
                        f"Demo user {alias} has conflicting API assignments; no assignments were removed."
                    )
                seen.add(role_id)
            grants[alias] = assigned
        elif alias in adoptions:
            raise ReviewerError(f"The expected demo user {alias} was not found.")
        users[alias] = direct
    return role_ids, users, grants


def demo_snapshot(
    client: GraphClient,
    journal: DemoJournal,
    tenant: str,
    api: str,
    service: str,
    domain: str,
    prefix: str,
    adoptions: dict[str, str],
    *,
    cleanup: bool = False,
) -> tuple[
    dict[str, str], dict[str, dict[str, Any] | None], dict[str, list[dict[str, Any]]]
]:
    expected = dict(adoptions)
    for alias, item in journal.data["users"].items():
        identifier = item["id"]
        if identifier is not None:
            if alias in expected and expected[alias] != identifier:
                raise ReviewerError(f"Adoption conflicts with the journal for {alias}.")
            expected[alias] = identifier
    return inspect_demo(
        client, tenant, api, service, domain, prefix, expected, cleanup=cleanup
    )


def demo_apply(
    client: GraphClient,
    journal: DemoJournal,
    tenant: str,
    api: str,
    service: str,
    domain: str,
    prefix: str,
    adoptions: dict[str, str],
    password_provider: Callable[[str], str],
) -> list[dict[str, Any]]:
    def snapshot():
        return demo_snapshot(
            client, journal, tenant, api, service, domain, prefix, adoptions
        )

    def confirm_receipt(principal: str, role_id: str, receipt: str) -> dict[str, Any]:
        if not isinstance(receipt, str) or not re.fullmatch(
            r"[A-Za-z0-9_-]{1,256}", receipt
        ):
            raise ReviewerError("Invalid demo assignment receipt.")
        try:
            observed = client.get(
                selected_path(
                    f"/servicePrincipals/{service}/appRoleAssignedTo/{receipt}",
                    "id",
                    "principalId",
                    "resourceId",
                    "appRoleId",
                    "principalType",
                )
            )
        except GraphError as error:
            if error.status != 404:
                raise
            raise ReviewerError(
                "The demo assignment receipt is not yet observable; inspect before retrying."
            ) from None
        checked_assignment_receipt(observed, principal, service, role_id, receipt)
        return observed

    roles, users, grants = snapshot()
    confirmed_receipts = {}
    # Refuse unresolved writes before starting any new operation.
    for alias, record in journal.data["users"].items():
        if record["status"] in ("disabled", "disable_pending"):
            raise ReviewerError(
                "A cleaned-up demo account cannot be recreated or re-enabled automatically."
            )
        if record["status"] == "pending" and users[alias] is None:
            raise ReviewerError(
                f"User creation for {alias} has an unresolved outcome; do not retry."
            )
    for key, record in journal.data["assignments"].items():
        if record["status"] in ("deleted", "delete_pending"):
            raise ReviewerError("A cleanup operation cannot be reversed automatically.")
        if record["role_id"] != roles[record["role"]]:
            raise ReviewerError("A demo role ID changed since the journal was written.")
        observed = [
            item
            for item in grants.get(record["alias"], [])
            if str(item.get("appRoleId", "")).casefold() == record["role_id"]
        ]
        if record["status"] in ("received", "created"):
            if observed and observed[0].get("id") != record["receipt"]:
                raise ReviewerError("A journaled demo assignment receipt changed.")
            confirmed_receipts[key] = confirm_receipt(
                record["principal"], record["role_id"], record["receipt"]
            )
        elif not observed:
            raise ReviewerError(
                "A journaled demo assignment is missing or unresolved; do not retry."
            )
    output = []
    for alias, (enabled, desired_roles) in DEMO_MATRIX.items():
        current = users[alias]
        record = journal.data["users"].get(alias)
        if current is None:
            password = password_provider(alias)
            try:
                journal.put_user(alias, "pending", None)
                try:
                    response = client.post(
                        "/users",
                        {
                            "accountEnabled": enabled,
                            "displayName": f"Order demo {alias.title()}"
                            if prefix
                            else alias.title(),
                            "mailNickname": demo_local_name(prefix, alias),
                            "userPrincipalName": f"{demo_local_name(prefix, alias)}@{domain}",
                            "passwordProfile": {
                                "forceChangePasswordNextSignIn": True,
                                "password": password,
                            },
                        },
                    )
                except GraphError as error:
                    if error.status in (400, 403):
                        journal.put_user(alias, "rejected", None)
                    raise
            finally:
                del password
            identifier = guid(response.get("id"), "Created demo user ID")
            journal.put_user(alias, "received", identifier)
            roles, users, grants = snapshot()
            current = users[alias]
            if current is None or guid(current.get("id"), "Demo user ID") != identifier:
                raise ReviewerError(f"Created user {alias} is not yet verified.")
            journal.put_user(alias, "created", identifier)
            user_status = "created"
        else:
            identifier = guid(current.get("id"), "Demo user ID")
            if record is None or record["status"] in ("pending", "rejected"):
                if adoptions.get(alias) != identifier:
                    raise ReviewerError(
                        f"Existing user {alias} requires explicit adoption by object ID."
                    )
                journal.put_user(alias, "adopted", identifier)
                user_status = "adopted"
            elif record["status"] == "received":
                journal.put_user(alias, "created", identifier)
                user_status = "reconciled"
            else:
                user_status = "existing"
        for role in desired_roles:
            role_id = roles[role]
            key = f"{alias}:{role}"
            record = journal.data["assignments"].get(key)
            matches = [
                item
                for item in grants.get(alias, [])
                if str(item.get("appRoleId", "")).casefold() == role_id
            ]
            if not matches and key in confirmed_receipts:
                matches = [confirmed_receipts[key]]
            if record and (
                record["principal"] != identifier or record["role_id"] != role_id
            ):
                raise ReviewerError(
                    "A demo assignment does not match its journal binding."
                )
            if matches:
                if record and record["status"] == "received":
                    if matches[0].get("id") != record["receipt"]:
                        raise ReviewerError(
                            "The observed assignment does not match its receipt."
                        )
                    journal.put_assignment(
                        alias, role, identifier, role_id, "created", record["receipt"]
                    )
                elif record and record["status"] == "created":
                    if matches[0].get("id") != record["receipt"]:
                        raise ReviewerError("The owned assignment receipt has changed.")
                elif record is None or record["status"] == "pending":
                    # A lost acknowledgement cannot establish ownership.
                    journal.put_assignment(
                        alias, role, identifier, role_id, "observed", None
                    )
                continue
            if record is not None:
                raise ReviewerError(
                    f"Assignment for {alias} has an unresolved or missing receipt; do not retry."
                )
            journal.put_assignment(alias, role, identifier, role_id, "pending", None)
            response = client.post(
                f"/servicePrincipals/{service}/appRoleAssignedTo",
                {
                    "principalId": identifier,
                    "resourceId": service,
                    "appRoleId": role_id,
                },
            )
            receipt = checked_assignment_receipt(response, identifier, service, role_id)
            journal.put_assignment(
                alias, role, identifier, role_id, "received", receipt
            )
            roles, users, grants = snapshot()
            confirm_receipt(identifier, role_id, receipt)
            journal.put_assignment(alias, role, identifier, role_id, "created", receipt)
        output.append({"alias": alias, "user": user_status})
    return output


def demo_cleanup(
    client: GraphClient,
    journal: DemoJournal,
    tenant: str,
    api: str,
    service: str,
    domain: str,
    prefix: str,
    aliases: list[str],
    *,
    apply: bool,
) -> list[dict[str, str]]:
    if (
        not aliases
        or len(set(aliases)) != len(aliases)
        or any(alias not in DEMO_MATRIX for alias in aliases)
    ):
        raise ReviewerError("Cleanup requires distinct explicit demo aliases.")

    def snapshot():
        return demo_snapshot(
            client, journal, tenant, api, service, domain, prefix, {}, cleanup=True
        )

    roles, users, grants = snapshot()
    actions = []
    # Inspect the complete selection before any mutation.
    for alias in aliases:
        user = journal.data["users"].get(alias)
        if not user or user["status"] in ("pending", "rejected", "received"):
            raise ReviewerError(f"User {alias} lacks a confirmed ownership record.")
        for record in journal.data["assignments"].values():
            if record["alias"] != alias:
                continue
            if (
                record["principal"] != user["id"]
                or record["role_id"] != roles[record["role"]]
            ):
                raise ReviewerError(
                    "Cleanup assignment no longer matches its journal binding."
                )
            if record["status"] in ("pending", "received"):
                raise ReviewerError(
                    "Cleanup cannot use an unresolved assignment receipt."
                )
            if record["status"] == "delete_pending":
                raise ReviewerError(
                    "Assignment deletion has an unresolved outcome; independently reconcile it before cleanup."
                )
            if record["status"] == "created":
                observed = [
                    item
                    for item in grants.get(alias, [])
                    if item.get("id") == record["receipt"]
                ]
                if observed and (
                    len(observed) != 1
                    or str(observed[0].get("appRoleId", "")).casefold()
                    != record["role_id"]
                ):
                    raise ReviewerError(
                        "Cleanup receipt no longer matches its assignment."
                    )
                if not observed:
                    raise ReviewerError(
                        "Owned assignment is not observable; reconcile before cleanup."
                    )
                actions.append(
                    {
                        "alias": alias,
                        "action": "remove owned assignment",
                        "role": record["role"],
                    }
                )
        if user["status"] == "disabled" and users[alias]["accountEnabled"]:
            raise ReviewerError(
                f"Previously disabled user {alias} is enabled; independently reconcile before cleanup."
            )
        if (
            prefix
            and user["status"] in ("created", "disable_pending")
            and users[alias]["accountEnabled"]
        ):
            if user["status"] == "disable_pending":
                raise ReviewerError(
                    "Account disablement has an unresolved outcome; do not retry."
                )
            actions.append({"alias": alias, "action": "disable owned account"})
    if not apply:
        return actions
    for alias in aliases:
        user = journal.data["users"][alias]
        for record in list(journal.data["assignments"].values()):
            if record["alias"] != alias or record["status"] != "created":
                continue
            journal.put_assignment(
                alias,
                record["role"],
                record["principal"],
                record["role_id"],
                "delete_pending",
                record["receipt"],
            )
            client.delete_demo_assignment(service, record["receipt"])
            journal.put_assignment(
                alias,
                record["role"],
                record["principal"],
                record["role_id"],
                "deleted",
                record["receipt"],
            )
        if prefix and user["status"] in ("created", "disable_pending"):
            if user["status"] == "created" and users[alias]["accountEnabled"]:
                journal.put_user(alias, "disable_pending", user["id"])
                client.disable_demo_user(user["id"])
            _, users, grants = snapshot()
            if users[alias]["accountEnabled"]:
                raise ReviewerError(
                    "Disabled account remains enabled; inspect before retrying."
                )
            journal.put_user(alias, "disabled", user["id"])
    return actions


def demo_main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(
        description="Plan or explicitly reconcile isolated development demo identities."
    )
    parser.add_argument("--spec", type=Path, default=DEMO_SPEC_PATH)
    parser.add_argument("--inspect", action="store_true")
    parser.add_argument("--apply", action="store_true")
    parser.add_argument(
        "--discard-generated-passwords",
        action="store_true",
        help=(
            "Generate and discard initial passwords for new demo users; "
            "an administrator must reset each active account before sign-in."
        ),
    )
    parser.add_argument(
        "--cleanup",
        action="store_true",
        help="Plan cleanup; combine with --apply and --confirm-cleanup to execute.",
    )
    parser.add_argument(
        "--cleanup-alias",
        action="append",
        default=[],
        metavar="ALIAS",
        help="Select an explicit journaled alias for cleanup; may be repeated.",
    )
    parser.add_argument("--confirm-cleanup", action="store_true")
    parser.add_argument(
        "--journal", type=Path, help="Absolute private journal outside the project."
    )
    parser.add_argument("--confirm-isolated-development", action="store_true")
    parser.add_argument("--tenant-id")
    parser.add_argument("--api-client-id")
    parser.add_argument("--service-principal-id")
    parser.add_argument("--domain")
    parser.add_argument("--prefix")
    parser.add_argument(
        "--generic-names",
        action="store_true",
        help="Opt in to shared Alice/Bob/Charlie/Dana names; cleanup retains accounts.",
    )
    parser.add_argument(
        "--adopt", action="append", default=[], metavar="ALIAS=OBJECT_ID"
    )
    args = parser.parse_args(argv)
    try:
        matrix = load_demo_spec(args.spec)
        if args.generic_names and args.prefix is not None:
            raise ReviewerError("Choose generic names or a prefix, not both.")
        if args.inspect and (args.apply or args.cleanup):
            raise ReviewerError("Choose inspection, apply, or cleanup.")
        if args.discard_generated_passwords and (
            not args.apply or args.cleanup or args.inspect
        ):
            raise ReviewerError(
                "Discarded generated passwords require demo apply without cleanup."
            )
        if args.confirm_cleanup and not (args.cleanup and args.apply):
            raise ReviewerError("Cleanup confirmation requires --cleanup --apply.")
        if args.cleanup_alias and not args.cleanup:
            raise ReviewerError("Cleanup aliases require --cleanup.")
        if args.cleanup and args.apply and not args.confirm_cleanup:
            raise ReviewerError("Cleanup apply requires --confirm-cleanup.")
        if args.cleanup and args.adopt:
            raise ReviewerError("Cleanup uses journal ownership, not adoption inputs.")
        connected = args.inspect or args.apply or args.cleanup
        if args.adopt and not connected:
            raise ReviewerError("Adoption inputs require connected operation.")
        if (args.apply or args.cleanup) and args.journal is None:
            raise ReviewerError("Apply and cleanup require a private journal.")
        if (
            args.journal is not None
            and (args.cleanup or args.inspect)
            and not args.journal.is_file()
        ):
            raise ReviewerError(
                "Read-only inspection and cleanup require an existing journal."
            )
        result: dict[str, Any] = {
            "mode": "offline-plan",
            "users": [
                {"alias": alias, "account_enabled": enabled, "roles": list(roles)}
                for alias, (enabled, roles) in matrix.items()
            ],
            "live_state": "not inspected",
            "apply": "explicit authorization required",
            "cleanup": "explicit aliases and separate authorization required",
            "naming": "generic" if args.generic_names else "prefixed",
        }
        if connected:
            if not args.confirm_isolated_development:
                raise ReviewerError(
                    "Connected inspection requires --confirm-isolated-development."
                )
            tenant = guid(args.tenant_id, "Tenant ID")
            api = guid(args.api_client_id, "API client ID")
            service_id = guid(args.service_principal_id, "Service principal ID")
            domain = (args.domain or "").casefold()
            prefix = (args.prefix or "").casefold()
            if not args.generic_names and not re.fullmatch(
                r"[a-z0-9](?:[a-z0-9-]{1,28}[a-z0-9])", prefix
            ):
                raise ReviewerError(
                    "Prefix must contain 3 to 30 lowercase letters, digits or internal hyphens."
                )
            if (
                not re.fullmatch(r"[a-z0-9](?:[a-z0-9.-]{0,251}[a-z0-9])?", domain)
                or ".." in domain
            ):
                raise ReviewerError("Demo domain is invalid.")
            adoptions = {}
            for entry in args.adopt:
                alias, separator, identifier = entry.partition("=")
                if not separator or alias not in matrix or alias in adoptions:
                    raise ReviewerError(
                        "Each adoption must name one distinct demo alias and expected object ID."
                    )
                adoptions[alias] = guid(identifier, "Expected demo user object ID")
            if len(set(adoptions.values())) != len(adoptions):
                raise ReviewerError(
                    "Demo aliases must use distinct expected object IDs."
                )
            target = Target(tenant, api, tenant, f"{prefix or 'alice'}@{domain}", None)
            client = graph_client(target)
            if args.cleanup:
                if args.apply:
                    client.allow_demo_cleanup = True
                with DemoJournal(
                    args.journal, tenant, api, service_id, domain, prefix
                ) as journal:
                    actions = demo_cleanup(
                        client,
                        journal,
                        tenant,
                        api,
                        service_id,
                        domain,
                        prefix,
                        args.cleanup_alias,
                        apply=args.apply,
                    )
                result = {
                    "mode": "cleanup-applied" if args.apply else "cleanup-plan",
                    "actions": actions,
                    "sign_in": "not verified",
                    "assignment_consistency": "eventually consistent; verify cleanup independently",
                }
                if args.generic_names:
                    result["accounts"] = "retained; may be shared by other applications"
            elif args.apply:
                with DemoJournal(
                    args.journal, tenant, api, service_id, domain, prefix
                ) as journal:
                    actions = demo_apply(
                        client,
                        journal,
                        tenant,
                        api,
                        service_id,
                        domain,
                        prefix,
                        adoptions,
                        (
                            lambda _alias: "Aa9!" + secrets.token_urlsafe(32)
                            if args.discard_generated_passwords
                            else prompt_password(f"demo {_alias}")
                        ),
                    )
                result = {
                    "mode": "applied",
                    "users": actions,
                    "sign_in": "not verified",
                }
                if args.discard_generated_passwords:
                    result["credential_setup"] = (
                        "Generated initial passwords are not retained; administrator "
                        "reset is required for new active accounts."
                    )
            else:
                if args.journal:
                    with DemoJournal(
                        args.journal, tenant, api, service_id, domain, prefix
                    ) as journal:
                        roles, users, grants = demo_snapshot(
                            client,
                            journal,
                            tenant,
                            api,
                            service_id,
                            domain,
                            prefix,
                            adoptions,
                        )
                else:
                    roles, users, grants = inspect_demo(
                        client, tenant, api, service_id, domain, prefix, adoptions
                    )
                result["mode"] = "read-only-inspection"
                result["live_state"] = "inspected; sign-in not verified"
                for item in result["users"]:
                    alias = item["alias"]
                    item["user"] = "existing" if users[alias] else "absent"
                    assigned = {
                        str(grant.get("appRoleId", "")).casefold()
                        for grant in grants.get(alias, [])
                    }
                    item["missing_roles"] = [
                        role for role in item["roles"] if roles[role] not in assigned
                    ]
        result["naming"] = "generic" if args.generic_names else "prefixed"
        print(json.dumps(result, indent=2))
        return 0
    except ReviewerError as error:
        print(f"Demo identity setup failed: {error}", file=sys.stderr)
        return 1


def main(argv: list[str] | None = None) -> int:
    argv = sys.argv[1:] if argv is None else argv
    if argv and argv[0] == "demo":
        return demo_main(argv[1:])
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
