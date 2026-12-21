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
    ),
}
SCOPED_DOCS = (
    ROOT / "AGENTS.md",
    ROOT / ".github" / "copilot-instructions.md",
    ROOT / "factory" / "standards" / "engineering-standards.md",
    ROOT / "factory" / "docs" / "creating-a-golden-path.md",
)
SCOPED_FILES = {
    "AGENTS.md",
    ".github/copilot-instructions.md",
    "factory/standards/engineering-standards.md",
    "factory/docs/creating-a-golden-path.md",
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
    if parsed.scheme or parsed.netloc or not parsed.path or parsed.path.startswith("/"):
        return None
    path = unquote(parsed.path)
    if any(PLACEHOLDER_SEGMENT.fullmatch(part) for part in path.replace("\\", "/").split("/")):
        return None
    return path


class FactoryDocumentationTests(unittest.TestCase):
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
                target = (source.parent / destination.split("#", 1)[0]).resolve()
                if not _scoped_target(target):
                    continue
                with self.subTest(source=source_name, target=destination):
                    self.assertTrue(
                        target.exists(),
                        f"{source_name} links to missing local target {destination}",
                    )


if __name__ == "__main__":
    unittest.main()
