"""Build offline Foundry IQ definitions; this module never submits them."""

from __future__ import annotations

import re
from dataclasses import dataclass
from urllib.parse import unquote, urlsplit
from uuid import UUID

API_VERSION = "2026-11-01-preview"
_NAME = re.compile(r"[a-z0-9][a-z0-9-]{1,127}")
_SHAREPOINT_HOST = re.compile(r"[a-z0-9][a-z0-9-]*\.sharepoint\.com")
_FOUNDRY_HOST = re.compile(r"[a-z0-9][a-z0-9-]*\.services\.ai\.azure\.com")


def _name(value: str) -> str:
    if not _NAME.fullmatch(value):
        raise ValueError("Invalid knowledge source or knowledge base name.")
    return value


def _endpoint(value: str, host: re.Pattern[str], *, allow_path: bool) -> str:
    parts = urlsplit(value)
    if (
        parts.scheme != "https"
        or not host.fullmatch(parts.netloc)
        or parts.query
        or parts.fragment
        or (not allow_path and parts.path not in ("", "/"))
        or any(ord(char) < 32 or ord(char) == 127 for char in value)
    ):
        raise ValueError("Invalid canonical HTTPS endpoint.")
    path = unquote(parts.path)
    # Prevent query delimiter injection, including double-encoded delimiters.
    if (
        any(char in path for char in (";", "%", "\\", "?", "#"))
        or any(ord(char) < 32 or ord(char) == 127 for char in path)
        or any(segment in {".", ".."} for segment in path.split("/"))
        or "//" in path
    ):
        raise ValueError("Invalid SharePoint path.")
    return value.rstrip("/")


@dataclass(frozen=True)
class Model:
    resource_endpoint: str
    deployment: str
    name: str

    def parameters(self) -> dict[str, str]:
        endpoint = _endpoint(self.resource_endpoint, _FOUNDRY_HOST, allow_path=False)
        if not self.deployment.strip() or not self.name.strip():
            raise ValueError("An exact deployment and model name are required.")
        return {
            "resourceUri": endpoint,
            "deploymentId": self.deployment,
            "modelName": self.name,
        }


def indexed_sharepoint_source(
    *,
    name: str,
    site_url: str,
    library_url: str,
    tenant_id: str,
    ingestion_app_id: str,
    search_system_identity_client_id: str,
    embedding: Model,
    image_description: Model,
) -> dict[str, object]:
    """Configure one explicitly selected library with native ACL-aware enrichment."""
    _name(name)
    site = _endpoint(site_url, _SHAREPOINT_HOST, allow_path=True)
    library = _endpoint(library_url, _SHAREPOINT_HOST, allow_path=True)
    site_parts, library_parts = urlsplit(site), urlsplit(library)
    if (
        site_parts.netloc != library_parts.netloc
        or not unquote(library_parts.path).startswith(unquote(site_parts.path).rstrip("/") + "/")
        or not unquote(library_parts.path).strip("/")
    ):
        raise ValueError("The library must be within the selected SharePoint site.")
    connection = (
        f"SharePointOnlineEndpoint={site};"
        f"ApplicationId={UUID(ingestion_app_id)};"
        f"TenantId={UUID(tenant_id)};"
        f"FederatedCredentialApplicationId={UUID(search_system_identity_client_id)}"
    )
    return {
        "name": name,
        "kind": "indexedSharePoint",
        "indexedSharePointParameters": {
            "connectionString": connection,
            "containerName": "useQuery",
            "query": f"includeLibrary={library}",
            "ingestionParameters": {
                "networkAccessMode": "public",
                "contentExtractionMode": "standard",
                "ingestionPermissionOptions": ["userIds", "groupIds"],
                "aiServices": {"uri": image_description.parameters()["resourceUri"]},
                "embeddingModel": {
                    "kind": "azureOpenAI",
                    "azureOpenAIParameters": embedding.parameters(),
                },
                "chatCompletionModel": {
                    "kind": "azureOpenAI",
                    "azureOpenAIParameters": image_description.parameters(),
                },
                "disableImageVerbalization": False,
            },
        },
    }


def knowledge_base(
    *, name: str, source_names: tuple[str, str, str], retrieval_model: Model
) -> dict[str, object]:
    """Configure extractive, model-planned retrieval over exactly three sources."""
    _name(name)
    if len(source_names) != 3 or len(set(source_names)) != 3:
        raise ValueError("Exactly three distinct knowledge sources are required.")
    for source in source_names:
        _name(source)
    return {
        "name": name,
        "knowledgeSources": [{"name": source} for source in source_names],
        "models": [{"kind": "azureOpenAI", "azureOpenAIParameters": retrieval_model.parameters()}],
        "retrievalReasoningEffort": {"kind": "low"},
        "outputMode": "extractiveData",
    }
