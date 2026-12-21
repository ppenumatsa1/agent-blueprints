import unittest
from typing import cast

from knowledge_agent.iq import (
    API_VERSION,
    Model,
    chunk_index_source,
    content_understanding_skillset,
    indexed_sharepoint_source,
    knowledge_base,
    secured_chunk_index,
)

MODEL = Model("https://synthetic.services.ai.azure.com", "deployment", "model")
EMBEDDING = Model("https://synthetic.services.ai.azure.com", "embedding", "text-embedding-3-small")
SOURCE = {
    "name": "hr-source",
    "site_url": "https://synthetic.sharepoint.com/sites/knowledge",
    "library_url": "https://synthetic.sharepoint.com/sites/knowledge/HR",
    "tenant_id": "10000000-0000-4000-8000-000000000001",
    "ingestion_app_id": "20000000-0000-4000-8000-000000000002",
    "search_system_identity_client_id": "30000000-0000-4000-8000-000000000003",
}


class KnowledgeDefinitionsTests(unittest.TestCase):
    def source(self, **overrides: str) -> dict[str, object]:
        return indexed_sharepoint_source(
            **(SOURCE | overrides), embedding=MODEL, image_description=MODEL
        )

    def test_source_keeps_permissions_and_native_enrichment(self) -> None:
        source = self.source()
        self.assertEqual(API_VERSION, "2026-11-01-preview")
        self.assertEqual(source["kind"], "indexedSharePoint")
        params = cast(dict[str, object], source["indexedSharePointParameters"])
        self.assertEqual(params["containerName"], "useQuery")
        self.assertEqual(params["query"], f"includeLibrary={SOURCE['library_url']}")
        self.assertIn("FederatedCredentialApplicationId=", str(params["connectionString"]))
        self.assertNotIn("ApplicationSecret=", str(params["connectionString"]))
        ingestion = cast(dict[str, object], params["ingestionParameters"])
        self.assertEqual(ingestion["contentExtractionMode"], "standard")
        self.assertEqual(ingestion["ingestionPermissionOptions"], ["userIds", "groupIds"])
        self.assertEqual(ingestion["aiServices"], {"uri": MODEL.resource_endpoint})
        self.assertFalse(ingestion["disableImageVerbalization"])
        self.assertNotIn("assetStore", ingestion)
        self.assertEqual(
            cast(dict[str, object], ingestion["embeddingModel"])["azureOpenAIParameters"],
            MODEL.parameters(),
        )

    def test_source_rejects_broader_or_injected_library_selection(self) -> None:
        for library in (
            "https://synthetic.sharepoint.com/sites/knowledge",
            "https://synthetic.sharepoint.com/sites/knowledge-other/HR",
            "https://elsewhere.sharepoint.com/sites/knowledge/HR",
            "https://synthetic.sharepoint.com/sites/knowledge/HR;includeLibrariesInSite=x",
            "https://synthetic.sharepoint.com/sites/knowledge/HR%253bincludeLibrariesInSite=x",
            "https://synthetic.sharepoint.com/sites/knowledge/%2e%2e/other",
            "https://synthetic.sharepoint.com/sites/knowledge/HR%0aevil",
        ):
            with self.subTest(library=library), self.assertRaises(ValueError):
                self.source(library_url=library)

    def test_untrusted_or_secret_auth_inputs_are_rejected(self) -> None:
        for overrides in (
            {"site_url": "https://synthetic.sharepoint.com.attacker.invalid/sites/knowledge"},
            {"ingestion_app_id": "id;ApplicationSecret=secret"},
            {"name": "../source"},
        ):
            with self.subTest(overrides=overrides), self.assertRaises(ValueError):
                self.source(**overrides)
        with self.assertRaises(ValueError):
            Model("https://synthetic.services.ai.azure.com.attacker.invalid", "d", "m").parameters()

    def test_knowledge_base_uses_three_distinct_sources_and_extractive_output(self) -> None:
        payload = knowledge_base(
            name="knowledge-kb",
            source_names=("hr-source", "finance-source", "operations-source"),
            retrieval_model=MODEL,
        )
        self.assertEqual(len(cast(list[object], payload["knowledgeSources"])), 3)
        self.assertEqual(payload["retrievalReasoningEffort"], {"kind": "low"})
        self.assertEqual(payload["outputMode"], "extractiveData")
        with self.assertRaises(ValueError):
            knowledge_base(
                name="knowledge-kb",
                source_names=("hr-source", "hr-source", "operations-source"),
                retrieval_model=MODEL,
            )

    def test_native_chunks_project_permissions_and_original_item_uri_on_every_chunk(self) -> None:
        index = secured_chunk_index(name="finance-chunks", embedding=EMBEDDING)
        skillset = content_understanding_skillset(
            name="finance-extraction", chunk_index_name="finance-chunks", embedding=EMBEDDING
        )
        fields = {field["name"]: field for field in cast(list[dict[str, object]], index["fields"])}
        projections = cast(dict[str, object], skillset["indexProjections"])
        selector = cast(list[dict[str, object]], projections["selectors"])[0]
        mappings = {
            entry["name"]: entry["source"]
            for entry in cast(list[dict[str, object]], selector["mappings"])
        }
        self.assertEqual(selector["targetIndexName"], index["name"])
        self.assertEqual(selector["sourceContext"], "/document/text_sections/*")
        self.assertEqual(
            set(mappings), set(fields) - {"chunk_id", str(selector["parentKeyFieldName"])}
        )
        self.assertEqual(index["permissionFilterOption"], "enabled")
        for field, role, source in (
            ("UserIds", "userIds", "/document/metadata_user_ids"),
            ("GroupIds", "groupIds", "/document/metadata_group_ids"),
        ):
            self.assertEqual(fields[field]["permissionFilter"], role)
            self.assertTrue(fields[field]["filterable"])
            self.assertFalse(fields[field]["retrievable"])
            self.assertEqual(mappings[field], source)
        self.assertEqual(mappings["item_url"], "/document/metadata_spo_item_weburi")
        self.assertFalse(fields["metadata_spo_item_path"]["retrievable"])
        self.assertEqual(
            projections["parameters"], {"projectionMode": "includeIndexingParentDocuments"}
        )

    def test_native_enrichment_is_keyless_and_does_not_send_permissions_to_models(self) -> None:
        skillset = content_understanding_skillset(
            name="finance-extraction", chunk_index_name="finance-chunks", embedding=EMBEDDING
        )
        skills = cast(list[dict[str, object]], skillset["skills"])
        self.assertEqual(
            skills[0]["@odata.type"], "#Microsoft.Skills.Util.ContentUnderstandingSkill"
        )
        self.assertEqual(
            skills[0]["inputs"], [{"name": "file_data", "source": "/document/file_data"}]
        )
        self.assertEqual(
            skills[1]["inputs"],
            [{"name": "text", "source": "/document/text_sections/*/content"}],
        )
        self.assertEqual(
            skillset["cognitiveServices"],
            {
                "@odata.type": "#Microsoft.Azure.Search.AIServicesByIdentity",
                "subdomainUrl": EMBEDDING.resource_endpoint,
                "identity": None,
            },
        )
        self.assertNotIn("knowledgeStore", skillset)
        self.assertNotIn("modelDeployment", skills[0])

    def test_native_embedding_dimensions_match_and_other_models_are_rejected(self) -> None:
        index = secured_chunk_index(name="finance-chunks", embedding=EMBEDDING)
        fields = {field["name"]: field for field in cast(list[dict[str, object]], index["fields"])}
        skills = cast(
            list[dict[str, object]],
            content_understanding_skillset(
                name="finance-extraction", chunk_index_name="finance-chunks", embedding=EMBEDDING
            )["skills"],
        )
        self.assertEqual(fields["text_vector"]["dimensions"], skills[1]["dimensions"])
        self.assertFalse(fields["text_vector"]["retrievable"])
        self.assertFalse(fields["text_vector"]["stored"])
        with self.assertRaises(ValueError):
            secured_chunk_index(name="finance-chunks", embedding=MODEL)
        with self.assertRaises(ValueError):
            content_understanding_skillset(
                name="finance-extraction", chunk_index_name="finance-chunks", embedding=MODEL
            )

    def test_chunk_source_exposes_body_and_page_context_but_never_permission_fields(self) -> None:
        source = chunk_index_source(name="finance-source", chunk_index_name="finance-chunks")
        parameters = cast(dict[str, object], source["searchIndexParameters"])
        returned = {
            field["name"] for field in cast(list[dict[str, str]], parameters["sourceDataFields"])
        }
        searched = {
            field["name"] for field in cast(list[dict[str, str]], parameters["searchFields"])
        }
        self.assertTrue({"chunk", "item_url", "page_from", "page_to"} <= returned)
        self.assertEqual(searched, {"chunk", "title", "text_vector"})
        self.assertFalse({"UserIds", "GroupIds", "metadata_spo_item_path"} & (returned | searched))
        with self.assertRaises(ValueError):
            chunk_index_source(name="finance-source", chunk_index_name="../other")

    def test_chunk_source_can_omit_unavailable_docx_page_spans(self) -> None:
        source = chunk_index_source(
            name="operations-source", chunk_index_name="operations-chunks", include_page_spans=False
        )
        parameters = cast(dict[str, object], source["searchIndexParameters"])
        self.assertEqual(
            parameters["sourceDataFields"],
            [{"name": field} for field in ("chunk_id", "title", "chunk", "item_url")],
        )

    def test_native_figure_descriptions_use_the_attached_resource_and_existing_model(self) -> None:
        description = Model(EMBEDDING.resource_endpoint, "answer", "gpt-6-luna")
        skillset = content_understanding_skillset(
            name="operations-extraction",
            chunk_index_name="operations-chunks",
            embedding=EMBEDDING,
            image_description=description,
        )
        skills = cast(list[dict[str, object]], skillset["skills"])
        self.assertEqual(skills[0]["modelName"], description.name)
        self.assertEqual(skills[0]["modelDeployment"], description.deployment)
        self.assertEqual(skills[0]["extractionOptions"], ["images", "locationMetadata"])
        self.assertNotIn("knowledgeStore", skillset)
        with self.assertRaises(ValueError):
            content_understanding_skillset(
                name="operations-extraction",
                chunk_index_name="operations-chunks",
                embedding=EMBEDDING,
                image_description=Model("https://other.services.ai.azure.com", "answer", "model"),
            )


if __name__ == "__main__":
    unittest.main()
