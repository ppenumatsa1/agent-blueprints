# Offline synthetic test commands

These are commands for existing project tests and fixtures, not a new
acceptance gate or a deployable offline agent. They use synthetic inputs and
local or mocked boundaries. They do not prove live Entra, Foundry, Toolbox,
Azure PostgreSQL, model quality, or exported telemetry.

The backend and hosted process-recovery suites need a disposable local
PostgreSQL 17 service. Start it using an operator-owned local environment;
the test commands below must not target a shared or production database.
Installing packages may need a package registry. Once installed, the selected
tests do not call Azure or Foundry.

## Backend API and PostgreSQL fixtures

From the project root in PowerShell, with PostgreSQL 17 already available and
the database created for this run:

```powershell
uv sync --locked --project backend
$env:PYTHONPATH = "$PWD\backend;$PWD\business-service\src"
$env:LANGGRAPH_TEST_DATABASE_URL = '<isolated PostgreSQL 17 DSN>'
uv run --no-sync --project backend python -m unittest discover -s verification/tests/backend -v
```

The suite exercises the FastAPI contract against synthetic signed fixtures
and PostgreSQL-backed application behavior. It does not perform live Entra
validation or cloud authorization. The standalone
[hosted compatibility probe](../verification/tests/hosted/README.md) explains
its separate disposable database and versioned runtime requirements.

## Studio and tooling fixtures

After the root npm workspace dependencies are installed:

```powershell
npm test --workspace frontend
npm run lint
npm run format:check
npm run build --workspace frontend
npm run check-csp --workspace frontend
```

The project CI also runs synthetic evaluation/telemetry tooling, isolated
Playwright fixtures and infrastructure compilation without Azure deployment.
See the exact [CI job commands](../../../../../.github/workflows/ci.yml) and
[development guide](development.md); do not infer a live model, browser
identity, or exported telemetry result from a local fixture.

There is no separately supported operator-triggered, offline native-approval
container equivalent to the MAF manual-test harness. Do not run MAF's
offline launcher or add a runtime switch to simulate that capability.
The [Studio manual checks](../verification/manual-testing.md) are live
operator scenarios and require their own authorized environment; they are
not offline tests or evidence until executed.
