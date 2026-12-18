"""Scoped fixture preparation. Never called by the agent or web application."""

from __future__ import annotations

import hashlib
import json
import os
from collections.abc import Callable
from pathlib import Path
from typing import Protocol
from urllib.error import HTTPError, URLError
from urllib.parse import quote, urlsplit
from urllib.request import HTTPRedirectHandler, Request, build_opener
from uuid import UUID

from knowledge_agent.preflight import AzureReader, JsonObject, collect, object_value

GRAPH = "https://graph.microsoft.com/v1.0"
SCOPES = [
    "https://graph.microsoft.com/Sites.Manage.All",
    "https://graph.microsoft.com/Files.ReadWrite.All",
    "https://graph.microsoft.com/User.Read",
]


class PreparationError(Exception):
    """Sanitized operator error; no remote error bodies or tokens."""


class Graph(Protocol):
    def get(self, url: str) -> JsonObject: ...

    def write(self, method: str, path: str, body: bytes, content_type: str) -> JsonObject: ...


class GraphClient(AzureReader):
    def __init__(self, token: Callable[[], str]) -> None:
        super().__init__(lambda _: token())
        self._access = token

    def write(self, method: str, path: str, body: bytes, content_type: str) -> JsonObject:
        if method not in {"POST", "PUT"} or not path.startswith("/sites/"):
            raise ValueError("Only scoped SharePoint fixture writes are supported.")
        resource, separator, query = path.partition("?")
        if (
            (separator and query != "@microsoft.graph.conflictBehavior=fail")
            or "#" in resource
            or len(body) > 20 * 1024 * 1024
        ):
            raise ValueError("Invalid fixture request.")

        class NoRedirect(HTTPRedirectHandler):
            def redirect_request(
                self, req: Request, fp: object, code: int, msg: str, headers: object, newurl: str
            ) -> None:
                return None

        request = Request(  # noqa: S310 - fixed Graph origin, no redirects.
            GRAPH + path,
            data=body,
            method=method,
            headers={
                "Authorization": f"Bearer {self._access()}",
                "Content-Type": content_type,
                "Accept": "application/json",
            },
        )
        try:
            with build_opener(NoRedirect()).open(request, timeout=60) as response:
                result = response.read(4 * 1024 * 1024 + 1)
            if len(result) > 4 * 1024 * 1024:
                raise PreparationError("Unconfirmed write: oversized response; reconcile first.")
            return object_value(json.loads(result), "Graph response")
        except HTTPError as error:
            raise PreparationError(
                f"Write returned HTTP {error.code}; retained intent, "
                "reconcile before another write."
            ) from None
        except (URLError, OSError, ValueError):
            raise PreparationError("Unconfirmed write; retained intent, reconcile first.") from None


def segment(value: str) -> str:
    return quote(value, safe="")


class Preparation:
    def __init__(self, graph: Graph, config: JsonObject, state_path: Path) -> None:
        self.graph = graph
        self.config = config
        self.state_path = state_path
        self.fixture = str(UUID(str(config["fixture_id"])))
        self.site = str(config["site_id"])
        self.prefix = f"/sites/{segment(self.site)}"
        self.host = str(config["sharepoint_host"])
        if not self.host.endswith(".sharepoint.com") or "/" in self.host:
            raise ValueError("Use the confirmed SharePoint host.")
        self.primary = str(UUID(str(config["primary_object_id"])))
        self.readers = {
            "HR": [self.primary, str(UUID(str(config["employee_a_object_id"])))],
            "Finance": [self.primary, str(UUID(str(config["employee_b_object_id"])))],
            "Operations": [self.primary, str(UUID(str(config["employee_b_object_id"])))],
        }
        if len(set(self.readers["HR"] + self.readers["Finance"])) != 3:
            raise ValueError("Three distinct target-tenant object IDs are required.")
        binding = hashlib.sha256(json.dumps(config, sort_keys=True).encode()).hexdigest()
        if state_path.exists():
            state = object_value(json.loads(state_path.read_text()), "state")
            if state.get("binding") != binding:
                raise PreparationError("State belongs to different configuration.")
            self.state = state
        else:
            self.state = {"binding": binding, "operations": {}}
        self.operations = object_value(self.state["operations"], "operations")

    def save(self) -> None:
        temporary = self.state_path.with_suffix(".pending")
        with temporary.open("x", encoding="utf-8") as target:
            json.dump(self.state, target, indent=2)
            target.flush()
            os.fsync(target.fileno())
        temporary.replace(self.state_path)

    def verify_target(self) -> None:
        me = self.graph.get(f"{GRAPH}/me?$select=id")
        site = self.graph.get(f"{GRAPH}{self.prefix}?$select=webUrl")
        url = urlsplit(str(site.get("webUrl", "")))
        if me.get("id") != self.primary or url.scheme != "https" or url.netloc != self.host:
            raise PreparationError("Operator or SharePoint site does not match approved config.")

    def effect(
        self,
        key: str,
        method: str,
        path: str,
        body: bytes,
        content_type: str = "application/json",
        expected_recipients: set[str] | None = None,
        expected_role: str = "read",
    ) -> JsonObject:
        digest = hashlib.sha256(body).hexdigest()
        previous = self.operations.get(key)
        if previous is not None:
            entry = object_value(previous, "operation")
            if entry.get("request_sha256") != digest or entry.get("path") != path:
                raise PreparationError("Changed operation; preserve original state for review.")
            if entry.get("status") != "confirmed":
                raise PreparationError(
                    "Unconfirmed prior effect. Read authoritative state; no automatic replay."
                )
            return object_value(entry["result"], "confirmed result")
        self.operations[key] = {
            "status": "pending",
            "request_sha256": digest,
            "path": path,
        }
        self.save()
        result = self.graph.write(method, path, body, content_type)
        grants = result.get("value")
        if expected_recipients is not None:
            actual: set[str] = set()
            if not isinstance(grants, list) or not grants:
                raise PreparationError("No verifiable permission receipt; reconcile first.")
            for grant in grants:
                if (
                    not isinstance(grant, dict)
                    or not isinstance(grant.get("id"), str)
                    or grant.get("roles") != [expected_role]
                    or "error" in grant
                ):
                    raise PreparationError("Incomplete permission receipt; reconcile first.")
                identities = grant.get("grantedToIdentitiesV2", [])
                if not isinstance(identities, list):
                    raise PreparationError("Invalid permission identity receipt.")
                if "grantedToV2" in grant:
                    identities = [*identities, grant["grantedToV2"]]
                for identity in identities:
                    user = identity.get("user") if isinstance(identity, dict) else None
                    if not isinstance(user, dict) or not isinstance(user.get("id"), str):
                        raise PreparationError("Unverifiable permission identity; reconcile first.")
                    actual.add(user["id"])
            if actual != expected_recipients:
                raise PreparationError("Permission recipients differ from intent; reconcile first.")
        elif not isinstance(result.get("id"), str):
            raise PreparationError("Write response has no receipt; reconcile before continuing.")
        # Persist only minimal identifiers, never invitation details or source content.
        receipt: JsonObject = {"id": result["id"]} if "id" in result else {"granted": True}
        self.operations[key] = {
            "status": "confirmed",
            "request_sha256": digest,
            "path": path,
            "result": receipt,
        }
        self.save()
        return receipt

    def libraries(self) -> dict[str, str]:
        self.verify_target()
        existing = collect(self.graph, f"{GRAPH}{self.prefix}/lists?$select=id,displayName")
        result = {}
        for department in self.readers:
            key = f"library:{department}"
            name = f"KnowledgeAgent-{department}-{self.fixture}"
            previous = self.operations.get(key)
            if previous is None and any(item.get("displayName") == name for item in existing):
                raise PreparationError("Unowned library name collision; no existing list modified.")
            body = json.dumps(
                {
                    "displayName": name,
                    "description": f"Synthetic Knowledge Agent fixture {self.fixture}",
                    "list": {"template": "documentLibrary"},
                }
            ).encode()
            receipt = self.effect(key, "POST", f"{self.prefix}/lists", body)
            identifier = receipt.get("id")
            if not isinstance(identifier, str):
                raise PreparationError("Missing library ID.")
            if previous is not None and not any(item.get("id") == identifier for item in existing):
                raise PreparationError("Previously confirmed library is missing; stop for review.")
            result[department] = identifier
        return result

    def invite(self, key: str, item_path: str, department: str) -> None:
        # Preserve the provisioning operator's write authority, not employees' write access.
        for suffix, recipients, role in (
            ("operator", {self.primary}, "write"),
            ("readers", set(self.readers[department]) - {self.primary}, "read"),
        ):
            self.effect(
                f"{key}:{suffix}",
                "POST",
                f"{item_path}/invite",
                json.dumps(
                    {
                        "recipients": [
                            {"objectId": identifier} for identifier in sorted(recipients)
                        ],
                        "roles": [role],
                        "requireSignIn": True,
                        "sendInvitation": False,
                        "retainInheritedPermissions": False,
                    }
                ).encode(),
                expected_recipients=recipients,
                expected_role=role,
            )

    def upload(self, corpus_path: Path) -> None:
        manifest = object_value(json.loads((corpus_path / "manifest.json").read_text()), "corpus")
        entries = manifest.get("documents")
        if not isinstance(entries, list) or not entries or len(entries) > 6:
            raise ValueError("Expected the approved bounded corpus manifest.")
        prepared: list[tuple[str, str, bytes]] = []
        for raw in entries:
            entry = object_value(raw, "document")
            name, department = str(entry["name"]), str(entry["department"])
            if Path(name).name != name or department not in self.readers:
                raise ValueError("Invalid corpus path or department.")
            data = (corpus_path / name).read_bytes()
            if len(data) > 20 * 1024 * 1024 or (
                hashlib.sha256(data).hexdigest() != entry["output_sha256"]
            ):
                raise ValueError("Corpus integrity/size check failed before any write.")
            prepared.append((name, department, data))
        libraries = self.libraries()
        for department, identifier in libraries.items():
            self.invite(
                f"library-acl:{department}",
                f"{self.prefix}/lists/{segment(identifier)}/drive/root",
                department,
            )
        for name, department, data in prepared:
            drive = f"{self.prefix}/lists/{segment(libraries[department])}/drive"
            self.effect(
                f"upload:{name}",
                "PUT",
                f"{drive}/root:/{segment(name)}:/content?@microsoft.graph.conflictBehavior=fail",
                data,
                "application/octet-stream",
            )
            # Each file has an explicit ACL, including the required unique-ACL fixture.
            receipt = object_value(
                object_value(self.operations[f"upload:{name}"], "upload")["result"], "receipt"
            )
            self.invite(
                f"file-acl:{name}", f"{drive}/items/{segment(str(receipt['id']))}", department
            )
