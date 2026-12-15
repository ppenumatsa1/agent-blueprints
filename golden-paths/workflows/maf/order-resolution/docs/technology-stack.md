# Order Resolution technology stack

These are checked-in choices, not an inventory of a running deployment.
`==` pins direct package versions; a lock records resolved dependencies.
`requires-python` expresses the supported interpreter range, while an image
tag or CI selector chooses a runtime family, not a patch release or digest.

## Runtime choices and rationale

| Layer | Declared version or range | Why it is used |
| --- | --- | --- |
| API Python and server | Python `>=3.12,<3.13`; image `python:3.12-slim`; FastAPI `0.162.7`, Uvicorn `0.54.0` | Typed ASGI transport and request validation around the application service. Pydantic `2.14.3` is a resolved backend dependency, not a direct backend pin. |
| Native workflow | `agent-framework-core==1.26.0` in API and hosted manifests | One native MAF graph and checkpoint protocol across profiles; the host selects storage and transport rather than introducing a second orchestrator. |
| Hosted Python and SDK | Python `>=3.12,<3.14`; image `python:3.13-slim`, independent CI on 3.13. MAF Foundry `1.16.2`, Foundry Hosting `1.0.0b261112`, Azure AI Projects `2.11.0`, AgentServer Core `2.3.1b1` and Responses `2.4.0` | Separate container for native Foundry Responses and MAF continuation. Pre-release pins are deliberate dependencies, not GA or compatibility claims. |
| Business REST/MCP | Python `>=3.12,<3.13`; Starlette `1.10.0`, FastMCP Slim server `4.2.6`, MCP `2.3.0`, and Pydantic `2.14.3` | One read projection and authorization policy behind REST and MCP. API packaging can mount the Business source; it is not a second mandatory Compose process. |
| Identity and transport | `azure-identity==1.27.0`, backend `msal==1.39.0`, `PyJWT[crypto]==2.15.1`; browser `@azure/msal-browser` `5.29.1` and `@azure/msal-react` `5.8.2` | Delegated browser access, server-side token validation and OBO, and scoped workload access. These are different authorities; see [identity flow](identity-flow.md). |
| Persistence and migrations | Compose `postgres:17-alpine`; Azure Bicep declares PostgreSQL major `17`; `psycopg[binary]==3.3.9`, Alembic `1.16.5`, SQLAlchemy `2.1.8` | Shared relational transactions and uniqueness for durable business state and the action ledger. Local MAF checkpoints use files; hosted state differs. Migration is an operator step, not application startup. See [data and state](data-and-state.md). |
| Browser and proxy | React and React DOM `19.3.1`, Vite `8.3.8`, TypeScript `7.0.2`, Zod `4.6.6`; build image `node:22-bookworm-slim`, runtime `nginxinc/nginx-unprivileged:alpine` | Typed Studio and defensive response decoding; the unprivileged Nginx runtime serves static assets and an origin-relative API proxy. Node 22 is the build/CI line, not a minimum in the workspace manifest. |
| Protocol projection | `@ag-ui/client` `1.0.4`, RxJS `7.8.1` | A read-only observer for supported durable event projections. Browser observation does not drive a MAF run. The optional application-owned context adapters are not enabled by the Order Resolution profile. |
| Telemetry | API and hosted pin OpenTelemetry API and SDK `1.45.2` and Azure Monitor exporter `1.0.0b59`; Business declares OpenTelemetry API `>=1.45.2,<1.45.4` | Allowlisted operational signals and explicit export configuration, separate from the business timeline. See [observability](observability.md) for privacy and evidence limits. |
| Azure composition | Bicep modules through `azure.yaml`; selected native `azure.ai.toolbox` service. Bicep model defaults are `gpt-4.1-mini`, model version `2025-04-14`, SKU `GlobalStandard` | Declarative foundation and reviewed per-environment bindings. The model defaults are resource parameters, not an SDK pin or proof of the live model. The graph's deterministic policy does not depend on model judgment. |

## Dependency and build sources

- API: [`backend/pyproject.toml`](../backend/pyproject.toml) and
  [`backend/uv.lock`](../backend/uv.lock). The
  [API Dockerfile](../backend/Dockerfile) exports the locked runtime graph,
  installs by hash, and verifies the MAF artifact via the
  [core wheel digest](../backend/agent-framework-core.sha256) and
  [supply-chain verifier](../verification/verify_framework_supply_chain.py).
  `uv` `0.9.26` is a build/tooling pin, not a runtime dependency.
- Hosted runtime: [`hosted-agent/pyproject.toml`](../hosted-agent/pyproject.toml)
  and [`uv.lock`](../hosted-agent/uv.lock) describe source dependencies.
  The [hosted Dockerfile](../hosted-agent/Dockerfile) installs the hash-pinned
  [`requirements.txt`](../hosted-agent/requirements.txt) with pip. The
  `setuptools>=80` build requirement is a minimum, not a resolved version.
- Business package: [`business-service/pyproject.toml`](../business-service/pyproject.toml)
  and [`uv.lock`](../business-service/uv.lock) support its independent
  development and checks; cohosting uses the API image dependency graph.
- Studio: [`frontend/package.json`](../frontend/package.json) holds frontend
  direct pins; the [`package-lock.json`](../package-lock.json) workspace lock
  is consumed by `npm ci`. The [workspace manifest](../package.json) pins a
  separate TypeScript `6.0.3` for lint tooling; the frontend's compiler owns
  the frontend type check.
- Developer checks: [Python dev requirements](../requirements-dev.txt) pin
  Ruff `0.14.13` and mypy `1.19.1`. The frontend manifest pins Vitest
  `5.1.0`, Playwright `1.65.1`, jsdom `31.0.1` and axe-core `4.14.0`.
  See [development](development.md), [engineering standards](engineering-standards.md)
  and the [verification guide](../verification/README.md) for their roles.

The [architecture](architecture.md) maps these choices to processes.
Use the [deployment runbook](../deployment/README.md) and
[build attestations](build-attestations.md) to establish image or revision
provenance. Source pins, image tags and declared Azure API versions do not
establish the active container digests, managed service patch levels, or
current Foundry/Toolbox routes.
