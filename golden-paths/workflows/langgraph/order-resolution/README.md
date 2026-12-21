# LangGraph Order Resolution

This independently packaged Golden Path implements the synthetic Order
Resolution journey with native LangGraph execution. It is a sibling of the
accepted MAF reference, not a second MAF host or a shared Factory runtime.
Refunds, replacements, orders and payment projections are synthetic.

**Implemented and deployed POC candidate, not owner-accepted.** The dedicated
Azure API/Business, Studio and Foundry hosted runtime have recorded deployment
and live scenario evidence. A fresh ORS-009 API decision returned 403 with a
durable authorization-denial audit; the exact role or scope cause was not
captured. The [single acceptance table](docs/parity-matrix.md#acceptance-tracker)
distinguishes current observations, historical results, unverified outcomes
and Prototype deferrals. MAF acceptance and its environment do not transfer
to this Golden Path.

## Entry points

| Need | Reference |
| --- | --- |
| Business outcomes, personas, policy and acceptance | [Business specification](docs/business-specification.md) |
| Components, state boundaries and topology | [4+1 architecture](docs/architecture.md) |
| Develop and run scoped local checks | [Development](docs/development.md), [verification](verification/README.md) |
| Apply project safeguards without duplicating Factory policy | [Engineering standards](docs/engineering-standards.md) |
| Select credential-free synthetic checks | [Offline synthetic tests](docs/offline-synthetic-tests.md) |
| Interpret build inputs, image digests and provenance limits | [Build attestations](docs/build-attestations.md) |
| Inspect public routes and hosted bindings | [FastAPI technical specification](docs/technical-specification.md) |
| Compare the two implementations without inheriting evidence | [Parity matrix](docs/parity-matrix.md) |
| Review Studio journeys and acceptance | [User flow](docs/user-flow.md), [manual testing](verification/manual-testing.md) |
| Review Azure declarations, operations and identity boundaries | [Foundation](infra/README.md), [deployment](deployment/README.md), [operations](deployment/operations.md), [identity flow](docs/identity-flow.md) |
| Understand evaluation and telemetry evidence | [Synthetic evaluation](verification/evaluations/README.md), [observability](docs/observability.md) |
| Locate maturity and contributor safeguards | [Contributor workflow](../../../../AGENTS.md), [POC policy](../../../../factory/maturity/poc.yaml) |

## Standalone boundary

Copy this entire `order-resolution` directory, not the Factory or the MAF
project. Backend, Business service, frontend, runtime, configuration and
verification dependencies must resolve within that copy or through pinned
third-party packages. No runtime import, Docker build context, workspace
dependency or symlink may require a sibling Golden Path or Factory code.
Factory documentation links are contributor references, not runtime inputs.

The supported targets are Python 3.12 for API/Business tooling, Python 3.13
for the hosted Linux build and CI, Node.js 22 for Studio and PostgreSQL 17
for durable state. The hosted manifest also permits Python 3.12; its local
and Linux locks are separate. [Package manifests and locks](docs/technology-stack.md)
own exact versions. Native LangGraph
checkpoints are separate from business cases, approvals, audit and effects;
neither the browser nor model output is authoritative for these records.

## Local configuration

The local Compose lane deliberately selects `WORKFLOW_HOST=api-only`: it
starts Studio and the authenticated API without accepting workflow execution.
It is not an authentication bypass, a native graph fixture, or Azure evidence.
Copy `.env.example` to `.env`, replace every placeholder, and generate a
local URL-safe database password. Never commit the resulting file.

```powershell
Copy-Item .env.example .env
docker compose config --quiet
docker compose build
docker compose run --rm api python -m app.order_resolution.migrations upgrade
docker compose up --wait
```

The smoke verifies web, API health and protected-route denial; it does not
exercise graph execution or a signed-in workflow. The web port binds only to
loopback; PostgreSQL and API ports remain on the internal Compose network.
Local plaintext database transport is limited to that development network;
it does not configure or permit plaintext Azure database connections.

## Verification and evidence

CI owns distinct `langgraph-*` jobs and retains the existing `maf-*` checks.
The Compose job verifies configuration, images, migrations and API-only
smoke. It does not verify native graph execution.
The `langgraph-hosted` job separately builds the locked runtime image and
exercises native graph, privacy and PostgreSQL-backed process recovery
fixtures. Delegation is synthetic; it does not prove a live Foundry, Toolbox,
identity, network or telemetry export path.
The frontend checks use this project's root npm workspace and lockfile.
Run the package-owned checks using their checked-in source and locks.
Independent-copy packaging and Compose checks must not reach back into MAF
or Factory. Do not replace missing tests with a successful empty discovery.

Record source revision and environment with separate results for functional
tests, protected-boundary checks, agent evaluations and exported telemetry.
Use `passed`, `failed`, `blocked` or `unverified`; fixtures do not prove live
identity, Foundry compatibility, model quality or Azure telemetry delivery.
See the parity matrix for scenario-specific acceptance and remaining evidence.

## Authorized integration scope

This project owns its implementation, packaging, documentation, CI and
evidence independently of MAF. The current documentation alignment does not
authorize Azure writes, identity changes, live submissions or merge.
Deployment and live checks require their separately scoped operator
authorization. Use the [release runbook](deployment/applications.md) for
procedures and the acceptance table for actual outcomes; declarations and
historical passes are not current release evidence. Preserve the locked MAF
and Knowledge Agent paths.
