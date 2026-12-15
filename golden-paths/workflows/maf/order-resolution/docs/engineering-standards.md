# Order Resolution engineering practices

The [Factory engineering standards](../../../../../factory/standards/engineering-standards.md)
define universal safeguards. This guide maps them to the tools and checks
that Order Resolution actually uses; it adds no gate or authorization.
The selected [maturity policy](../../../../../factory/maturity/README.md)
and approved plan determine applicable checks. See [local development](development.md)
for setup and [verification](../verification/README.md) for test and evidence
procedures.

## CI matrix

[Readiness validation CI](../../../../../.github/workflows/ci.yml) is the
source of truth for job commands. “Enforcing” means a check fails its CI job,
not that a local test or CI run authorizes a deployment.

| Scope | Enforcing in CI | Diagnostic or coverage limit |
| --- | --- | --- |
| Backend, Business, deployment, hosted and verification Python (`maf-core`) | Locked backend and Business installs, framework supply-chain verification, Ruff lint and format across all five paths, strict mypy for Business, and mypy for the backend domain and supply-chain verifier. PostgreSQL-backed application/Business/publisher regressions and the synthetic evaluation baseline run in the same job. | Broader backend/deployment and package-aware verification mypy may report failures without failing the job. These are type diagnostics, not a pass; maintainers own the existing debt. |
| Hosted image (`maf-independent`) | In an independent copy, Python 3.13 installs hashed requirements, runs hosted tests, builds the publisher's Linux/amd64 image and verifies its Responses server, prewarm and non-root entrypoint without Azure credentials. | Hosted `src` mypy is diagnostic. Image and loopback fixtures do not prove a deployed image, authentication, or continuation across live revisions. |
| Frontend (`maf-frontend`, `maf-browser`) | Node 22 workspace lock, ESLint and Prettier, Vitest, strict TypeScript before Vite, CSP verification, and isolated Chromium local, Studio, history and responsive fixtures. | The frontend compiler checks maintained TS/TSX, configuration, tests and CSP JavaScript through `checkJs`; ESLint uses its supported root TypeScript parser compiler. Browser fixtures do not exercise live Entra. |
| Deployment and verification PowerShell (`maf-offline-synthetic`) | PSScriptAnalyzer 1.24.0 parser/error findings and formatter; offline-launcher and deployment tests in an independent copy. | Warnings, including naming and `ShouldProcess` conventions, remain visible for the script owner. This is not static type checking or an Azure run. |
| Bicep and Compose (`maf-infrastructure`, `maf-compose`) | Bicep compilation and infrastructure contracts; independent Compose build, explicit migration, health, anonymous denial, SPA headers and non-root/private checkpoint permissions. | Compilation is not resource deployment. Synthetic auth settings, disposable PostgreSQL 17 and locally built images cannot establish cloud grants, TLS or live behavior. |
| Factory verification (`contracts`) | Factory tooling checks and regressions, documented separately in [Factory verification](../../../../../factory/verification/README.md). | Full-scope Factory mypy is separately diagnostic; Factory is not a Golden Path runtime dependency. |

## Static check commands

The commands below mirror CI from the Golden Path root and use CI's Linux
paths. On Windows use `backend\.venv\Scripts\python.exe` for the backend
environment and `Push-Location`/`Pop-Location` instead of shell subshells.
Use Python 3.12 for the backend/Business checks, and Python 3.13 for the
independent hosted-runtime check. The hosted package permits Python 3.12 and
3.13; the image and independent CI use 3.13. Keep the
[backend](../backend/pyproject.toml), [Business](../business-service/pyproject.toml),
[hosted](../hosted-agent/pyproject.toml), and [frontend](../frontend/package.json)
manifests and locks aligned.

**Enforcing Python checks** (uv `0.9.26` in CI):

```bash
uv sync --locked --project backend
uv sync --locked --project business-service --extra dev
(cd business-service && uv run --no-sync mypy)
uv pip install --python backend/.venv/bin/python -r requirements-dev.txt
backend/.venv/bin/python -m ruff check backend business-service hosted-agent verification deployment
backend/.venv/bin/python -m ruff format --check backend business-service hosted-agent verification deployment
backend/.venv/bin/python -m mypy backend/app/domain verification/verify_framework_supply_chain.py
```

For the formatter's write mode, remove `--check` from the same Ruff command.
Business keeps its package-specific Ruff and strict mypy configuration;
the clean domain/verifier command is not full backend mypy coverage.

**Diagnostic Python type checks** (same root unless a subshell changes it):

```bash
backend/.venv/bin/python -m mypy backend deployment
(cd verification && ../backend/.venv/bin/python -m mypy --config-file ../mypy.ini .)
```

For the hosted diagnostic, use the separate Python 3.13 environment with
`hosted-agent/requirements.txt` installed with `--require-hashes` and
`requirements-dev.txt` installed; run `python -m mypy hosted-agent/src`.
The CI diagnostic steps run these analyses and report their actual failures
with `continue-on-error`; they do not mark the analyzed sources type-clean.

**Enforcing frontend checks** (Node 22):

```bash
npm ci --no-audit --no-fund
npm run lint
npm run format:check
npm test --workspace frontend
npm run build --workspace frontend
npm run check-csp --workspace frontend
```

`npm run build --workspace frontend` already invokes `tsc --noEmit` through its
`typecheck` script before Vite. Use `npm run format` to apply workspace
Prettier formatting. The [workspace scripts](../package.json) name the
checked paths; Markdown and generated dependencies are not included.

**Enforcing PowerShell format and analysis** (PowerShell 7, at project root):

```powershell
$ErrorActionPreference = 'Stop'
Import-Module PSScriptAnalyzer -RequiredVersion 1.24.0
$scripts = Get-ChildItem deployment,verification -Recurse -Filter *.ps1 -File
$findings = @($scripts | ForEach-Object { Invoke-ScriptAnalyzer -Path $_.FullName })
$findings | Format-Table ScriptName, Line, RuleName, Severity, Message -Wrap
$unformatted = @($scripts | Where-Object {
  $content = Get-Content -LiteralPath $_.FullName -Raw
  (Invoke-Formatter -ScriptDefinition $content) -cne $content
})
if ($unformatted.Count) {
  throw "PSScriptAnalyzer formatting required: $($unformatted.FullName -join ', ')"
}
if ($findings | Where-Object { $_.Severity -in 'Error', 'ParseError' }) {
  throw 'PowerShell has blocking static-analysis findings.'
}
```

CI installs that pinned module with
`Install-Module PSScriptAnalyzer -RequiredVersion 1.24.0 -Repository PSGallery -Scope CurrentUser -Force`.

## Security CI and evidence limits

The [GitHub security workflow](../../../../../.github/workflows/security-gate.yml)
checks both merge-ref and exact-head source where specified. It runs CodeQL
for Python, JavaScript/TypeScript and Actions, checksum-pinned Gitleaks on
checked-out source (redacted results, not Git history), OSV on discovered
supported lockfiles, dependency review of the PR delta, and application
security evidence from CI for the exact PR head. The aggregate requires
every evidence job to succeed. CodeQL critical or unclassified findings,
critical dependency findings, secret findings, and invalid or incomplete
evidence block their respective configured jobs. Successful extraction or
upload alone is not a findings verdict. The workflow does not cover image
layers, arbitrary generated artifacts, unsupported lockfiles, or separate
GitHub secret scanning/push-protection settings.

Application fixtures exercise protected-route authorization, case and
reviewer binding, app-only callbacks, idempotency, CSP, non-root execution
and application telemetry behavior. They cannot establish deployed role
assignments, export coverage, current live recovery or production security.
Keep failed, blocked and unverified evidence distinct; the CI aggregate
does not select maturity gates or waive any security-critical check. Record
the exact source and applicable evidence in the
[Factory checklist](../../../../../factory/docs/master-checklist.md).
