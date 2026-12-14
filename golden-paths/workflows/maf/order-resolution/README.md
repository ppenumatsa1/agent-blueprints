# Order Resolution Golden Path

This self-contained POC resolves synthetic orders with Microsoft Agent
Framework (MAF). It proposes policy-backed refunds or replacements, requests
approval when required, and records the outcome without executing real payments.

| Directory | Owns |
| --- | --- |
| `frontend/` | React SPA, Entra sign-in, case history and review |
| `backend/` | FastAPI workflow API, policy, approval, persistence, and telemetry |
| `hosted-agent/` | Foundry Responses runtime and native MAF workflow continuation |
| `business-service/` | Shared REST and MCP authorization and case-bound projections |
| `infra/`, `deployment/` | Azure definitions and operator procedures |
| `verification/` | Application contracts, tests, scenarios, and the ten-case evaluation |

## Run locally

Use Docker Compose, Python 3.12 for the API, Python 3.13 for the hosted runtime,
and Node.js 22 for the frontend. From this directory, set a disposable,
URL-safe `POSTGRES_PASSWORD` and the Entra variables required by
[`compose.yaml`](compose.yaml). Use only an authorized development identity and
register the SPA's local origin before attempting sign-in.

```text
docker compose build
docker compose run --rm api python -m app.order_resolution.migrations upgrade
docker compose up --wait
```

The SPA is available on the configured loopback port (default `8080`); an
unauthenticated request to a protected API must return `401`. This is the
local MAF lane; it is not a Foundry or native Toolbox test. The optional
[isolated synthetic launcher](docs/offline-synthetic-tests.md) does not require
Azure credentials.

## Verify changes

```text
npm ci
npm run lint
npm run format:check
npm test --workspace frontend
npm run build --workspace frontend
npm run check-csp --workspace frontend
```

[Development and debugging](docs/development.md#static-checks) describes the
pinned tools and their coverage in existing CI jobs. Run the
[POC evaluation](verification/evaluations/README.md) against an isolated
database, never the deployed POC. Factory contracts are separate from the
application build.

## Deploy the POC

Select operations and checks in an approved task plan. The
[deployment record](deployment/plan.md) retains past outcomes. Azure uses the hosted
Responses runtime and Entra; Business REST and MCP share one authorization
implementation. The API writer and Business reader use separate managed
identities and login roles in the same PostgreSQL database. Migrations and
synthetic seeding are explicit schema-owner operations; the Business reader
cannot write. Keep decision binding, idempotency, reconciliation, and
privacy-safe telemetry intact across revisions.

Follow the [Azure procedure](deployment/README.md) for approved existing-resource
updates. A local pass is not evidence of deployed identity, model quality, or
telemetry export. See [runtime and permissions](docs/order-resolution.md#decisions-and-recovery)
for roles, endpoint authentication and the two delegated consent hops.
For selected Foundry operations, use the `microsoft-foundry` Copilot skill if installed.
