import re
import unittest
from pathlib import Path
from urllib.parse import unquote, urlsplit


ROOT = Path(__file__).resolve().parents[3]
TEMPLATE_DIR = ROOT / "factory" / "docs" / "templates"
TEMPLATE_FIELDS = {
    "project-readme.md": (
        ("problem and intended users",),
        ("prerequisites and supported runtime",),
        ("architecture",),
        ("run build test commands",),
        ("deployment target",),
    ),
    "business-specification.md": (
        ("case id", "core acceptance"),
        ("requirement id",),
        ("expected observable result",),
        ("essential denial and recovery cases",),
        ("expected denial and no effect evidence",),
    ),
    "technical-design.md": (
        ("framework runtime hosting and exact versions",),
        ("alternatives considered",),
        ("user journey",),
        ("technical and data flow",),
        ("agent and tool flow",),
        ("canonical end to end identity flow",),
        ("stack and dependency versions",),
        ("4 1 architecture views",),
        ("logical",),
        ("process",),
        ("development",),
        ("physical",),
        ("scenarios",),
        ("trust boundaries",),
        ("component and trust boundary diagram",),
        ("centralized error handling",),
    ),
    "operations-runbook.md": (
        ("prerequisites dependencies and owning team",),
        ("configuration",),
        ("deploy",),
        ("smoke and verify",),
        ("rollback and recovery",),
        ("troubleshooting and escalation",),
    ),
    "decision-history.md": (
        ("id date",),
        ("owner and context",),
        ("options considered", "trade offs"),
        ("decision and rationale",),
    ),
    "acceptance-results.md": (
        ("requirement and case matrix",),
        ("check evidence source",),
        ("observed outcome",),
        ("source revision",),
        ("deployment revision", "image digest"),
        ("representative dataset version",),
        ("predeclared rubric threshold",),
        ("structural compliance",),
    ),
}
SCOPED_DOCS = (
    ROOT / "AGENTS.md",
    ROOT / ".github" / "copilot-instructions.md",
    ROOT / "factory" / "standards" / "engineering-standards.md",
    ROOT / "factory" / "docs" / "creating-a-golden-path.md",
    ROOT / "factory" / "maturity" / "README.md",
    ROOT / "factory" / "verification" / "README.md",
    ROOT / "factory" / "verification" / "contracts" / "README.md",
    ROOT / "factory" / "docs" / "part-one-canonical-source-map.md",
)
# Check active references only; do not recursively traverse historical records.
SCOPED_FILES = {path.relative_to(ROOT).as_posix() for path in SCOPED_DOCS} | {
    "factory/docs/master-checklist.md",
    "factory/docs/part-one-retrofit-execution-log.md",
    "factory/docs/readiness-contract.md",
    "factory/docs/readiness-validator.md",
    "factory/maturity/poc.yaml",
    "factory/maturity/prototype.yaml",
    "factory/scripts/security_gate.py",
    "factory/verification/requirements-dev.txt",
    "factory/verification/contracts/project-compliance-manifest.schema.json",
    "factory/verification/contracts/examples/project-compliance-manifest.valid.json",
    "factory/verification/contracts/release-evidence.schema.json",
    "factory/verification/fixtures/project-compliance",
    "factory/verification/fixtures/project-compliance/project-compliance.json",
    "factory/verification/readiness/release.py",
    "factory/verification/scripts/validate_project_compliance.py",
    ".github/workflows/ci.yml",
    ".github/workflows/security-gate.yml",
}
STANDARD_IDS = (
    "architecture",
    "code-quality",
    "security-identity",
    "observability",
    "testing-evaluations",
    "delivery-operations",
)
CATEGORIES = {
    "G1": "Build and quality",
    "G2": "Security and identity",
    "G3": "Deployment",
    "G4": "Observability",
    "G5": "Business verification",
    "G6": "Governance and operational readiness",
}
MARKDOWN_LINK = re.compile(r"(?<!!)\[[^\]]+\]\(\s*(<[^>]+>|[^)\s]+)(?:\s+[^)]*)?\)")
HEADING = re.compile(r"(?m)^\s{0,3}#{1,6}\s+(.+?)\s*#*\s*$")
PLACEHOLDER_SEGMENT = re.compile(r"^(?:<[^<>]+>|\{\{[^{}]+\}\}|\$\{[^{}]+\}|\{[^{}]+\})$")


def _normalize(value):
    return re.sub(r"[^a-z0-9]+", " ", value.casefold()).strip()


def _scoped_target(path):
    try:
        relative = path.relative_to(ROOT).as_posix()
    except ValueError:
        return False
    return (
        relative in SCOPED_FILES
        or relative == "factory/docs/templates"
        or (relative.rpartition("/")[0] == "factory/docs/templates" and relative.endswith(".md"))
    )


def _link_destination(raw):
    destination = raw[1:-1] if raw.startswith("<") and raw.endswith(">") else raw
    parsed = urlsplit(destination)
    if (
        parsed.scheme
        or parsed.netloc
        or not (parsed.path or parsed.fragment)
        or parsed.path.startswith("/")
    ):
        return None
    path = unquote(parsed.path)
    if any(PLACEHOLDER_SEGMENT.fullmatch(part) for part in path.replace("\\", "/").split("/")):
        return None
    return path, unquote(parsed.fragment)


def _heading_anchors(text):
    return {
        re.sub(r"[^\w -]", "", heading.casefold()).replace(" ", "-")
        for heading in HEADING.findall(text)
    }


class FactoryDocumentationTests(unittest.TestCase):
    def test_six_standards_keep_documentation_cross_cutting(self):
        text = (ROOT / "factory" / "standards" / "engineering-standards.md").read_text(
            encoding="utf-8"
        )
        self.assertEqual(tuple(re.findall(r"(?m)^### `([^`]+)` — ", text)), STANDARD_IDS)
        self.assertIn("## Cross-cutting documentation", text)
        self.assertIn("`documentation` ID remains", text)
        self.assertNotIn("seven standards", text.casefold())

    def test_nine_delivery_practices_remain_advisory(self):
        text = (ROOT / "factory" / "standards" / "engineering-standards.md").read_text(
            encoding="utf-8"
        )
        practices = text.split("## Delivery practices\n", 1)[1].split("\n## ", 1)[0]
        self.assertIn("guiding practices, not additional approval gates", practices)
        self.assertEqual(
            re.findall(r"(?m)^- \*\*([^*]+):\*\*", practices),
            [
                "Value-first execution",
                "Parallel execution",
                "Early vertical slice",
                "Human dependency management",
                "Unattended execution",
                "Blocker isolation",
                "Adaptive troubleshooting",
                "Durable checkpoints",
                "Evidence-based progress",
            ],
        )

    def test_template_sections_cover_part_one_requirements(self):
        for filename, required_fields in TEMPLATE_FIELDS.items():
            path = TEMPLATE_DIR / filename
            text = path.read_text(encoding="utf-8")
            headings = {_normalize(match) for match in HEADING.findall(text)}
            normalized_text = _normalize(text)
            with self.subTest(template=filename):
                for alternatives in required_fields:
                    accepted = {_normalize(value) for value in alternatives}
                    self.assertTrue(
                        headings.intersection(accepted)
                        or any(value in normalized_text for value in accepted),
                        f"{filename} lacks required section or field: {alternatives}",
                    )

    def test_selected_internal_markdown_links_resolve(self):
        template_paths = tuple(TEMPLATE_DIR / name for name in TEMPLATE_FIELDS)
        for source in (*SCOPED_DOCS, *template_paths):
            source_text = source.read_text(encoding="utf-8")
            source_name = source.relative_to(ROOT).as_posix()
            for match in MARKDOWN_LINK.finditer(source_text):
                destination = _link_destination(match.group(1))
                if destination is None:
                    continue
                relative_path, fragment = destination
                target = (
                    (source.parent / relative_path).resolve() if relative_path else source.resolve()
                )
                if not _scoped_target(target):
                    continue
                with self.subTest(source=source_name, target=destination):
                    self.assertTrue(
                        target.exists(),
                        f"{source_name} links to missing local target {destination}",
                    )
                    if fragment and target.suffix.casefold() == ".md" and target.is_file():
                        self.assertIn(
                            fragment,
                            _heading_anchors(target.read_text(encoding="utf-8")),
                            f"{source_name} links to missing heading {destination}",
                        )

    def test_local_link_fragments_are_not_silently_ignored(self):
        self.assertEqual(_link_destination("#current-work"), ("", "current-work"))
        self.assertEqual(
            _link_destination("../maturity/README.md#organizational-categories-g1g6"),
            ("../maturity/README.md", "organizational-categories-g1g6"),
        )
        self.assertIn(
            "organizational-categories-g1g6",
            _heading_anchors("## Organizational Categories (G1–G6)\n"),
        )

    def test_categories_map_existing_policy_and_flow_ids_once(self):
        maturity = ROOT / "factory" / "maturity"
        text = (maturity / "README.md").read_text(encoding="utf-8")
        rows = re.findall(r"(?m)^\| (G[1-6]) ([^|]+?) \| ([^|]+) \| ([^|]+) \|$", text)
        self.assertEqual({category: name for category, name, _, _ in rows}, CATEGORIES)
        self.assertEqual(len(rows), len(CATEGORIES))
        anchors = " ".join(row[2] for row in rows)
        mapped = re.findall(r"\b(?:POC|PROTOTYPE)-\d+\b", anchors)
        expected = []
        for filename in ("poc.yaml", "prototype.yaml"):
            policy = (maturity / filename).read_text(encoding="utf-8")
            expected.extend(re.findall(r"(?m)^  - id: ((?:POC|PROTOTYPE)-\d+)$", policy))
        self.assertCountEqual(mapped, expected)
        self.assertEqual(len(mapped), len(set(mapped)))
        poc = (maturity / "poc.yaml").read_text(encoding="utf-8")
        flow = poc.split("\nflow:\n", 1)[1].split("\ngates:\n", 1)[0]
        flow_ids = re.findall(r"(?m)^  - id: ([a-z0-9-]+)$", flow)
        mapped_flows = [value for value in re.findall(r"`([^`]+)`", anchors) if value in flow_ids]
        self.assertCountEqual(mapped_flows, flow_ids)
        self.assertIn("not sequential gates", text)

    def test_policy_references_resolve(self):
        maturity = ROOT / "factory" / "maturity"
        for filename in ("poc.yaml", "prototype.yaml"):
            policy = (maturity / filename).read_text(encoding="utf-8")
            references = policy.split("\nreferences:\n", 1)[1]
            targets = re.findall(r"(?m)^  \w+: (\S+)$", references)
            targets.extend(re.findall(r"(?m)^  source: (\S+)$", policy))
            self.assertTrue(targets)
            for destination in targets:
                with self.subTest(policy=filename, target=destination):
                    self.assertTrue((maturity / destination).is_file())

    def test_poc_baseline_and_prototype_additions_are_explicit(self):
        maturity = ROOT / "factory" / "maturity"
        poc = (maturity / "poc.yaml").read_text(encoding="utf-8")
        prototype = (maturity / "prototype.yaml").read_text(encoding="utf-8")
        for required in (
            "objective, not a bypass",
            "4+1 views",
            "canonical end-to-end identity flow",
            "centralized error handling",
            "Critical/High",
            "unknown severity",
            "structural compliance",
            "evaluations are mandatory",
            "Foundry Native Evals",
        ):
            with self.subTest(poc=required):
                self.assertIn(required, poc)
        for required in (
            "inherits: poc",
            "separate builder and independent verifier",
            "comprehensive automated E2E and integration",
            "browser/Playwright",
            "cross-user/role/tenant",
            "enhanced privacy-safe metrics and dashboards",
        ):
            with self.subTest(prototype=required):
                self.assertIn(required, prototype)
        self.assertFalse((maturity / "production.yaml").exists())


if __name__ == "__main__":
    unittest.main()
