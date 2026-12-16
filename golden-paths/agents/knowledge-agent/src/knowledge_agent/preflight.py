"""Read-only, explicit-tenant preflight without default-account or cloud mutations."""

from __future__ import annotations

import json
from collections.abc import Callable
from dataclasses import asdict, dataclass
from typing import Literal, Protocol, cast
from urllib.error import HTTPError, URLError
from urllib.parse import quote, urlsplit
from urllib.request import HTTPRedirectHandler, Request, build_opener
from uuid import UUID

Status = Literal["passed", "failed", "blocked", "unverified"]
JsonObject = dict[str, object]
REQUIRED_PLANS = frozenset({"SHAREPOINTENTERPRISE", "TEAMS1"})


class ReadFailure(Exception):
    """A read failed; include status/code, never a response body or credential."""

    def __init__(self, status: int | None, code: str) -> None:
        self.status = status
        self.code = code
        super().__init__(f"Read failed (HTTP {status}, {code}).")


class Reader(Protocol):
    def get(self, url: str) -> JsonObject: ...


@dataclass(frozen=True)
class Check:
    id: str
    status: Status
    detail: str


@dataclass(frozen=True)
class Deployment:
    name: str
    subscription_id: str
    tenant_id: str


@dataclass(frozen=True)
class Config:
    tenant_id: str
    subscription_id: str
    personas: dict[str, str]
    preserved: tuple[Deployment, ...]

    @classmethod
    def parse(cls, raw: JsonObject) -> Config:
        tenant = _uuid(raw.get("tenant_id"))
        subscription = _uuid(raw.get("subscription_id"))
        personas = raw.get("personas")
        if not isinstance(personas, dict) or set(personas) != {
            "employee_a",
            "employee_b",
            "primary",
        }:
            raise ValueError("Provide exactly employee_a, employee_b and primary persona UPNs.")
        users: dict[str, str] = {}
        for key, value in personas.items():
            if (
                not isinstance(value, str)
                or value.count("@") != 1
                or any(c.isspace() or c in "/\\?" for c in value)
            ):
                raise ValueError("Each persona must be an exact UPN without slashes or whitespace.")
            users[str(key)] = value
        if len({v.casefold() for v in users.values()}) != 3:
            raise ValueError("Three distinct persona accounts are required.")
        preserved_raw = raw.get("preserved_deployments")
        if not isinstance(preserved_raw, list):
            raise ValueError("preserved_deployments must explicitly list existing environments.")
        deployments = []
        for entry in preserved_raw:
            if not isinstance(entry, dict) or not isinstance(entry.get("name"), str):
                raise ValueError("Each preserved deployment needs a name, subscription and tenant.")
            deployments.append(
                Deployment(
                    entry["name"],
                    _uuid(entry.get("subscription_id")),
                    _uuid(entry.get("tenant_id")),
                )
            )
        return cls(tenant, subscription, users, tuple(deployments))


def _uuid(value: object) -> str:
    if not isinstance(value, str):
        raise ValueError("Tenant and subscription IDs must be UUID strings.")
    return str(UUID(value))


def object_value(value: object, field: str) -> JsonObject:
    if not isinstance(value, dict) or not all(isinstance(k, str) for k in value):
        raise ValueError(f"{field} must be an object.")
    return cast(JsonObject, value)


def rows(payload: JsonObject) -> list[JsonObject]:
    value = payload.get("value")
    if not isinstance(value, list):
        raise ReadFailure(None, "InvalidCollection")
    return [object_value(item, "collection item") for item in value]


class AzureReader:
    def __init__(self, token: Callable[[str], str]) -> None:
        self._token = token

    def get(self, url: str) -> JsonObject:
        parsed = urlsplit(url)
        if (
            parsed.scheme != "https"
            or parsed.hostname not in {"graph.microsoft.com", "management.azure.com"}
            or parsed.username
            or parsed.password
            or parsed.port not in {None, 443}
            or parsed.fragment
        ):
            raise ValueError("Only canonical HTTPS Microsoft Graph/ARM read URLs are allowed.")
        audience = (
            "https://graph.microsoft.com/.default"
            if parsed.hostname == "graph.microsoft.com"
            else "https://management.azure.com/.default"
        )
        request = Request(  # noqa: S310 - exact HTTPS origin allowlist above; redirects disabled below.
            url,
            headers={
                "Authorization": f"Bearer {self._token(audience)}",
                "Accept": "application/json",
            },
            method="GET",
        )

        # Do not let a redirect carry the Authorization header to a different host.
        class NoRedirect(HTTPRedirectHandler):
            def redirect_request(
                self, req: Request, fp: object, code: int, msg: str, headers: object, newurl: str
            ) -> None:
                return None

        try:
            with build_opener(NoRedirect()).open(request, timeout=30) as response:
                body = response.read(4 * 1024 * 1024 + 1)
                if len(body) > 4 * 1024 * 1024:
                    raise ReadFailure(None, "ResponseTooLarge")
                return object_value(json.loads(body), "response")
        except HTTPError as exc:
            raise ReadFailure(exc.code, "HttpError") from None
        except URLError:
            raise ReadFailure(None, "NetworkError") from None
        except (json.JSONDecodeError, UnicodeDecodeError, ValueError):
            raise ReadFailure(None, "InvalidResponse") from None


def collect(reader: Reader, url: str) -> list[JsonObject]:
    origin = urlsplit(url)
    all_rows: list[JsonObject] = []
    seen: set[str] = set()
    while url:
        if url in seen or len(seen) >= 100:
            raise ReadFailure(None, "PaginationLimit")
        seen.add(url)
        parsed = urlsplit(url)
        if (
            parsed.scheme != origin.scheme
            or parsed.netloc != origin.netloc
            or parsed.path.rstrip("/") != origin.path.rstrip("/")
        ):
            raise ReadFailure(None, "UnsafeNextLink")
        payload = reader.get(url)
        all_rows.extend(rows(payload))
        next_link = payload.get("@odata.nextLink", payload.get("nextLink"))
        if next_link is not None and not isinstance(next_link, str):
            raise ReadFailure(None, "InvalidNextLink")
        url = next_link or ""
    return all_rows


def check_licenses(details: list[JsonObject]) -> bool:
    active: set[str] = set()
    for license_detail in details:
        plans = license_detail.get("servicePlans")
        if not isinstance(plans, list):
            raise ReadFailure(None, "InvalidLicenseDetails")
        for plan_raw in plans:
            plan = object_value(plan_raw, "service plan")
            if plan.get("provisioningStatus") == "Success" and isinstance(
                plan.get("servicePlanName"), str
            ):
                active.add(str(plan["servicePlanName"]))
    return REQUIRED_PLANS <= active


def run(config: Config, reader: Reader) -> list[Check]:
    checks: list[Check] = []

    def observe(id_: str, action: Callable[[], Check]) -> None:
        try:
            checks.append(action())
        except ReadFailure as exc:
            checks.append(Check(id_, "unverified", str(exc)))

    def subscription_check() -> Check:
        target = reader.get(
            f"https://management.azure.com/subscriptions/{config.subscription_id}"
            "?api-version=2022-12-01"
        )
        valid = (
            target.get("subscriptionId") == config.subscription_id
            and target.get("tenantId") == config.tenant_id
            and target.get("state") == "Enabled"
        )
        return Check(
            "target",
            "passed" if valid else "blocked",
            "ARM confirms enabled target and tenant."
            if valid
            else "ARM target/tenant/state mismatch.",
        )

    observe("target", subscription_check)

    def isolation_check() -> Check:
        if not config.preserved:
            return Check("isolation", "unverified", "No preserved deployment references supplied.")
        for old in config.preserved:
            actual = reader.get(
                f"https://management.azure.com/subscriptions/{old.subscription_id}"
                "?api-version=2022-12-01"
            )
            if (
                actual.get("subscriptionId") != old.subscription_id
                or actual.get("tenantId") != old.tenant_id
            ):
                return Check(
                    "isolation", "blocked", "Preserved environment reference not confirmed."
                )
            if old.subscription_id == config.subscription_id or old.tenant_id == config.tenant_id:
                return Check(
                    "isolation", "blocked", "A preserved environment shares tenant or target."
                )
        return Check(
            "isolation", "passed", "ARM confirms distinct tenant and subscription references."
        )

    observe("isolation", isolation_check)

    def conditional_access_check() -> Check:
        policies = collect(
            reader,
            "https://graph.microsoft.com/v1.0/identity/conditionalAccess/policies?$select=id,state",
        )
        states = {policy.get("state") for policy in policies}
        if not states <= {"enabled", "disabled", "enabledForReportingButNotEnforced"}:
            return Check("indexed-sharepoint-ca", "unverified", "Unknown Conditional Access state.")
        if "enabled" in states:
            return Check(
                "indexed-sharepoint-ca",
                "blocked",
                "Enabled Conditional Access: documented SharePoint ACL indexer incompatibility. "
                "Do not weaken policy or substitute application-only retrieval.",
            )
        return Check(
            "indexed-sharepoint-ca",
            "passed",
            "No enabled Conditional Access policies observed; "
            "other connector checks still required.",
        )

    observe("indexed-sharepoint-ca", conditional_access_check)

    for persona, upn in config.personas.items():

        def license_check(persona: str = persona, upn: str = upn) -> Check:
            licenses = collect(
                reader,
                f"https://graph.microsoft.com/v1.0/users/{quote(upn, safe='')}/licenseDetails",
            )
            active = check_licenses(licenses)
            return Check(
                f"license-{persona}",
                "passed" if active else "blocked",
                "SharePoint and Teams plans provisioned."
                if active
                else "Required SharePoint/Teams plan missing or not provisioned.",
            )

        observe(f"license-{persona}", license_check)

    def teams_check() -> Check:
        settings = reader.get("https://graph.microsoft.com/v1.0/teamwork/teamsAppSettings")
        if not isinstance(settings.get("allowUserRequestsForAppAccess"), bool):
            return Check("teams-settings", "unverified", "Teams settings shape not recognized.")
        return Check(
            "teams-settings",
            "unverified",
            "Settings readable; app-specific publishing/install approval and all persona "
            "runtime permissions still need independent verification.",
        )

    observe("teams-settings", teams_check)
    checks.append(
        Check(
            "phase-1-live",
            "unverified",
            "Preflight is not deployment or acceptance: native voice/IQ delegation, six files, "
            "source ACLs, every surface, memory, guardrails, evaluation and telemetry remain.",
        )
    )
    return checks


def report(checks: list[Check]) -> JsonObject:
    return {
        "kind": "read-only-preflight",
        "authorizes_mutation": False,
        "phase_1_accepted": False,
        "checks": [asdict(check) for check in checks],
    }
