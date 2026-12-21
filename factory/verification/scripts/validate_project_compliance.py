"""Validate declared project structure, not check outcomes or release readiness."""

import argparse
import json
import re
import sys
from pathlib import Path, PurePosixPath, PureWindowsPath
from typing import NotRequired, TypedDict, cast

from jsonschema import Draft202012Validator


SCHEMA = (
    Path(__file__).resolve().parents[1] / "contracts" / "project-compliance-manifest.schema.json"
)
TEMPLATE_SECTIONS = {
    "project-readme": (
        "Overview",
        "Quickstart",
        "Architecture and documentation",
        "Verification and delivery",
    ),
    "business-specification": (
        "Context and scope",
        "Core acceptance",
        "Essential denial and recovery cases",
    ),
    "technical-design": (
        "Scope and choices",
        "Stack and dependency versions",
        "Architecture and interfaces",
        "Component and trust-boundary diagram",
        "4+1 architecture views",
        "User journey",
        "Technical and data flow",
        "Verification design",
        "Risks, observability, and recovery",
    ),
    "decision-history": ("Decision records", "Change history"),
    "acceptance-results": ("Run context", "Requirement and case matrix", "Summary and gaps"),
    "operations-runbook": (
        "Scope and authorization",
        "Deploy",
        "Smoke and verify",
        "Rollback and recovery",
        "Troubleshooting and escalation",
        "Operations ownership",
    ),
}
ROLE_STANDARD = {
    "business-specification": "testing-evaluations",
    "technical-design": "architecture",
    "acceptance-results": "testing-evaluations",
    "operations-runbook": "delivery-operations",
}
HEADING = re.compile(r"^ {0,3}(#{1,6})[ \t]+(.+?)(?:[ \t]+#+)?[ \t]*$")
FENCE = re.compile(r"^ {0,3}(`{3,}|~{3,})(.*)$")


class Template(TypedDict):
    id: str
    reference: str
    artifact: str
    required_sections: list[str]
    check_ids: list[str]


class Check(TypedDict):
    id: str
    standard_id: str
    gate: str
    procedure: str


class Evidence(TypedDict):
    check_id: str
    reference: str


class Applicability(TypedDict):
    ai_or_agent: bool
    deployment: bool
    protected_boundaries: bool


class Evaluation(TypedDict):
    check_id: str
    representative_dataset: str
    thresholds: str
    results: str


class Manifest(TypedDict):
    applicable_standards: list[str]
    selected_templates: list[Template]
    required_checks: list[Check]
    evidence_references: list[Evidence]
    applicability: Applicability
    evaluation: NotRequired[Evaluation]


class ComplianceError(ValueError):
    """A project declaration or local artifact is structurally invalid."""


def _unique_object(pairs: list[tuple[str, object]]) -> dict[str, object]:
    result: dict[str, object] = {}
    for key, value in pairs:
        if key in result:
            raise ComplianceError(f"Duplicate JSON key: {key!r}.")
        result[key] = value
    return result


def _reject_constant(value: str) -> object:
    raise ComplianceError(f"Invalid JSON constant: {value}.")


def _read_json(path: Path) -> object:
    try:
        return cast(
            object,
            json.loads(
                path.read_text(encoding="utf-8"),
                object_pairs_hook=_unique_object,
                parse_constant=_reject_constant,
            ),
        )
    except json.JSONDecodeError as error:
        raise ComplianceError(f"Invalid JSON in {path.name!r}: {error.msg}.") from error


def _local_file(root: Path, reference: str) -> Path:
    windows_path = PureWindowsPath(reference)
    parts = reference.replace("\\", "/").split("/")
    if (
        windows_path.anchor
        or windows_path.is_reserved()
        or PurePosixPath(reference).is_absolute()
        or any(character in reference for character in ":?#")
        or any(ord(character) < 32 for character in reference)
        or any(part in {"", ".", ".."} or part.endswith((" ", ".")) for part in parts)
    ):
        raise ComplianceError(f"Reference must be a confined project-relative file: {reference!r}.")
    try:
        path = root.joinpath(*parts).resolve(strict=True)
    except (OSError, RuntimeError) as error:
        raise ComplianceError(f"Missing or unresolvable local file: {reference!r}.") from error
    if not path.is_relative_to(root):
        raise ComplianceError(f"Reference escapes the project root: {reference!r}.")
    if not path.is_file() or not path.read_bytes().strip():
        raise ComplianceError(f"Required artifact is not a nonempty file: {reference!r}.")
    if ".json" in {path.suffix.casefold(), windows_path.suffix.casefold()}:
        document = _read_json(path)
        if not isinstance(document, (dict, list)) or not document:
            raise ComplianceError(
                f"JSON artifact must contain a nonempty object or array: {reference!r}."
            )
    return path


def _normalized(value: str) -> str:
    return " ".join(value.casefold().split())


def _sections(text: str) -> dict[str, list[str]]:
    text = re.sub(r"<!--.*?(?:-->|$)", "", text, flags=re.DOTALL)
    lines = text.splitlines()
    headings: list[tuple[int, str, int]] = []
    fence_character = ""
    fence_length = 0
    for index, line in enumerate(lines):
        fence = FENCE.match(line)
        if fence_character:
            if (
                fence
                and fence[1][0] == fence_character
                and len(fence[1]) >= fence_length
                and not fence[2].strip()
            ):
                fence_character = ""
                lines[index] = ""
            continue
        if fence:
            fence_character, fence_length = fence[1][0], len(fence[1])
            lines[index] = ""
            continue
        heading = HEADING.match(line)
        if heading:
            headings.append((len(heading[1]), _normalized(heading[2]), index))
            lines[index] = ""
    sections: dict[str, list[str]] = {}
    for position, (level, title, start) in enumerate(headings):
        end = next(
            (line for depth, _, line in headings[position + 1 :] if depth <= level),
            len(lines),
        )
        body = "\n".join(lines[start + 1 : end]).strip()
        sections.setdefault(title, []).append(body)
    return sections


def _unique_ids(values: list[str], label: str) -> None:
    if len(set(values)) != len(values):
        raise ComplianceError(f"Duplicate {label} IDs.")


def _validate_architecture_views(body: str) -> None:
    required = {"logical", "process", "development", "physical", "+1 scenarios"}
    observed: set[str] = set()
    for line in body.splitlines():
        cells = [cell.strip() for cell in line.strip().split("|")]
        if len(cells) != 5 or cells[0] or cells[-1]:
            continue
        view = _normalized(cells[1])
        if view not in required:
            continue
        if view in observed or not cells[2] or not cells[3]:
            raise ComplianceError(
                f"4+1 architecture view {view!r} needs one perspective and project reference row."
            )
        observed.add(view)
    if missing := required - observed:
        raise ComplianceError(
            f"Missing required 4+1 architecture view rows: {', '.join(sorted(missing))}."
        )


def _validate_templates(root: Path, manifest: Manifest, checks: dict[str, Check]) -> None:
    templates = manifest["selected_templates"]
    _unique_ids([template["id"] for template in templates], "template")
    selected = {template["id"] for template in templates}
    required = set(TEMPLATE_SECTIONS) - {"operations-runbook"}
    if manifest["applicability"]["deployment"]:
        required.add("operations-runbook")
    if missing := required - selected:
        raise ComplianceError(f"Missing required template roles: {', '.join(sorted(missing))}.")
    linked_checks: set[str] = set()
    for template in templates:
        template_id = template["id"]
        if template["reference"] != f"factory/docs/templates/{template_id}.md":
            raise ComplianceError(f"Unknown canonical template reference for {template_id!r}.")
        references = set(template["check_ids"])
        if references - checks.keys():
            raise ComplianceError(f"Dangling template check reference in {template_id!r}.")
        standard = ROLE_STANDARD.get(template_id)
        if standard and not any(
            checks[check_id]["standard_id"] == standard for check_id in references
        ):
            raise ComplianceError(f"Template {template_id!r} must link a {standard!r} check.")
        linked_checks.update(references)
        required_sections = set(TEMPLATE_SECTIONS[template_id])
        if template_id == "technical-design":
            if manifest["applicability"]["protected_boundaries"]:
                required_sections.add("Canonical end-to-end identity flow (when identity applies)")
            if manifest["applicability"]["ai_or_agent"]:
                required_sections.add("Agent and tool flow (only for agent applications)")
        declared = [_normalized(section) for section in template["required_sections"]]
        _unique_ids(declared, "section")
        if {_normalized(section) for section in required_sections} - set(declared):
            raise ComplianceError(f"Missing required section declarations for {template_id!r}.")
        artifact = _local_file(root, template["artifact"])
        if artifact.suffix.casefold() != ".md":
            raise ComplianceError(f"Template {template_id!r} requires a Markdown artifact.")
        sections = _sections(artifact.read_text(encoding="utf-8"))
        for heading in declared:
            matches = sections.get(heading, [])
            if len(matches) != 1 or not matches[0]:
                raise ComplianceError(
                    f"Missing, empty or ambiguous required section {heading!r} in {template['artifact']!r}."
                )
        if template_id == "technical-design":
            _validate_architecture_views(sections["4+1 architecture views"][0])
    if checks.keys() - linked_checks:
        raise ComplianceError(
            "Every required check must be linked from a selected template artifact."
        )


def validate_project(
    project_root: Path, manifest_reference: str = "project-compliance.json"
) -> None:
    """Reject invalid declarations, missing sections, and unsafe or absent local references."""
    try:
        root = project_root.resolve(strict=True)
    except RuntimeError as error:
        raise ComplianceError("Project root contains an unresolvable symlink.") from error
    if not root.is_dir():
        raise ComplianceError("Project root must be a directory.")
    document = _read_json(_local_file(root, manifest_reference))
    schema = cast(dict[str, object], _read_json(SCHEMA))
    errors = list(Draft202012Validator(schema).iter_errors(document))
    if errors:
        raise ComplianceError("Manifest schema: " + "; ".join(error.message for error in errors))
    manifest = cast(Manifest, document)
    required_checks = manifest["required_checks"]
    _unique_ids([check["id"] for check in required_checks], "check")
    checks = {check["id"]: check for check in required_checks}
    standards = set(manifest["applicable_standards"])
    covered = {check["standard_id"] for check in required_checks}
    if covered - standards:
        raise ComplianceError("A required check references a standard that is not applicable.")
    if standards - covered:
        raise ComplianceError("Every applicable standard must have a required check.")
    applicability = manifest["applicability"]
    for condition, standard in (
        (applicability["deployment"], "delivery-operations"),
        (applicability["protected_boundaries"], "security-identity"),
    ):
        if condition and standard not in standards:
            raise ComplianceError(f"Declared scope requires applicable standard {standard!r}.")
    _validate_templates(root, manifest, checks)
    evidence: dict[str, set[Path]] = {check_id: set() for check_id in checks}
    for item in manifest["evidence_references"]:
        check_id = item["check_id"]
        if check_id not in checks:
            raise ComplianceError(f"Dangling evidence check reference: {check_id!r}.")
        path = _local_file(root, item["reference"])
        if path in evidence[check_id]:
            raise ComplianceError(f"Duplicate evidence reference for check {check_id!r}.")
        evidence[check_id].add(path)
    if any(not references for references in evidence.values()):
        raise ComplianceError("Every required check must reference local evidence.")
    if "evaluation" in manifest:
        evaluation = manifest["evaluation"]
        check_id = evaluation["check_id"]
        if check_id not in checks or checks[check_id]["standard_id"] != "testing-evaluations":
            raise ComplianceError(
                "Evaluation must reference an applicable testing-evaluations check."
            )
        for reference in (
            evaluation["representative_dataset"],
            evaluation["thresholds"],
            evaluation["results"],
        ):
            if _local_file(root, reference) not in evidence[check_id]:
                raise ComplianceError(
                    "Each evaluation artifact must be evidence for its evaluation check."
                )


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("project_root", type=Path)
    parser.add_argument(
        "--manifest",
        default="project-compliance.json",
        help="Project-root-relative manifest path (default: project-compliance.json).",
    )
    args = parser.parse_args(argv)
    try:
        validate_project(args.project_root, args.manifest)
    except (OSError, ValueError) as error:
        print(f"Project structural compliance failed: {error}", file=sys.stderr)
        return 1
    print(
        "Project structure valid. Structural validation only: check outcomes, functional behavior, "
        "security acceptance, deployed provenance and formal readiness remain unverified."
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
