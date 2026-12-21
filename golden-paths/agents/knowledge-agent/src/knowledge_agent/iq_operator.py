"""Create native Search objects, one at a time, in a verified Knowledge Agent foundation."""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Literal
from uuid import UUID

from azure.core import PipelineClient
from azure.core.credentials import TokenCredential
from azure.core.exceptions import AzureError
from azure.core.pipeline.policies import BearerTokenCredentialPolicy
from azure.core.rest import HttpRequest, HttpResponse
from azure.identity import AzureCliCredential

from knowledge_agent.iq import API_VERSION, Model, indexed_sharepoint_source, knowledge_base
from knowledge_agent.preflight import (
    AzureReader,
    JsonObject,
    Reader,
    ReadFailure,
    collect,
    object_value,
)

DEPARTMENTS = ("hr", "finance", "operations")
SOURCE_NAMES = ("knowledge-agent-hr", "knowledge-agent-finance", "knowledge-agent-operations")
KNOWLEDGE_BASE = "knowledge-agent-kb"
CA_POLICIES = "https://graph.microsoft.com/v1.0/identity/conditionalAccess/policies?$select=state"
ARM = "https://management.azure.com"
SEARCH_SCOPE = "https://search.azure.com/.default"


class OperationStopped(Exception):
    """Public-safe operator outcome; never includes private request/response data."""


def _text(data: JsonObject, key: str, pattern: str = r"\S.*") -> str:
    value = data.get(key)
    if not isinstance(value, str) or not re.fullmatch(pattern, value):
        raise ValueError(f"Missing or invalid {key}.")
    return value


def _verified_target(config: JsonObject, reader: Reader) -> tuple[str, str]:
    subscription = str(UUID(_text(config, "subscription_id")))
    tenant = str(UUID(_text(config, "tenant_id")))
    target = reader.get(f"{ARM}/subscriptions/{subscription}?api-version=2022-12-01")
    if (
        target.get("subscriptionId") != subscription
        or target.get("tenantId") != tenant
        or target.get("state") != "Enabled"
    ):
        raise OperationStopped("Approved tenant/subscription was not confirmed by ARM.")
    states = [policy.get("state") for policy in collect(reader, CA_POLICIES)]
    if "enabled" in states:
        raise OperationStopped(
            "Preflight stopped before Search submission: indexed SharePoint ACL ingestion "
            "is documented as unsupported with enabled Conditional Access."
        )
    if any(state not in ("disabled", "enabledForReportingButNotEnforced") for state in states):
        raise OperationStopped("Conditional Access compatibility could not be established.")

    group = _text(config, "resource_group", r"[A-Za-z0-9_-]+")
    foundry = _text(config, "foundry_account", r"[a-z0-9][a-z0-9-]+[a-z0-9]")
    search = _text(config, "search_service", r"[a-z0-9][a-z0-9-]+[a-z0-9]")
    root = f"{ARM}/subscriptions/{subscription}/resourceGroups/{group}/providers"
    for resource, version, expected_sku in (
        (f"Microsoft.CognitiveServices/accounts/{foundry}", "2025-06-01", "S0"),
        (f"Microsoft.Search/searchServices/{search}", "2026-11-01", "serverless"),
    ):
        body = reader.get(f"{root}/{resource}?api-version={version}")
        tags = object_value(body.get("tags"), "resource tags")
        properties = object_value(body.get("properties"), "resource properties")
        sku = object_value(body.get("sku"), "resource SKU")
        identity = object_value(body.get("identity"), "resource identity")
        if (
            tags.get("application") != "knowledge-agent"
            or sku.get("name") != expected_sku
            or properties.get("disableLocalAuth") is not True
            or properties.get("provisioningState") != "Succeeded"
            or identity.get("type") != "SystemAssigned"
        ):
            raise OperationStopped("Target is not the expected dedicated Entra-only foundation.")
    return f"https://{foundry}.services.ai.azure.com", f"https://{search}.search.windows.net"


def _body(config: JsonObject, endpoint: str, stage: int) -> JsonObject:
    def model(key: str) -> Model:
        settings = object_value(config.get(key), key)
        return Model(endpoint, _text(settings, "deployment"), _text(settings, "name"))

    if stage == 3:
        return knowledge_base(
            name=KNOWLEDGE_BASE,
            source_names=SOURCE_NAMES,
            retrieval_model=model("retrieval_model"),
        )
    libraries = object_value(config.get("libraries"), "libraries")
    if set(libraries) != set(DEPARTMENTS) or len({str(url) for url in libraries.values()}) != 3:
        raise OperationStopped("Exactly three distinct department library URLs are required.")
    return indexed_sharepoint_source(
        name=SOURCE_NAMES[stage],
        site_url=_text(config, "site_url"),
        library_url=_text(libraries, DEPARTMENTS[stage]),
        tenant_id=_text(config, "tenant_id"),
        ingestion_app_id=_text(config, "ingestion_app_id"),
        search_system_identity_client_id=_text(config, "search_system_identity_client_id"),
        embedding=model("embedding_model"),
        image_description=model("image_description_model"),
    )


def _send(
    client: PipelineClient[HttpRequest, HttpResponse],
    method: Literal["GET", "PUT"],
    url: str,
    body: JsonObject | None = None,
) -> JsonObject:
    headers = {"Accept": "application/json"}
    if method == "PUT":
        headers["If-None-Match"] = "*"
    request = HttpRequest(method, url, headers=headers, json=body)
    try:
        response = client.send_request(request, connection_timeout=15, read_timeout=45)
    except AzureError:
        if method == "PUT":
            raise OperationStopped(
                "Write outcome unknown. Reconcile this object before retrying."
            ) from None
        raise OperationStopped("Search status read failed.") from None
    if method == "PUT" and response.status_code not in (200, 201):
        if (
            200 <= response.status_code < 300
            or response.status_code in (409, 412, 429)
            or response.status_code >= 500
        ):
            raise OperationStopped(
                f"Search returned HTTP {response.status_code}. Reconcile before retrying; "
                "existing objects are never overwritten."
            )
        raise OperationStopped(f"Search rejected the create: HTTP {response.status_code}.")
    if method == "GET" and response.status_code != 200:
        raise OperationStopped(f"Search status read returned HTTP {response.status_code}.")
    try:
        return object_value(response.json(), "Search response")
    except ValueError:
        raise OperationStopped(
            "Search returned unexpected evidence. Inspect authoritative state before proceeding."
        ) from None


def _apply(credential: TokenCredential, endpoint: str, stage: int, payload: JsonObject) -> None:
    # Only the bearer policy is installed: no transport redirects or automatic write retries.
    with PipelineClient[HttpRequest, HttpResponse](
        base_url=endpoint, policies=[BearerTokenCredentialPolicy(credential, SEARCH_SCOPE)]
    ) as client:
        if stage == 3:
            for source in SOURCE_NAMES:
                status = _send(
                    client,
                    "GET",
                    f"{endpoint}/knowledgesources('{source}')/status?api-version={API_VERSION}",
                )
                last = status.get("lastSynchronizationState")
                failures = last.get("itemsUpdatesFailed") if isinstance(last, dict) else None
                if (
                    status.get("kind") != "indexedSharePoint"
                    or not isinstance(last, dict)
                    or last.get("status") != "success"
                    or not last.get("endTime")
                    or type(failures) is not int
                    or failures != 0
                ):
                    raise OperationStopped(
                        "Not all three indexed sources have synchronized cleanly."
                    )
            path = f"knowledgebases('{KNOWLEDGE_BASE}')"
        else:
            path = f"knowledgesources('{SOURCE_NAMES[stage]}')"
        result = _send(client, "PUT", f"{endpoint}/{path}?api-version={API_VERSION}", payload)
        if result.get("name") != payload["name"]:
            raise OperationStopped("Unexpected create receipt. Reconcile before retrying.")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", type=Path, required=True, help="External private JSON.")
    parser.add_argument("--stage", choices=(*DEPARTMENTS, "knowledge-base"))
    parser.add_argument("--apply", action="store_true", help="Submit one authorized create.")
    args = parser.parse_args()
    if args.apply and args.stage is None:
        parser.error("--apply requires one explicit --stage.")
    try:
        config = object_value(json.loads(args.config.read_text()), "configuration")
        tenant = str(UUID(_text(config, "tenant_id")))
        # Azure CLI rejects passing tenant and subscription together when acquiring a token.
        with AzureCliCredential(tenant_id=tenant, process_timeout=30) as credential:
            reader = AzureReader(lambda scope: credential.get_token(scope).token)
            foundry, search = _verified_target(config, reader)
            if args.stage is not None:
                step = (*DEPARTMENTS, "knowledge-base").index(args.stage)
                payload = _body(config, foundry, step)
                if args.apply:
                    _apply(credential, search, step, payload)
                    print("Object created. Read back actual settings before the next stage.")
                    return 0
        print("Read-only verification completed; no Search object submitted.")
        return 0
    except (OperationStopped, ReadFailure) as exc:
        print(str(exc), file=sys.stderr)
    except (ValueError, OSError):
        print("Invalid or unreadable private configuration or response.", file=sys.stderr)
    except AzureError:
        print("Explicit-tenant Azure credential unavailable or rejected.", file=sys.stderr)
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
