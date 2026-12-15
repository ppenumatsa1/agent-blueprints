# Order Resolution Golden Path

Order Resolution is the [Software Factory's](../../../../README.md) runnable
Microsoft Agent Framework (MAF) reference application. A signed-in user
submits a synthetic order case. The workflow proposes a refund or replacement
under deterministic business policy, pauses for authorized human review when
required, and records the decision and effect. It never moves money or ships
goods.

The React SPA calls FastAPI, which owns authentication, case policy, and
business state. The local lane runs native MAF from the API. The Azure lane
uses a Foundry hosted workflow and case-bound Business REST/MCP tools.
PostgreSQL stores durable application state; the hosted agent calls the API
for hosted state rather than connecting directly to the database. See the
[4+1 architecture](docs/architecture.md) for both topologies and their trust
boundaries.

## Start here

| I want to… | Read |
| --- | --- |
| Understand what users do and what success means | [Business specification](docs/business-specification.md) · [User flow](docs/user-flow.md) |
| Perform owner-led acceptance in the browser | [Manual browser acceptance guide](verification/manual-testing.md). The owner performs the selected checks in the authorized environment. |
| Understand the runtime or change an integration | [Technical specification and API reference](docs/technical-specification.md) · [Technical flow](docs/technical-flow.md) |
| Locate code, components, and exact versions | [Architecture and component map](docs/architecture.md) · [Technology stack](docs/technology-stack.md) |
| Run, debug or contribute | [Local development](docs/development.md) · [Project engineering practices](docs/engineering-standards.md) |
| Trace authorization or recovery | [Identity flow](docs/identity-flow.md) · [Data and state](docs/data-and-state.md) |
| Verify a change or understand what the evidence proves | [Verification and evaluations](verification/README.md) |
| Provision or update Azure | [Deployment flow](deployment/deployment-flow.md) · [Operator procedures](deployment/README.md) |
| Operate or troubleshoot | [Operations](deployment/operations.md) · [Observability](docs/observability.md) |
| Look up previous decisions or deployments | [Change history](../../../../factory/docs/issues-fixes-changes.md) · [Historical deployment record](deployment/plan.md) |

For signed-in local development, use Docker Compose and valid development
Entra configuration. To try the fixed native approval example without
Entra, Azure or a model, use Python 3.12 and Docker with the
[offline synthetic launcher](docs/offline-synthetic-tests.md).

## Scope and evidence

This Golden Path builds and runs without Factory code at runtime. Follow the
[contributor workflow](../../../../AGENTS.md) and the selected
[maturity policy](../../../../factory/maturity/README.md) when changing or
operating it. Local runs use synthetic data; they don't prove live identity,
model quality, or Azure telemetry export. The [verification index](verification/README.md)
distinguishes these and records the unverified live ORS-005 interruption
and ORS-004 sequential pre-completion replay.
The [Factory tracker](../../../../factory/docs/master-checklist.md) records the
accepted POC evidence limits, including the incomplete clean-environment
bootstrap.
