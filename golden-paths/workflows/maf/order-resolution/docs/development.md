# Development and debugging

Complete [setup](setup.md) first. Compose is the simplest integrated path;
only the web port is published. For a direct local run, use a separately
accessible PostgreSQL database, a private checkpoint directory, and set all
direct backend inputs in the launching environment. From `backend`:

```text
uv run --locked uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload --no-access-log
```

On Windows, explicitly select Python's native Selector loop for Psycopg's
asynchronous activity-stream connections, including runs without reload:

```text
uv run --locked uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload --no-access-log --loop asyncio:SelectorEventLoop
```

The Windows VS Code backend launch uses the same Uvicorn option. Other
platforms retain Uvicorn's default loop selection. This does not change the
process-wide asyncio policy or replace an already running loop. An embedded
ASGI host on Windows must also select a compatible loop before starting;
the default Proactor loop is unsupported by Psycopg async connections.
Windows Selector loops have Python's socket-count and asynchronous
subprocess/pipe limitations; this is local development support, not evidence
of Windows production capacity. Linux container startup is unchanged.

From `frontend`, set the three public `VITE_` inputs and run:

```text
npm run dev
```

Vite prints its loopback URL and proxies `/api` to port 8000. Register that
exact development origin as a SPA redirect in the existing Entra application.
Interactive sign-in requires valid existing Entra configuration; the
synthetic application does not require a model. Do not expose the reload
server publicly or put credentials in Vite configuration.

The project includes VS Code tasks and launch configurations in `.vscode/`.
Open the project root, select `backend/.venv`, and use the backend or Chrome
launch configurations as described in the [README](../README.md). Interactive
debugger operation is unverified. Be careful not to inspect or record tokens,
payloads, or secrets. Check startup failures and recovery messages in the
local process or Compose service logs. See [operations](operations.md).

The tests use isolated identities, not an interactive login bypass. Use the
[test guide](testing.md) to validate extensions, including recovery.

## Static checks

From the Golden Path root, use Python 3.12 for backend and Business, Python
3.13 for the independent hosted check, and Node 22 for the frontend.
Install the locked component dependencies first. Use a development
environment, not the runtime image, for the checks:

```text
python -m pip install -r requirements-dev.txt
python -m ruff check backend business-service hosted-agent verification deployment
python -m mypy backend/app/domain verification/verify_framework_supply_chain.py
npm ci
npm run lint
```

The [existing CI workflow](../../../../../.github/workflows/ci.yml) also
records the broader diagnostic type checks.

| Scope | Enforcing checks in the existing jobs | Diagnostic scope |
| --- | --- | --- |
| Backend, Business, hosted, deployment, verification Python | Ruff lint and format across all five paths. Business retains its stricter Ruff rules and strict mypy. Backend domain and framework supply-chain verifier have a clean mypy check. | Backend and deployment, verification (including fixtures), and hosted `src` each have package-aware mypy runs. The owning maintainers must resolve reported legacy type debt before making those steps enforcing. |
| Frontend and verification JavaScript | ESLint and Prettier on maintained TS/TSX and the CSP JavaScript. Strict TypeScript checks source, Vitest/Playwright tests and configs, and CSP JavaScript via `checkJs`; compiled JS from dependencies is not checked. | ESLint uses its supported TypeScript parser compiler from the workspace root; the frontend's separate locked compiler remains authoritative for type checking. |
| Deployment and verification PowerShell | PSScriptAnalyzer 1.24.0 parser, error-severity analysis, and formatter. | Warnings remain visible for operator-script owners to triage, including existing naming and `ShouldProcess` conventions; this is not static type checking. |

Use `python -m ruff format backend business-service hosted-agent verification deployment`
and `npm run format` to format source. Confirm with `python -m ruff format --check`
over those same paths and `npm run format:check`. Reformat any files the
Prettier check still reports, then verify again.
After importing PSScriptAnalyzer 1.24.0 in PowerShell 7, its formatter
can be applied to the maintained scripts using:

```powershell
Get-ChildItem deployment,verification -Recurse -Filter *.ps1 -File |
  ForEach-Object {
    $scriptText = Get-Content -LiteralPath $_.FullName -Raw
    $formatted = Invoke-Formatter -ScriptDefinition $scriptText
    if ($formatted -cne $scriptText) {
      Set-Content -LiteralPath $_.FullName -Value $formatted -NoNewline -Encoding utf8NoBOM
    }
  }
```

These are engineering checks, not new approval, maturity, or live deployment gates.
