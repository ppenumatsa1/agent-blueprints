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


def _chunk_embedding(embedding: Model) -> dict[str, str]:
    parameters = embedding.parameters()
    if embedding.name != "text-embedding-3-small":
        raise ValueError("This chunk schema requires text-embedding-3-small with 1536 dimensions.")
    return parameters


def secured_chunk_index(*, name: str, embedding: Model) -> dict[str, object]:
    """Define native CU chunks for Entra user/group ACLs, without site-group resolution."""
    parameters = _chunk_embedding(embedding)
    return {
        "name": _name(name),
        "permissionFilterOption": "enabled",
        "fields": [
            {"name": "chunk_id", "type": "Edm.String", "key": True, "analyzer": "keyword"},
            {"name": "parent_id", "type": "Edm.String", "filterable": True, "searchable": False},
            {"name": "title", "type": "Edm.String", "searchable": True, "retrievable": True},
            {"name": "chunk", "type": "Edm.String", "searchable": True, "retrievable": True},
            {"name": "item_url", "type": "Edm.String", "searchable": False, "retrievable": True},
            {
                "name": "metadata_spo_item_path",
                "type": "Edm.String",
                "searchable": False,
                "retrievable": False,
            },
            *(
                {
                    "name": field,
                    "type": "Collection(Edm.String)",
                    "permissionFilter": permission,
                    "filterable": True,
                    "retrievable": False,
                }
                for field, permission in (("UserIds", "userIds"), ("GroupIds", "groupIds"))
            ),
            {"name": "page_from", "type": "Edm.Int32", "filterable": True, "retrievable": True},
            {"name": "page_to", "type": "Edm.Int32", "filterable": True, "retrievable": True},
            {
                "name": "text_vector",
                "type": "Collection(Edm.Single)",
                "searchable": True,
                "retrievable": False,
                "stored": False,
                "dimensions": 1536,
                "vectorSearchProfile": "profile",
            },
        ],
        "semantic": {
            "defaultConfiguration": "document-body",
            "configurations": [
                {
                    "name": "document-body",
                    "prioritizedFields": {
                        "titleField": {"fieldName": "title"},
                        "prioritizedContentFields": [{"fieldName": "chunk"}],
                    },
                }
            ],
        },
        "vectorSearch": {
            "algorithms": [{"name": "hnsw", "kind": "hnsw"}],
            "profiles": [
                {"name": "profile", "algorithm": "hnsw", "vectorizer": "query-vectorizer"}
            ],
            "vectorizers": [
                {
                    "name": "query-vectorizer",
                    "kind": "azureOpenAI",
                    "azureOpenAIParameters": parameters,
                }
            ],
        },
    }


def content_understanding_skillset(
    *, name: str, chunk_index_name: str, embedding: Model, image_description: Model | None = None
) -> dict[str, object]:
    """Define keyless native extraction, embeddings, and ACL-preserving projections."""
    _name(chunk_index_name)
    parameters = _chunk_embedding(embedding)
    extraction: dict[str, object] = {
        "@odata.type": "#Microsoft.Skills.Util.ContentUnderstandingSkill",
        "name": "extract",
        "context": "/document",
        "chunkingProperties": {"method": "semantic", "unit": "tokens", "maximumLength": 500},
        "extractionOptions": ["locationMetadata"],
        "inputs": [{"name": "file_data", "source": "/document/file_data"}],
        "outputs": [{"name": "text_sections", "targetName": "text_sections"}],
    }
    if image_description is not None:
        description = image_description.parameters()
        if description["resourceUri"] != parameters["resourceUri"]:
            raise ValueError("Image descriptions must use the attached Foundry resource.")
        extraction.update(
            modelName=description["modelName"],
            modelDeployment=description["deploymentId"],
            extractionOptions=["images", "locationMetadata"],
        )
    return {
        "name": _name(name),
        "skills": [
            extraction,
            {
                "@odata.type": "#Microsoft.Skills.Text.AzureOpenAIEmbeddingSkill",
                "name": "embed",
                "context": "/document/text_sections/*",
                **parameters,
                "dimensions": 1536,
                "inputs": [{"name": "text", "source": "/document/text_sections/*/content"}],
                "outputs": [{"name": "embedding", "targetName": "text_vector"}],
            },
        ],
        "cognitiveServices": {
            "@odata.type": "#Microsoft.Azure.Search.AIServicesByIdentity",
            "subdomainUrl": parameters["resourceUri"],
            "identity": None,
        },
        "indexProjections": {
            "selectors": [
                {
                    "targetIndexName": chunk_index_name,
                    "parentKeyFieldName": "parent_id",
                    "sourceContext": "/document/text_sections/*",
                    "mappings": [
                        {"name": field, "source": source}
                        for field, source in (
                            ("title", "/document/metadata_spo_item_name"),
                            ("chunk", "/document/text_sections/*/content"),
                            ("item_url", "/document/metadata_spo_item_weburi"),
                            ("metadata_spo_item_path", "/document/metadata_spo_item_path"),
                            ("UserIds", "/document/metadata_user_ids"),
                            ("GroupIds", "/document/metadata_group_ids"),
                            (
                                "page_from",
                                "/document/text_sections/*/locationMetadata/pageNumberFrom",
                            ),
                            ("page_to", "/document/text_sections/*/locationMetadata/pageNumberTo"),
                            ("text_vector", "/document/text_sections/*/text_vector"),
                        )
                    ],
                }
            ],
            "parameters": {"projectionMode": "includeIndexingParentDocuments"},
        },
    }


def chunk_index_source(
    *, name: str, chunk_index_name: str, include_page_spans: bool = True
) -> dict[str, object]:
    """Expose body/source fields, but not permission metadata, to native retrieval."""
    return {
        "name": _name(name),
        "kind": "searchIndex",
        "searchIndexParameters": {
            "searchIndexName": _name(chunk_index_name),
            "semanticConfigurationName": "document-body",
            "searchFields": [{"name": field} for field in ("chunk", "title", "text_vector")],
            "sourceDataFields": [
                {"name": field}
                for field in ("chunk_id", "title", "chunk", "item_url", "page_from", "page_to")
                if include_page_spans or field not in ("page_from", "page_to")
            ],
        },
    }
