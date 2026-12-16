import unittest
from typing import cast

from knowledge_agent.iq import API_VERSION, Model, indexed_sharepoint_source, knowledge_base

MODEL = Model("https://synthetic.services.ai.azure.com", "deployment", "model")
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


if __name__ == "__main__":
    unittest.main()
