# Factory verification

Use an isolated Python 3.12 environment and the tool versions pinned in
[`requirements-dev.txt`](requirements-dev.txt). The PowerShell examples use
an illustrative absolute checkout path; replace it with your checkout.

## Factory Checks

```powershell
Set-Location -LiteralPath 'C:\Projects\software-factory\factory\verification'
python -m pip install -r requirements-dev.txt
$env:PYTHONPATH = (Resolve-Path ..).Path
python -m unittest discover -s tests -v
```

Expected test summary: `OK` (the count changes as regressions are added).

Run this suite for Factory contract and tooling changes. Contract fixtures are
synthetic and do not attest to deployed behavior. Formal
[readiness validation](../docs/readiness-validator.md) applies only when the
selected policy, plan, or applicable contract requires it.

With the same environment active, from the repository root:

```powershell
Set-Location -LiteralPath 'C:\Projects\software-factory'
python -m ruff check factory/scripts factory/verification
python -m ruff format --check factory/scripts factory/verification
python -m mypy --config-file factory/verification/mypy.ini factory/verification/readiness/release.py factory/verification/scripts
```

Expected: successful exit codes with no lint, formatting, or enforced type errors.

The existing `contracts` job also reports mypy diagnostics for the remaining
Factory verification code and tests. The Factory verification owner should
address that legacy debt before making the full-scope step enforcing. The
diagnostic job step runs real type analysis and can report failures; it is not
a pass or a formal readiness assessment.

## Project Structural Compliance

Run the existing
[`validate_project_compliance.py`](scripts/validate_project_compliance.py) CLI
for profiled project structural changes, using the same Python 3.12 environment
and existing `jsonschema` dependency. No cloud credentials or additional service
are required.

```powershell
Set-Location -LiteralPath 'C:\Projects\software-factory'
python factory/verification/scripts/validate_project_compliance.py factory/verification/fixtures/project-compliance
```

Expected output for the intact synthetic fixture (exit code `0`):

```text
Project structure valid. Structural validation only: check outcomes, functional behavior, security acceptance, deployed provenance and formal readiness remain unverified.
```

For your project, replace the positional project root with its absolute path.
The default manifest is `project-compliance.json` within that root; use
`--manifest <project-root-relative-json>` for another local manifest path.
Invalid declarations or missing/unsafe artifacts produce a diagnostic and exit
code `1`. This command does not generate or repair a project.

The [versioned manifest schema](contracts/project-compliance-manifest.schema.json)
and [synthetic fixture](fixtures/project-compliance/project-compliance.json)
define the current `0.2.0` shape:

- Declare explicit applicability and selected standards, retaining the six
  engineering standard IDs plus the cross-cutting `documentation` compatibility ID.
- Use the unchanged six template filename stems as role IDs, canonical template
  references, local Markdown artifacts, required sections, and linked check IDs.
  Baseline README, business/design, decisions, and results roles may share a
  single document; deployment scope adds the operations-runbook role.
- Technical-design declarations and artifacts must include
  `Stack and dependency versions`, `Component and trust-boundary diagram`, `4+1 architecture views`,
  and `Verification design`, alongside the existing required headings. The 4+1
  table must include Logical, Process, Development, Physical, and +1 Scenarios,
  each with a nonempty perspective and project-reference cell. These are structural
  checks, not verification of architecture/diagram correctness or view-reference targets.
- Link every declared standard to checks, every check to a template role and
  existing nonempty local evidence, and each check's `gate` to the canonical
  [G1–G6 organizational mapping](../maturity/README.md#organizational-categories-g1g6).
  These categories are not execution order or human approval gates.
- AI/model/agent applicability requires evaluation artifacts for a representative
  dataset, thresholds, and results linked to a testing/evaluation check.
  Protected-boundary applicability requires the canonical identity-flow content.
- Keep artifact/evidence paths confined to the project root. Use synthetic or
  sanitized committed fixtures; keep private evidence access-controlled and out
  of Git, including when retained locally for validation.

Version `0.2.0` replaces the metadata-only `0.1.0` shape; use the current schema
and example rather than adding undocumented fields. The validator checks
structure, declared relationships, selected headings, and local files/JSON syntax.
It does **not** execute application tests, security scans, or evaluations, or
establish evidence truth, freshness, provenance, functional acceptance, security
acceptance, evaluation acceptance, or formal readiness. A synthetic
`unverified` artifact can be structurally valid without being a passing check.
The minimum structural relationships do not replace the full
[POC/Prototype policies](../maturity/README.md) or activate unselected controls.
In particular, no protected-boundary declaration can waive baseline scan requirements.

For the Part One retrofit's bounded implementation/evidence coverage, see the
[consolidated refinement matrix](../docs/part-one-canonical-source-map.md#consolidated-part-one-refinement-compliance-matrix)
and [current checklist](../docs/master-checklist.md#current-work).

## Application Verification

Application tests, fixtures, and evaluations live with their Golden Path.
Golden Path cases that call a protected API as the signed-in operator follow the
[delegated API test authentication standard](../standards/delegated-api-test-authentication.md).
