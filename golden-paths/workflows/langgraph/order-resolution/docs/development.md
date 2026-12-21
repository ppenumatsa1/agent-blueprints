# LangGraph development and verification

Use the project root and a disposable synthetic environment. This guide
describes commands and scope, not results. The
[README](../README.md) contains the explicit `api-only` Compose quickstart;
it does not execute the graph. Use separate environments for backend Python
3.12 and hosted-runtime Python 3.13. Never put credentials, real customer
data, private logs, or generated `.env` files in Git.

## Local checks

The [CI workflow](../../../../../.github/workflows/ci.yml) is the authoritative
source for the complete job setup, fixtures and commands. The following
PowerShell examples assume the selected packages and prerequisites are already
installed and run from the project root:

See [engineering practices](engineering-standards.md) for the applicable
project conventions and [offline synthetic tests](offline-synthetic-tests.md)
for executable local fixture commands.

```powershell
uv sync --locked --project backend
$env:PYTHONPATH = "$PWD\backend;$PWD\business-service\src"
$env:LANGGRAPH_TEST_DATABASE_URL = '<isolated PostgreSQL 17 DSN>'
uv run --no-sync --project backend python -m unittest discover -s verification/tests/backend -v
```

The backend tests require an isolated PostgreSQL 17 database and create
per-run test state. Use an operator-owned disposable database, not a shared
or production database. The hosted recovery tests additionally require the
separate locked runtime environment, the backend fixture interpreter, and
`PROBE_DATABASE_URL`; see [runtime flow](technical-flow.md) and CI for
`LANGGRAPH_API_FIXTURE_ROOT` and `LANGGRAPH_API_PYTHON`. They seed delegated
authority and do not test live OBO or Toolbox.

```powershell
npm ci --no-audit --no-fund
npm run lint
npm run format:check
npm test --workspace frontend
npm run build --workspace frontend
npm run check-csp --workspace frontend
```

Browser fixture jobs run in an independent project copy with Playwright and
synthetic data. They are distinct from the explicitly authorized live checks
in [manual testing](../verification/manual-testing.md). Rule checks through
Studio's isolated test route are not a hosted graph run, human approval, or
proof of an effect.

## CI coverage and evidence

| Job | Scope and limitation |
| --- | --- |
| `langgraph-infrastructure` | Offline Bicep compilation and provisioning-script fixtures; no Azure deployment. |
| `langgraph-evidence-tools` | Synthetic evaluation and telemetry tooling; not a model-quality or exported-telemetry pass. |
| `langgraph-backend` | API contracts and isolated PostgreSQL tests; not live Entra or Foundry. |
| `langgraph-hosted` | Native runtime, privacy and process-recovery fixtures plus image build; no live Toolbox or cloud ingress. |
| `langgraph-business` | Independent-copy Business tests and Ruff; no live delegated token. |
| `langgraph-frontend`, `langgraph-browser` | Studio static, unit and isolated browser checks; no live sign-in. |
| `langgraph-compose` | Independent-copy API-only build, migration and smoke; no graph execution. |

Report the exact revision, environment, commands and results separately for
functional tests, protected boundaries, evaluation, security and telemetry.
Use `unverified` where no relevant evidence exists. CI definitions are not
proof a job passed for the current revision; the
[parity matrix](parity-matrix.md) records scenario-specific disposition.

## Build provenance

Review the [API](../backend/Dockerfile) and
[hosted](../hosted-agent/Dockerfile) build inputs and locks for the selected
revision. Dependency hashes and a digest-pinned base are useful input
controls, not proof of source-to-image binding or what is running. This
project does not include the MAF optional build-attestation preflight; do not
invoke it as if it verified these images. If stronger provenance is selected,
obtain independently governed source-to-image and provider observations
before asserting it. A local image build does not authorize deployment.
See [build and source provenance](build-attestations.md) for evidence
categories and their limits.
