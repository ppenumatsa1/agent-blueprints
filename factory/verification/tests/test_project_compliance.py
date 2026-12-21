import copy
import errno
import json
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from scripts.validate_project_compliance import ComplianceError, validate_project


ROOT = Path(__file__).resolve().parents[1]
FIXTURE = ROOT / "fixtures" / "project-compliance"
SCRIPT = ROOT / "scripts" / "validate_project_compliance.py"


class ProjectComplianceTests(unittest.TestCase):
    def setUp(self):
        self.workspace = tempfile.TemporaryDirectory(
            prefix=".project-compliance-tests-", dir=Path.cwd()
        )
        self.addCleanup(self.workspace.cleanup)
        self.root = Path(self.workspace.name) / "project"
        shutil.copytree(FIXTURE, self.root)
        self.manifest_path = self.root / "project-compliance.json"
        self.manifest = json.loads(self.manifest_path.read_text(encoding="utf-8"))
        self.document = self.root / "project.md"

    def write_manifest(self):
        self.manifest_path.write_text(json.dumps(self.manifest), encoding="utf-8")

    def assert_rejected(self, message):
        self.write_manifest()
        with self.assertRaisesRegex(ComplianceError, message):
            validate_project(self.root)

    def enable_ai(self):
        self.manifest["applicability"]["ai_or_agent"] = True
        self.manifest["agent_context"] = "Synthetic agent; no model/evaluation executed."
        heading = "Agent and tool flow (only for agent applications)"
        self.manifest["selected_templates"][2]["required_sections"].append(heading)
        self.document.write_text(
            self.document.read_text(encoding="utf-8")
            + f"\n## {heading}\n\nSynthetic input -> unverified agent/tool boundary.\n",
            encoding="utf-8",
        )
        self.manifest["evaluation"] = {
            "check_id": "acceptance",
            "representative_dataset": "dataset.json",
            "thresholds": "thresholds.json",
            "results": "results.json",
        }
        documents = {
            "dataset.json": [{"input": "Synthetic question", "expected": "Synthetic response"}],
            "thresholds.json": {"synthetic": True, "minimum_expected_matches": 1},
            "results.json": {
                "synthetic": True,
                "outcome": "unverified",
                "disclosure": "No model call or evaluation was run.",
            },
        }
        for reference, document in documents.items():
            (self.root / reference).write_text(json.dumps(document), encoding="utf-8")
            self.manifest["evidence_references"].append(
                {"check_id": "acceptance", "reference": reference}
            )
        self.write_manifest()

    def test_tiny_non_ai_project_passes_without_agent_or_deployment_artifacts(self):
        validate_project(self.root)
        self.assertNotIn("evaluation", self.manifest)
        self.assertNotIn(
            "operations-runbook",
            {template["id"] for template in self.manifest["selected_templates"]},
        )

    def test_profile_selection_does_not_import_or_claim_formal_readiness(self):
        for profile in ("poc", "prototype", "production"):
            with self.subTest(profile=profile):
                self.manifest["maturity_profile"] = profile
                self.write_manifest()
                validate_project(self.root)
        self.assertNotIn("target_maturity", self.manifest)

    def test_missing_and_empty_required_documents_are_rejected(self):
        original = self.document.read_text(encoding="utf-8")
        for content in (None, "", " \n\t"):
            with self.subTest(content=content):
                if content is None:
                    self.document.unlink()
                else:
                    self.document.write_text(content, encoding="utf-8")
                self.assert_rejected("local file|nonempty")
                self.document.write_text(original, encoding="utf-8")

    def test_required_headings_must_exist_outside_code_and_comments(self):
        original = self.document.read_text(encoding="utf-8")
        for replacement in (
            "## Setup",
            "```markdown\n## Quickstart\n```",
            "<!--\n## Quickstart\n-->",
        ):
            with self.subTest(replacement=replacement):
                self.document.write_text(
                    original.replace("## Quickstart", replacement), encoding="utf-8"
                )
                self.assert_rejected("required section 'quickstart'")

    def test_required_sections_cannot_be_empty_or_omitted_from_declarations(self):
        original = self.document.read_text(encoding="utf-8")
        for body in ("", "<!-- No visible content. -->", "```text\n```", "### Setup"):
            with self.subTest(body=body):
                self.document.write_text(
                    re.sub(
                        r"(?ms)^## Quickstart\n.*?(?=^## )",
                        f"## Quickstart\n\n{body}\n\n",
                        original,
                        count=1,
                    ),
                    encoding="utf-8",
                )
                self.assert_rejected("empty.*required section")
        self.document.write_text(original, encoding="utf-8")
        self.manifest["selected_templates"][0]["required_sections"].remove("Quickstart")
        self.assert_rejected("required section declarations")

    def test_missing_roles_and_unknown_template_references_are_rejected(self):
        original = copy.deepcopy(self.manifest)
        self.manifest["selected_templates"].pop()
        self.assert_rejected("Manifest schema|Missing required template roles")
        self.manifest = original
        self.manifest["selected_templates"][0]["reference"] = "https://example.test/template"
        self.assert_rejected("canonical template reference")

    def test_explicit_architecture_sections_cannot_be_missing_or_undeclared(self):
        original_document = self.document.read_text(encoding="utf-8")
        original_manifest = copy.deepcopy(self.manifest)
        for heading in (
            "Stack and dependency versions",
            "Component and trust-boundary diagram",
            "4+1 architecture views",
            "Verification design",
        ):
            with self.subTest(heading=heading):
                self.manifest = copy.deepcopy(original_manifest)
                self.document.write_text(
                    original_document.replace(heading, "Unspecified design content"),
                    encoding="utf-8",
                )
                self.assert_rejected("required section")
                self.manifest["selected_templates"][2]["required_sections"].remove(heading)
                self.assert_rejected("required section declarations")
                self.document.write_text(original_document, encoding="utf-8")

    def test_four_plus_one_views_require_each_perspective_and_project_reference(self):
        original = self.document.read_text(encoding="utf-8")
        for view in ("Logical", "Process", "Development", "Physical", "+1 Scenarios"):
            with self.subTest(view=view):
                row = next(line for line in original.splitlines() if line.startswith(f"| {view} |"))
                for replacement in ("", f"| {view} | Synthetic perspective | |"):
                    self.document.write_text(original.replace(row, replacement), encoding="utf-8")
                    self.assert_rejected("4\\+1 architecture view")
        self.document.write_text(
            re.sub(
                r"(?ms)^## 4\+1 architecture views\n.*?(?=^## )",
                "## 4+1 architecture views\n\nUnverified generic description, not explicit views.\n\n",
                original,
                count=1,
            ),
            encoding="utf-8",
        )
        self.assert_rejected("Missing required 4\\+1 architecture view rows")

    def test_unsupported_profile_standard_gate_and_template_are_rejected(self):
        original = copy.deepcopy(self.manifest)
        for kind in ("profile", "standard", "gate", "template"):
            with self.subTest(kind=kind):
                self.manifest = copy.deepcopy(original)
                if kind == "profile":
                    self.manifest["maturity_profile"] = "production_candidate"
                elif kind == "standard":
                    self.manifest["applicable_standards"].append("unknown-standard")
                elif kind == "gate":
                    self.manifest["required_checks"][0]["gate"] = "G7"
                else:
                    self.manifest["selected_templates"][0]["id"] = "unknown-template"
                self.assert_rejected("Manifest schema")

    def test_every_applicable_standard_needs_check_coverage(self):
        original = copy.deepcopy(self.manifest)
        self.manifest["required_checks"].pop()
        self.assert_rejected("Every applicable standard")
        self.manifest = original
        self.manifest["applicable_standards"].remove("security-identity")
        self.assert_rejected("not applicable")

    def test_baseline_standards_cannot_be_replaced_by_documentation_only(self):
        self.manifest["applicable_standards"] = ["documentation"]
        self.assert_rejected("Manifest schema")

    def test_duplicate_check_template_and_standard_ids_are_rejected(self):
        original = copy.deepcopy(self.manifest)
        for kind in ("check", "template", "standard"):
            with self.subTest(kind=kind):
                self.manifest = copy.deepcopy(original)
                if kind == "check":
                    duplicate = dict(self.manifest["required_checks"][0])
                    duplicate["procedure"] = "Different procedure, same check ID."
                    self.manifest["required_checks"].append(duplicate)
                elif kind == "template":
                    duplicate = copy.deepcopy(self.manifest["selected_templates"][0])
                    duplicate["artifact"] = "another.md"
                    self.manifest["selected_templates"].append(duplicate)
                else:
                    self.manifest["applicable_standards"].append("architecture")
                self.assert_rejected("Duplicate|Manifest schema")

    def test_dangling_template_and_evidence_check_references_are_rejected(self):
        original = copy.deepcopy(self.manifest)
        self.manifest["selected_templates"][0]["check_ids"] = ["nonexistent-check"]
        self.assert_rejected("Dangling template")
        self.manifest = original
        self.manifest["evidence_references"][0]["check_id"] = "nonexistent-check"
        self.assert_rejected("Dangling evidence")

    def test_artifact_check_relationships_cannot_be_replaced_by_unrelated_checks(self):
        self.manifest["selected_templates"][1]["check_ids"] = ["architecture"]
        self.assert_rejected("must link a 'testing-evaluations' check")

    def test_checks_cannot_be_declared_without_artifact_links(self):
        self.manifest["required_checks"].append(
            {
                "id": "unlinked",
                "standard_id": "architecture",
                "gate": "G1",
                "procedure": "Synthetic additional unverified check.",
            }
        )
        self.assert_rejected("Every required check must be linked")

    def test_every_check_requires_present_nonempty_local_evidence(self):
        original = copy.deepcopy(self.manifest)
        self.manifest["evidence_references"].pop()
        self.assert_rejected("Every required check must reference local evidence")
        self.manifest = original
        self.manifest["evidence_references"][0]["reference"] = "absent.json"
        self.assert_rejected("Missing.*local file")
        self.manifest["evidence_references"][0]["reference"] = "evidence.json"
        (self.root / "evidence.json").write_text(" \n", encoding="utf-8")
        self.assert_rejected("nonempty")

    def test_duplicate_evidence_with_different_separators_is_rejected(self):
        evidence = self.root / "evidence"
        evidence.mkdir()
        shutil.copyfile(self.root / "evidence.json", evidence / "record.json")
        self.manifest["evidence_references"][0]["reference"] = "evidence/record.json"
        self.manifest["evidence_references"].append(
            {"check_id": "architecture", "reference": "evidence\\record.json"}
        )
        self.assert_rejected("Duplicate evidence")

    def test_traversal_absolute_paths_urls_and_streams_are_not_local_evidence(self):
        for reference in (
            "../outside.json",
            "..\\outside.json",
            "/outside.json",
            "\\outside.json",
            "C:\\outside.json",
            "C:outside.json",
            "https://example.test/evidence.json",
            "evidence.json#scan",
            "evidence.json:stream",
            "folder/../evidence.json",
        ):
            with self.subTest(reference=reference):
                self.manifest["evidence_references"][0]["reference"] = reference
                self.assert_rejected("confined project-relative")

    def test_artifact_and_manifest_paths_are_confined_too(self):
        self.manifest["selected_templates"][0]["artifact"] = "..\\outside.md"
        self.assert_rejected("confined project-relative")
        with self.assertRaisesRegex(ComplianceError, "confined project-relative"):
            validate_project(self.root, "..\\outside.json")

    def test_symlinks_cannot_supply_external_evidence(self):
        outside = Path(self.workspace.name) / "outside.json"
        outside.write_text('{"synthetic": true}', encoding="utf-8")
        link = self.root / "escape.json"
        try:
            link.symlink_to(outside)
        except OSError as error:
            if (
                error.errno in {errno.EACCES, errno.EPERM, errno.ENOTSUP}
                or getattr(error, "winerror", None) == 1314
            ):
                self.skipTest("Creating symlinks is not supported or permitted.")
            raise
        self.manifest["evidence_references"][0]["reference"] = "escape.json"
        self.assert_rejected("escapes the project root")

    def test_invalid_empty_duplicate_key_and_nonfinite_json_evidence_are_rejected(self):
        for content in (
            "{broken",
            "{}",
            "[]",
            "null",
            '{"synthetic": true, "synthetic": false}',
            '{"threshold": NaN}',
        ):
            with self.subTest(content=content):
                (self.root / "evidence.json").write_text(content, encoding="utf-8")
                self.assert_rejected("JSON")

    def test_ai_scope_requires_evaluation_declarations_artifacts_and_check_evidence(self):
        self.manifest["applicability"]["ai_or_agent"] = True
        self.assert_rejected("evaluation.*required")
        self.enable_ai()
        validate_project(self.root)
        original = copy.deepcopy(self.manifest)
        for field in ("representative_dataset", "thresholds", "results"):
            with self.subTest(field=field):
                self.manifest = copy.deepcopy(original)
                self.manifest["evaluation"].pop(field)
                self.assert_rejected("required")
                self.manifest = copy.deepcopy(original)
                reference = self.manifest["evaluation"][field]
                self.manifest["evidence_references"] = [
                    evidence
                    for evidence in self.manifest["evidence_references"]
                    if evidence["reference"] != reference
                ]
                self.assert_rejected("evaluation artifact must be evidence")
                self.manifest = copy.deepcopy(original)
                self.manifest["evaluation"][field] = "absent.json"
                self.assert_rejected("Missing.*local file")

    def test_evaluations_must_reference_applicable_testing_checks(self):
        self.enable_ai()
        for check_id in ("nonexistent", "quality"):
            with self.subTest(check_id=check_id):
                self.manifest["evaluation"]["check_id"] = check_id
                self.assert_rejected("applicable testing-evaluations check")

    def test_deployment_scope_requires_runbook_and_delivery_relationship(self):
        self.manifest["applicability"]["deployment"] = True
        self.assert_rejected("Missing required template roles.*operations-runbook")
        headings = [
            "Scope and authorization",
            "Deploy",
            "Smoke and verify",
            "Rollback and recovery",
            "Troubleshooting and escalation",
            "Operations ownership",
        ]
        self.manifest["selected_templates"].append(
            {
                "id": "operations-runbook",
                "reference": "factory/docs/templates/operations-runbook.md",
                "artifact": "project.md",
                "required_sections": headings,
                "check_ids": ["delivery"],
            }
        )
        self.document.write_text(
            self.document.read_text(encoding="utf-8")
            + "".join(
                f"\n## {heading}\n\nSynthetic unverified procedure.\n" for heading in headings
            ),
            encoding="utf-8",
        )
        self.write_manifest()
        validate_project(self.root)

    def test_protected_scope_requires_declared_canonical_identity_section(self):
        self.manifest["applicability"]["protected_boundaries"] = True
        self.assert_rejected("required section declarations")
        heading = "Canonical end-to-end identity flow (when identity applies)"
        self.manifest["selected_templates"][2]["required_sections"].append(heading)
        self.document.write_text(
            self.document.read_text(encoding="utf-8")
            + f"\n## {heading}\n\nSynthetic identity boundary, not functionally verified.\n",
            encoding="utf-8",
        )
        self.write_manifest()
        validate_project(self.root)
        self.manifest["applicable_standards"].remove("security-identity")
        self.manifest["required_checks"] = [
            check for check in self.manifest["required_checks"] if check["id"] != "security"
        ]
        self.assert_rejected("Declared scope requires.*security-identity")

    def test_cli_supports_explicit_manifest_and_never_accepts_invalid_json(self):
        renamed = self.root / "selected.json"
        self.manifest_path.rename(renamed)
        command = [sys.executable, str(SCRIPT), str(self.root), "--manifest", "selected.json"]
        result = subprocess.run(command, capture_output=True, text=True, check=False)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("Structural validation only", result.stdout)
        self.assertIn("remain unverified", result.stdout)
        renamed.write_text("{invalid-json", encoding="utf-8")
        result = subprocess.run(command, capture_output=True, text=True, check=False)
        self.assertNotEqual(result.returncode, 0)
        self.assertNotIn("Project structure valid", result.stdout)
        self.assertIn("Invalid JSON", result.stderr)


if __name__ == "__main__":
    unittest.main()
