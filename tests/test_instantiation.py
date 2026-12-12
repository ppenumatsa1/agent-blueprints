import os
import json
import re
import shutil
import subprocess
import sys
import tempfile
import tomllib
import unittest
import zipfile
from pathlib import Path
from unittest.mock import patch
from urllib.parse import unquote, urlsplit

import scripts.instantiate_maf as instantiator
from scripts.foundry import publish_order_resolution_hosted as publisher


ROOT = Path(__file__).resolve().parents[1]
GENERATOR = ROOT / "scripts" / "instantiate_maf.py"


class InstantiationTests(unittest.TestCase):
    def test_copy_excludes_local_frontend_validation_artifacts(self):
        artifacts = (
            "node-compile-cache",
            "playwright-report",
            "test-results",
            "test-results-history",
            "test-results-studio",
        )
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            source = root / "source" / "frontend"
            for name in (*artifacts, "src", "e2e"):
                directory = source / name
                directory.mkdir(parents=True)
                (directory / "fixture.txt").write_text(name, encoding="utf-8")
            target = root / "generated"
            shutil.copytree(source.parent, target, ignore=instantiator.IGNORE)
            for name in artifacts:
                with self.subTest(artifact=name):
                    self.assertFalse((target / "frontend" / name).exists())
            for name in ("src", "e2e"):
                self.assertEqual(
                    (target / "frontend" / name / "fixture.txt").read_text(),
                    name,
                )

    def test_profile_locked_dependencies_preserve_core_wheel_approval(self):
        profile = ROOT / "profiles" / "order-resolution"
        baseline = ROOT / "blueprints" / "maf" / "workflow" / "backend"
        approved = (baseline / "agent-framework-core.sha256").read_text().split()[0]
        for directory in (profile / "backend", profile / "hosted-agent"):
            project = tomllib.loads((directory / "pyproject.toml").read_text())
            dependencies = project["project"]["dependencies"]
            self.assertIn("agent-framework-core==1.26.0", dependencies)
            self.assertIn("PyYAML==6.0.3", dependencies)
            lock = tomllib.loads((directory / "uv.lock").read_text())
            packages = {package["name"]: package for package in lock["package"]}
            core = packages["agent-framework-core"]
            self.assertEqual(core["version"], "1.26.0")
            self.assertIn(f"sha256:{approved}", {wheel["hash"] for wheel in core["wheels"]})
            self.assertNotIn("agent-framework", packages)
        backend_dependencies = tomllib.loads(
            (profile / "backend" / "pyproject.toml").read_text()
        )["project"]["dependencies"]
        self.assertIn("fastmcp-slim[server]==4.2.6", backend_dependencies)
        self.assertIn("mcp==2.3.0", backend_dependencies)

        hosted = profile / "hosted-agent"
        requirements = (hosted / "requirements.txt").read_text()
        entries = re.split(r"\n(?=[a-z0-9])", requirements.strip())
        lock = tomllib.loads((hosted / "uv.lock").read_text())
        packages = {package["name"]: package["version"] for package in lock["package"]}
        packages.pop("order-resolution-hosted-agent")
        installed = {}
        for entry in entries:
            match = re.match(r"^([a-z0-9-]+)==([^ ;\\]+)", entry)
            self.assertIsNotNone(match, entry)
            name, version = match.groups()
            self.assertIn("--hash=sha256:", entry)
            installed[name] = version
        self.assertEqual(installed, packages)
        core_entry = next(item for item in entries if item.startswith("agent-framework-core=="))
        self.assertEqual(re.findall(r"--hash=sha256:([a-f0-9]{64})", core_entry), [approved])
        self.assertIn("--require-hashes", (hosted / "Dockerfile").read_text())

    def test_profile_assets_and_lock_in_generated_hosted_archive(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            target, _, _, _ = self.generate_order_resolution(root)
            profile = ROOT / "profiles" / "order-resolution"
            for name in ("pyproject.toml", "uv.lock"):
                self.assertEqual(
                    (profile / "backend" / name).read_bytes(),
                    (target / "backend" / name).read_bytes(),
                )
            asset_source = profile / "overlay" / "backend" / "app" / "order_resolution" / "assets"
            assets = sorted(path for path in asset_source.rglob("*") if path.is_file())
            self.assertTrue(any(path.name == "order-tools.yaml" for path in assets))
            archive = root / "hosted.zip"
            publisher.build_source_archive(target, archive)
            with zipfile.ZipFile(archive) as source:
                for asset in assets:
                    relative = Path("app/order_resolution/assets") / asset.relative_to(asset_source)
                    content = asset.read_bytes()
                    self.assertEqual((target / "backend" / relative).read_bytes(), content)
                    self.assertEqual(source.read(relative.as_posix()), content)
                for name in ("tool_contracts.py", "tool_stage.py"):
                    relative = Path("app/order_resolution") / name
                    content = (profile / "overlay" / "backend" / relative).read_bytes()
                    self.assertEqual((target / "backend" / relative).read_bytes(), content)
                    self.assertEqual(source.read(relative.as_posix()), content)
                self.assertEqual(
                    source.read("requirements.txt"),
                    (profile / "hosted-agent" / "requirements.txt").read_bytes(),
                )

    def test_isolated_test_catalog_has_rule_oracles_not_execution_commands(self):
        catalog = instantiator._order_resolution_test_catalog(
            instantiator.ORDER_RESOLUTION_CONTRACT, instantiator.ORDER_RESOLUTION_CASES
        )
        self.assertEqual(catalog["status"], "available")
        low = next(item for item in catalog["cases"] if item["id"] == "ORS-001")
        self.assertEqual(low["expected"]["proposed_action"]["amount"], "7.90")
        self.assertTrue(low["runnable"])
        replay = next(item for item in catalog["cases"] if item["id"] == "ORS-004")
        self.assertFalse(replay["runnable"])
        self.assertTrue(replay["not_covered"])
        serialized = json.dumps(catalog)
        for forbidden in ('"commands"', '"verified_actions"', '"technical_execution"', '"actor"'):
            self.assertNotIn(forbidden, serialized)
        with tempfile.TemporaryDirectory() as temporary:
            target, _, _, _ = self.generate_order_resolution(Path(temporary))
            generated = json.loads(
                (target / "backend" / "app" / "order_resolution" / "isolated_cases.json")
                .read_text(encoding="utf-8")
            )
            self.assertEqual(generated["status"], "unavailable")

    def test_use_case_catalog_uses_selected_assets_and_excludes_commands(self):
        catalog = instantiator._order_resolution_catalog(
            instantiator.ORDER_RESOLUTION_CONTRACT, instantiator.ORDER_RESOLUTION_CASES
        )
        self.assertEqual(catalog["status"], "available")
        self.assertGreater(len(catalog["cases"]), 0)
        serialized = json.dumps(catalog)
        self.assertNotIn('"commands"', serialized)
        self.assertNotIn('"expected"', serialized)
        with tempfile.TemporaryDirectory() as temporary:
            target, _, _, _ = self.generate_order_resolution(Path(temporary))
            generated = json.loads((target / "frontend" / "src" / "order-resolution-use-cases.json").read_text(encoding="utf-8"))
            self.assertEqual(generated["status"], "unavailable")
            self.assertEqual(generated["cases"], [])
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            contract = json.loads(instantiator.ORDER_RESOLUTION_CONTRACT.read_text(encoding="utf-8"))
            contract["orders"]["ORDER-LOW"]["amount"] = "42.00"
            override = root / "contract.json"
            override.write_text(json.dumps(contract), encoding="utf-8")
            target = root / "generated"
            instantiator.instantiate(target, profile="order-resolution", order_resolution_contract=override)
            generated = json.loads((target / "frontend" / "src" / "order-resolution-use-cases.json").read_text(encoding="utf-8"))
            self.assertEqual(generated["cases"][0]["payload"]["order"]["amount"], "42.00")

    def test_azure_web_proxy_verifies_tls_and_keeps_stream_unbuffered(self):
        source = (ROOT / "scripts" / "azure" / "deploy.ps1").read_text(encoding="utf-8")
        nginx = (ROOT / "blueprints" / "maf" / "workflow" / "frontend" / "nginx.conf").read_text(encoding="utf-8")
        dockerfile = (ROOT / "blueprints" / "maf" / "workflow" / "frontend" / "Dockerfile").read_text(encoding="utf-8")
        for directive in ("proxy_ssl_server_name on", "proxy_ssl_name $apiFqdn", "proxy_ssl_verify on", "proxy_ssl_verify_depth 4;", "proxy_ssl_trusted_certificate /etc/ssl/certs/ca-certificates.crt", "proxy_set_header Host $apiFqdn", "proxy_pass https://$apiFqdn"):
            self.assertIn(directive, source)
        self.assertIn("proxy_buffering off;", nginx)
        self.assertEqual(nginx.count("proxy_pass http://api:8000;"), 3)
        self.assertIn("ca-certificates", dockerfile)

    def generate_order_resolution(self, parent: Path) -> tuple[Path, Path, Path, Path]:
        contract = parent / "acceptance-contract.json"
        contract.write_text(
            '{"id":"order-resolution-spec","version":"0.1.0"}\n',
            encoding="utf-8",
        )
        cases = parent / "golden-cases.json"
        cases.write_text(
            '{"scenario_set":"order-resolution-spec/0.1.0","cases":[{"id":"TEST-001"}]}\n',
            encoding="utf-8",
        )
        contract_test = parent / "test_order_resolution_contract.py"
        contract_test.write_text(
            (
                "import unittest\n\n"
                "class OrderResolutionContractTests(unittest.TestCase):\n"
                "    def test_isolated_fixture(self):\n"
                "        self.assertTrue(True)\n"
            ),
            encoding="utf-8",
        )
        target = parent / "order-resolution"
        subprocess.run(
            [
                sys.executable,
                str(GENERATOR),
                str(target),
                "--profile",
                "order-resolution",
                "--order-resolution-contract",
                str(contract),
                "--order-resolution-cases",
                str(cases),
                "--order-resolution-test",
                str(contract_test),
            ],
            check=True,
            capture_output=True,
        )
        return target, contract, cases, contract_test

    def test_order_resolution_api_bridge_manifest_matches_local_import_graph(self):
        source = (
            ROOT
            / "profiles"
            / "order-resolution"
            / "hosted-agent"
            / "src"
            / "order_resolution_hosted"
        )
        self.assertEqual(
            instantiator._order_resolution_api_bridge_files(source),
            ("bridge.py", "client.py", "credentials.py"),
        )

    def test_external_effect_guidance_does_not_treat_outbox_as_deduplication(self):
        workflow = ROOT / "blueprints" / "maf" / "workflow"
        passages = (
            (
                workflow / "README.md",
                "The local host uses",
                "The Foundry Responses adapter",
            ),
            (
                workflow / "docs" / "architecture.md",
                "4. A database action",
                "The [testing guide]",
            ),
            (
                workflow / "docs" / "design" / "architecture.md",
                "The per-case PostgreSQL",
                "For an interrupted start",
            ),
            (workflow / "docs" / "design" / "specs.md", "| SPEC-05 |", "| SPEC-06 |"),
            (
                workflow / "docs" / "design" / "specs.md",
                "| Consequential external effects |",
                "```mermaid",
            ),
            (
                workflow / "docs" / "design" / "issues-changes-fixes.md",
                "- **Priority/extension decisions:**",
                "- **Next verification:**",
            ),
            (
                ROOT / "docs" / "implementation-plan.md",
                "| P0: consequential external side effects |",
                "| P1-07",
            ),
            (
                ROOT / "docs" / "master-checklist.md",
                "| Consequential external side-effect authorization",
                "| Authenticated FastAPI",
            ),
        )
        for document, start, end in passages:
            with self.subTest(document=document.relative_to(ROOT), passage=start):
                text = (
                    document.read_text(encoding="utf-8")
                    .split(start, 1)[1]
                    .split(end, 1)[0]
                )
                text = " ".join(text.lower().split())
                for phrase in (
                    "service-specific authorization",
                    "downstream idempotency",
                    "authoritative reconciliation",
                    "fail closed",
                    "manual resolution",
                    "outbox only persists intent",
                    "deduplicat",
                    "lost acknowledgment",
                ):
                    self.assertIn(phrase, text)

    def test_hosted_identity_guidance_rejects_unverified_oid_binding(self):
        documents = (
            ROOT / "docs" / "agent-blueprints-architecture.md",
            ROOT / "docs" / "implementation-plan.md",
            ROOT / "docs" / "master-checklist.md",
            ROOT
            / "blueprints"
            / "maf"
            / "workflow"
            / "docs"
            / "design"
            / "architecture.md",
        )
        oid_claim = re.compile(
            r"(?:x-ms-user-identity.{0,80}(?:trusted user OID|user OID)|"
            r"(?:identity|OID) header is (?:a |the )?(?:user OID|identity|not a credential))",
            re.IGNORECASE | re.DOTALL,
        )
        for document in documents:
            with self.subTest(document=document.relative_to(ROOT)):
                text = document.read_text(encoding="utf-8")
                self.assertNotRegex(text, oid_claim)

        journal = (
            ROOT
            / "blueprints"
            / "maf"
            / "workflow"
            / "docs"
            / "design"
            / "issues-changes-fixes.md"
        ).read_text(encoding="utf-8")
        historical_claim = "trusted user OID. **Superseded/unverified:**"
        self.assertIn(historical_claim, journal)
        clarification = journal.split(historical_claim, 1)[1].split("Current azd", 1)[0]
        for required in ("opaque", "x-agent-user-id", "not be persisted", "unverified"):
            with self.subTest(clarification=required):
                self.assertIn(required, clarification)

    def test_copied_project_owns_runtime_verifier_and_exact_contract(self):
        with tempfile.TemporaryDirectory() as temporary:
            target = Path(temporary) / "application"
            subprocess.run(
                [sys.executable, str(GENERATOR), str(target)],
                check=True,
                capture_output=True,
            )
            source_contract = (
                ROOT / "scenarios" / "order-adjustment" / "verification-contract.json"
            )
            copied_contract = (
                target
                / "verification"
                / "scenarios"
                / "order-adjustment"
                / "verification-contract.json"
            )
            self.assertEqual(source_contract.read_bytes(), copied_contract.read_bytes())
            for source in (ROOT / "contracts").rglob("*"):
                if source.is_file():
                    copied = (
                        target
                        / "verification"
                        / "contracts"
                        / source.relative_to(ROOT / "contracts")
                    )
                    with self.subTest(contract=source.name):
                        self.assertEqual(source.read_bytes(), copied.read_bytes())
            self.assertTrue((target / "compose.yaml").is_file())
            self.assertIn(
                "      context: ./backend\n",
                (target / "compose.yaml").read_text(encoding="utf-8"),
            )
            self.assertEqual(
                (ROOT / "blueprints/maf/workflow/.dockerignore").read_bytes(),
                (target / ".dockerignore").read_bytes(),
            )
            self.assertFalse((target / "business-service").exists())
            self.assertFalse(
                (target / "scripts" / "identity" / "reviewer.json").exists()
            )
            self.assertTrue(
                (target / "backend" / "tests" / "order_adjustment_adapter.py").is_file()
            )
            self.assertFalse(
                (target / "backend" / "app" / "extensions" / "agents.py").exists()
            )
            for relative in (
                "backend/app/extensions/model.py",
                "backend/app/extensions/prompts.py",
                "backend/app/extensions/tools.py",
                "backend/app/extensions/evaluation.py",
                "backend/examples/prompts/synthetic-review.v1.md",
                "backend/examples/evaluation_fixture.py",
                "backend/tests/test_extensions.py",
                "backend/tests/test_evaluation.py",
                "backend/tests/hosted_failure_runner.py",
                "backend/tests/test_hosted_failure_runner.py",
                "backend/app/usecases/history.py",
                "backend/app/api/routes/activity_stream.py",
                "frontend/playwright.config.ts",
                "frontend/e2e/local.spec.ts",
                "frontend/e2e/live.spec.ts",
                "frontend/e2e/history.html",
                "frontend/e2e/history-fixture.tsx",
                "frontend/e2e/history.spec.ts",
                "frontend/e2e/activity-live.html",
                "frontend/e2e/activity-live-fixture.tsx",
                "frontend/e2e/activity-live.spec.ts",
                "frontend/playwright.history.config.ts",
            ):
                self.assertEqual(
                    (ROOT / "blueprints" / "maf" / "workflow" / relative).read_bytes(),
                    (target / relative).read_bytes(),
                )
            for relative in (
                "frontend/src/studio-profile.tsx",
                "frontend/src/default-profile.tsx",
                "frontend/src/components/studio-shell.tsx",
                "frontend/src/components/request-composer.tsx",
                "frontend/src/components/case-summary-panel.tsx",
                "frontend/src/components/approval-panel.tsx",
                "frontend/src/components/case-metadata-panel.tsx",
                "frontend/src/components/history-sidebar.tsx",
                "frontend/src/components/activity-timeline.tsx",
                "frontend/src/test/profile.test.tsx",
                "frontend/src/test/history.test.tsx",
                "frontend/playwright.studio.config.ts",
                "frontend/e2e/studio-shell.spec.ts",
            ):
                source = ROOT / "blueprints" / "maf" / "workflow" / relative
                generated = target / relative
                with self.subTest(studio_file=relative):
                    self.assertEqual(source.read_bytes(), generated.read_bytes())
                    text = generated.read_text(encoding="utf-8")
                    self.assertNotIn("agent-blueprints", text)
                    self.assertNotIn("maf-monorepo", text)
            self.assertTrue((target / "backend" / "Dockerfile").is_file())
            generated_dockerfile = (target / "backend" / "Dockerfile").read_bytes()
            self.assertEqual(
                (ROOT / "blueprints" / "maf" / "workflow" / "backend" / "Dockerfile").read_bytes(),
                generated_dockerfile,
            )
            self.assertIn(
                b"SSL_CERT_FILE=/etc/ssl/certs/ca-certificates.crt",
                generated_dockerfile,
            )
            for relative in (
                Path("agent-framework-core.sha256"),
                Path("scripts") / "verify_framework_supply_chain.py",
            ):
                source_backend_file = (
                    ROOT / "blueprints" / "maf" / "workflow" / "backend" / relative
                )
                self.assertEqual(
                    source_backend_file.read_bytes(),
                    (target / "backend" / relative).read_bytes(),
                )
            source_docs = ROOT / "blueprints" / "maf" / "workflow" / "docs"
            for source in source_docs.rglob("*.md"):
                copied = target / "docs" / source.relative_to(source_docs)
                with self.subTest(document=source.relative_to(source_docs)):
                    self.assertEqual(source.read_bytes(), copied.read_bytes())
            for markdown in (
                target / "README.md",
                *sorted((target / "docs").rglob("*.md")),
                *sorted((target / "infra").rglob("*.md")),
            ):
                links = re.findall(
                    r"\[[^\]]+\]\(([^)]+)\)", markdown.read_text(encoding="utf-8")
                )
                for destination in links:
                    link = urlsplit(destination)
                    if link.scheme or destination.startswith("//"):
                        continue
                    linked_path = unquote(link.path)
                    resolved = (
                        (markdown.parent / linked_path).resolve()
                        if linked_path
                        else markdown.resolve()
                    )
                    with self.subTest(
                        document=markdown.relative_to(target), link=destination
                    ):
                        self.assertTrue(
                            resolved.is_file(),
                            f"Broken generated-project link: {destination}",
                        )
            for path in (
                "backend/pyproject.toml",
                "backend/uv.lock",
                "backend/.python-version",
                ".vscode/launch.json",
                ".vscode/tasks.json",
            ):
                self.assertTrue((target / path).is_file(), path)
            self.assertEqual(
                (
                    ROOT / "blueprints" / "maf" / "workflow" / "backend" / "uv.lock"
                ).read_bytes(),
                (target / "backend" / "uv.lock").read_bytes(),
            )
            self.assertFalse((target / "backend" / ".venv").exists())
            self.assertFalse((target / "backend" / ".uv-cache").exists())
            self.assertFalse((target / "backend" / ".ruff_cache").exists())
            for name in (
                "baseline.sql",
                "env.py",
                "versions/0001_baseline.py",
                "manifests/0001.json",
            ):
                source = (
                    ROOT
                    / "blueprints"
                    / "maf"
                    / "workflow"
                    / "backend"
                    / "migrations"
                    / name
                )
                self.assertEqual(
                    source.read_bytes(),
                    (target / "backend" / "migrations" / name).read_bytes(),
                )
            for name in (
                "prd",
                "techstack",
                "specs",
                "architecture",
                "projectstructure",
                "userflow",
                "deployment-flow",
                "issues-changes-fixes",
            ):
                self.assertTrue((target / "docs" / "design" / f"{name}.md").is_file())
            self.assertFalse((target / "docs" / "engineering-journal.md").exists())

            self.assertTrue((target / "azure.yaml").is_file())
            self.assertTrue((target / "infra" / "main.bicep").is_file())
            self.assertTrue((target / "infra" / "validate.py").is_file())
            self.assertTrue((target / "infra" / "modules" / "foundry.bicep").is_file())
            self.assertTrue(
                (target / "infra" / "tests" / "test_validation.py").is_file()
            )
            self.assertTrue(
                (target / "infra" / "environments" / "dev.example.bicepparam").is_file()
            )
            self.assertTrue(
                (
                    target / "infra" / "environments" / "prod.example.bicepparam"
                ).is_file()
            )
            self.assertFalse((target / "frontend" / "node_modules").exists())
            self.assertFalse((target / "frontend" / "dist").exists())
            self.assertTrue(
                (target / "verification" / "readiness" / "release.py").is_file()
            )
            self.assertTrue(
                (
                    target / "verification" / "tests" / "test_release_evidence.py"
                ).is_file()
            )
            self.assertIn(
                "verification/scenarios/order-adjustment/verification-contract.json -text",
                (target / ".gitattributes").read_text(encoding="utf-8"),
            )
            self.assertFalse((target / ".env").exists())
            environment = os.environ.copy()
            environment.pop("PYTHONPATH", None)
            for cwd, module in (
                (target / "backend", "app"),
                (target / "verification", "readiness"),
            ):
                result = subprocess.run(
                    [
                        sys.executable,
                        "-c",
                        f"import {module}; print({module}.__file__)",
                    ],
                    cwd=cwd,
                    env=environment,
                    text=True,
                    capture_output=True,
                    check=True,
                )
                self.assertTrue(
                    Path(result.stdout.strip())
                    .resolve()
                    .is_relative_to(target.resolve())
                )

    def test_refuses_existing_or_repository_destinations(self):
        with tempfile.TemporaryDirectory() as temporary:
            existing = Path(temporary) / "existing"
            existing.mkdir()
            marker = existing / "keep.txt"
            marker.write_text("unchanged", encoding="utf-8")
            for target in (existing, ROOT / "should-not-be-created"):
                with self.subTest(target=target):
                    result = subprocess.run(
                        [sys.executable, str(GENERATOR), str(target)],
                        text=True,
                        capture_output=True,
                    )
                    self.assertNotEqual(result.returncode, 0)
                    self.assertIn("Instantiation failed:", result.stderr)
            self.assertEqual(marker.read_text(encoding="utf-8"), "unchanged")
            self.assertFalse((ROOT / "should-not-be-created").exists())

    def test_order_resolution_profile_is_explicit_and_independent(self):
        with tempfile.TemporaryDirectory() as temporary:
            target, contract, cases, contract_test = self.generate_order_resolution(
                Path(temporary)
            )
            self.assertEqual(
                contract.read_bytes(),
                (
                    target
                    / "verification"
                    / "scenarios"
                    / "order-resolution"
                    / "acceptance-contract.json"
                ).read_bytes(),
            )
            self.assertEqual(
                cases.read_bytes(),
                (
                    target
                    / "verification"
                    / "scenarios"
                    / "order-resolution"
                    / "golden-cases.json"
                ).read_bytes(),
            )
            self.assertEqual(
                contract_test.read_bytes(),
                (
                    target
                    / "verification"
                    / "tests"
                    / "test_order_resolution_contract.py"
                ).read_bytes(),
            )
            for relative in (
                "frontend/e2e/local.spec.ts",
                "frontend/e2e/studio-shell.spec.ts",
                "scripts/identity/reviewer.json",
                "scripts/identity/reconcile_reviewer.py",
                "scripts/tests/test_reviewer_reconciliation.py",
            ):
                with self.subTest(profile_overlay=relative):
                    self.assertEqual(
                        (ROOT / "profiles" / "order-resolution" / "overlay" / relative).read_bytes(),
                        (target / relative).read_bytes(),
                    )
            for relative in (
                "backend/app/order_resolution/action.py",
                "backend/app/order_resolution/application.py",
                "backend/app/order_resolution/host.py",
                "backend/app/order_resolution/persistence.py",
                "backend/app/order_resolution/rules.py",
                "backend/app/order_resolution/service.py",
                "backend/app/order_resolution/workflow.py",
                "backend/app/api/routes/cases.py",
                "backend/app/api/schemas.py",
                "backend/app/usecases/history.py",
                "backend/order_resolution_hosted/__init__.py",
                "backend/order_resolution_hosted/bridge.py",
                "backend/order_resolution_hosted/client.py",
                "backend/order_resolution_hosted/credentials.py",
                "backend/tests/test_order_resolution.py",
                "backend/tests/test_order_resolution_api.py",
                "hosted-agent/.dockerignore",
                "hosted-agent/Dockerfile",
                "hosted-agent/main.py",
                "hosted-agent/requirements.txt",
                "hosted-agent/src/order_resolution_hosted/bridge.py",
                "hosted-agent/src/order_resolution_hosted/business.py",
                "hosted-agent/src/order_resolution_hosted/host.py",
                "hosted-agent/src/order_resolution_hosted/client.py",
                "hosted-agent/src/order_resolution_hosted/model.py",
                "hosted-agent/tests/test_application.py",
                "hosted-agent/tests/test_bridge.py",
                "hosted-agent/tests/test_business.py",
                "hosted-agent/tests/test_protocol.py",
                "business-service/pyproject.toml",
                "business-service/uv.lock",
                "business-service/src/business_service/app.py",
                "business-service/src/business_service/auth.py",
                "business-service/src/business_service/rest_api.py",
                "business-service/src/business_service/mcp_server.py",
                "business-service/src/business_service/business_api.py",
                "business-service/src/business_service/database.py",
                "business-service/src/business_service/contracts.py",
                "scripts/foundry/publish_order_resolution_hosted.py",
                "backend/tests/test_order_resolution_real_provider.py",
                "frontend/src/order-resolution.tsx",
                "frontend/src/components/history-sidebar.tsx",
                "frontend/src/components/activity-timeline.tsx",
                "frontend/e2e/history.spec.ts",
                "frontend/e2e/history-fixture.tsx",
                "frontend/src/test/order-resolution.test.tsx",
                "docs/order-resolution.md",
            ):
                self.assertTrue((target / relative).is_file(), relative)
            business_source = instantiator.ORDER_RESOLUTION_BUSINESS_SERVICE
            for name in ("pyproject.toml", "uv.lock"):
                self.assertEqual(
                    (business_source / name).read_bytes(),
                    (target / "business-service" / name).read_bytes(),
                )
            self.assertEqual(
                (ROOT / "profiles" / "order-resolution" / "backend" / "app" / "api" / "routes" / "cases.py").read_bytes(),
                (target / "backend" / "app" / "api" / "routes" / "cases.py").read_bytes(),
            )
            for name in (".dockerignore", "Dockerfile"):
                self.assertEqual(
                    (
                        ROOT / "profiles" / "order-resolution" / "hosted-agent" / name
                    ).read_bytes(),
                    (target / "hosted-agent" / name).read_bytes(),
                )
            order_profile = (target / "frontend" / "src" / "order-resolution.tsx").read_text(
                encoding="utf-8"
            )
            self.assertIn("history: true", order_profile)
            for name in instantiator.ORDER_RESOLUTION_API_BRIDGE_MODULES:
                self.assertEqual(
                    (
                        ROOT
                        / "profiles"
                        / "order-resolution"
                        / "hosted-agent"
                        / "src"
                        / "order_resolution_hosted"
                        / name
                    ).read_bytes(),
                    (
                        target / "backend" / "order_resolution_hosted" / name
                    ).read_bytes(),
                )
            backend_init = (
                target / "backend" / "order_resolution_hosted" / "__init__.py"
            ).read_text(encoding="utf-8")
            self.assertNotIn("from .", backend_init)
            hosted_init = (
                target
                / "hosted-agent"
                / "src"
                / "order_resolution_hosted"
                / "__init__.py"
            ).read_text(encoding="utf-8")
            self.assertNotIn("from .", hosted_init)
            dockerfile = (target / "backend" / "Dockerfile").read_text(encoding="utf-8")
            self.assertIn(
                "COPY --chown=blueprint:blueprint backend/order_resolution_hosted/ "
                "order_resolution_hosted/",
                dockerfile,
            )
            self.assertIn(
                "COPY --chown=blueprint:blueprint business-service/src/business_service/ business_service/",
                dockerfile,
            )
            self.assertEqual(
                (ROOT / "profiles/order-resolution/.dockerignore").read_bytes(),
                (target / ".dockerignore").read_bytes(),
            )
            self.assertEqual(
                (ROOT / "profiles/order-resolution/backend/Dockerfile").read_bytes(),
                (target / "backend/Dockerfile").read_bytes(),
            )
            self.assertIn(
                "verification/scenarios/order-resolution/verification-contract.json -text",
                (target / ".gitattributes").read_text(encoding="utf-8"),
            )
            self.assertNotIn(
                "order_resolution",
                (target / "backend" / "app" / "workflows" / "workflow.py").read_text(
                    encoding="utf-8"
                ),
            )
            self.assertFalse(any(path.is_symlink() for path in target.rglob("*")))
            repository_path = str(ROOT.resolve())
            for path in target.rglob("*"):
                if path.is_file():
                    with self.subTest(path=path.relative_to(target)):
                        self.assertNotIn(
                            repository_path,
                            path.read_text(encoding="utf-8", errors="ignore"),
                        )
            compose = (target / "compose.yaml").read_text(encoding="utf-8")
            self.assertIn("      context: .\n      dockerfile: backend/Dockerfile\n", compose)
            self.assertIn(
                "ORDER_RESOLUTION_NATIVE_BUSINESS_ENABLED: "
                "${ORDER_RESOLUTION_NATIVE_BUSINESS_ENABLED:-false}",
                compose,
            )
            self.assertIn(
                "BLUEPRINT_APPLICATION: ${BLUEPRINT_APPLICATION:-app.order_resolution.application:build_application}",
                compose,
            )
            generated_main = (
                target / "backend" / "app" / "main.py"
            ).read_text(encoding="utf-8")
            self.assertIn(
                "from .order_resolution.application import build_application",
                generated_main,
            )
            self.assertIn(
                "app = create_app(settings, build_application())",
                generated_main,
            )
            self.assertNotIn("BLUEPRINT_APPLICATION", generated_main)
            self.assertNotIn(str(ROOT), compose)

            environment = os.environ.copy()
            environment.pop("PYTHONPATH", None)
            backend = subprocess.run(
                [
                    sys.executable,
                    "-c",
                    (
                        "from app.order_resolution.rules import OrderResolutionRules; "
                        "print(OrderResolutionRules.__module__)"
                    ),
                ],
                cwd=target / "backend",
                env=environment,
                text=True,
                capture_output=True,
                check=True,
            )
            self.assertEqual(backend.stdout.strip(), "app.order_resolution.rules")
            bridge = subprocess.run(
                [
                    sys.executable,
                    "-c",
                    (
                        "import importlib.util; "
                        "spec = importlib.util.find_spec('order_resolution_hosted.bridge'); "
                        "assert spec is not None and spec.origin is not None; "
                        "print(spec.origin)"
                    ),
                ],
                cwd=target / "backend",
                env=environment,
                text=True,
                capture_output=True,
                check=True,
            )
            self.assertTrue(
                Path(bridge.stdout.strip())
                .resolve()
                .is_relative_to(
                    (target / "backend" / "order_resolution_hosted").resolve()
                )
            )

    def test_order_resolution_profile_requires_explicit_cases_until_canonical_fixture_exists(
        self,
    ):
        scenario_root = ROOT / "scenarios" / "order-resolution"
        if (scenario_root / "acceptance-contract.json").is_file() and (
            scenario_root / "golden-cases.json"
        ).is_file():
            with tempfile.TemporaryDirectory() as temporary:
                target = Path(temporary) / "order-resolution"
                subprocess.run(
                    [
                        sys.executable,
                        str(GENERATOR),
                        str(target),
                        "--profile",
                        "order-resolution",
                    ],
                    check=True,
                    capture_output=True,
                )
                self.assertEqual(
                    (scenario_root / "acceptance-contract.json").read_bytes(),
                    (
                        target
                        / "verification"
                        / "scenarios"
                        / "order-resolution"
                        / "acceptance-contract.json"
                    ).read_bytes(),
                )
                self.assertEqual(
                    (scenario_root / "golden-cases.json").read_bytes(),
                    (
                        target
                        / "verification"
                        / "scenarios"
                        / "order-resolution"
                        / "golden-cases.json"
                    ).read_bytes(),
                )
            return
        with tempfile.TemporaryDirectory() as temporary:
            target = Path(temporary) / "order-resolution"
            result = subprocess.run(
                [
                    sys.executable,
                    str(GENERATOR),
                    str(target),
                    "--profile",
                    "order-resolution",
                ],
                text=True,
                capture_output=True,
            )
            self.assertNotEqual(result.returncode, 0)
            self.assertIn("--order-resolution-contract", result.stderr)
            self.assertFalse(target.exists())

    def test_order_resolution_profile_merges_reserved_backend_and_verification_paths(
        self,
    ):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            profile = root / "profile"
            reserved_backend = profile / "backend" / "app" / "order_resolution"
            reserved_backend.mkdir(parents=True)
            shutil.copy2(
                ROOT / "profiles/order-resolution/.dockerignore", profile / ".dockerignore"
            )
            (reserved_backend / "durability.py").write_text(
                'SOURCE = "temporary-agent-c"\n', encoding="utf-8"
            )
            (reserved_backend / "effects.py").write_text(
                'SOURCE = "temporary-agent-c"\n', encoding="utf-8"
            )
            migrations = profile / "backend" / "migrations"
            migrations.mkdir(parents=True)
            (migrations / "0001_order_resolution_durability.sql").write_text(
                "-- temporary Agent C migration\n", encoding="utf-8"
            )
            reserved_tests = profile / "backend" / "tests"
            reserved_tests.mkdir(parents=True)
            (reserved_tests / "test_order_resolution_durability.py").write_text(
                'SOURCE = "temporary-agent-c"\n', encoding="utf-8"
            )
            (reserved_backend / "evaluation.py").write_text(
                'SOURCE = "temporary-agent-d"\n', encoding="utf-8"
            )
            evaluations = profile / "backend" / "evaluations"
            evaluations.mkdir(parents=True)
            (evaluations / "order-resolution-0.1.0.json").write_text(
                '{"source":"temporary-agent-d"}\n', encoding="utf-8"
            )
            (reserved_tests / "test_order_resolution_evaluation.py").write_text(
                'SOURCE = "temporary-agent-d"\n', encoding="utf-8"
            )
            (reserved_tests / "order_resolution_evidence_runner.py").write_text(
                'SOURCE = "temporary-agent-d"\n', encoding="utf-8"
            )
            reserved_verification = (
                profile / "verification" / "scenarios" / "order-resolution"
            )
            reserved_verification.mkdir(parents=True)
            (reserved_verification / "verification-contract.json").write_text(
                '{"source":"temporary-agent-d"}\n', encoding="utf-8"
            )
            (reserved_verification / "example-trust.json").write_text(
                '{"source":"temporary-agent-d-trust"}\n', encoding="utf-8"
            )
            contract = root / "acceptance-contract.json"
            contract.write_text('{"version":"0.1.0"}\n', encoding="utf-8")
            cases = root / "golden-cases.json"
            cases.write_text('{"cases":[]}\n', encoding="utf-8")
            contract_test = root / "test_order_resolution_contract.py"
            contract_test.write_text("import unittest\n", encoding="utf-8")
            target = root / "generated"

            with patch.object(instantiator, "ORDER_RESOLUTION_PROFILE", profile):
                instantiator.instantiate(
                    target,
                    profile="order-resolution",
                    order_resolution_contract=contract,
                    order_resolution_cases=cases,
                    order_resolution_test=contract_test,
                )

            self.assertEqual(
                (
                    target / "backend" / "app" / "order_resolution" / "durability.py"
                ).read_text(encoding="utf-8"),
                'SOURCE = "temporary-agent-c"\n',
            )
            self.assertEqual(
                (
                    target
                    / "verification"
                    / "scenarios"
                    / "order-resolution"
                    / "verification-contract.json"
                ).read_text(encoding="utf-8"),
                '{"source":"temporary-agent-d"}\n',
            )
            for relative in (
                "backend/app/order_resolution/effects.py",
                "backend/migrations/0001_order_resolution_durability.sql",
                "backend/tests/test_order_resolution_durability.py",
                "backend/app/order_resolution/evaluation.py",
                "backend/evaluations/order-resolution-0.1.0.json",
                "backend/tests/test_order_resolution_evaluation.py",
                "backend/tests/order_resolution_evidence_runner.py",
                "verification/scenarios/order-resolution/example-trust.json",
            ):
                self.assertTrue((target / relative).is_file(), relative)


if __name__ == "__main__":
    unittest.main()
