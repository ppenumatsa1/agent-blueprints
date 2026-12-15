# Order Resolution Golden Path

This self-contained [Agent Blueprints](../../../../README.md) Golden Path
uses Microsoft Agent Framework (MAF) to resolve synthetic order cases. The
application proposes a policy-backed refund or replacement, pauses for
authorized review when required, and records the decision and synthetic
effect. It never issues real payments or shipments.

## Architecture

```mermaid
flowchart LR
    User["Submitter or reviewer"] --> SPA["React SPA with MSAL"]
    SPA -->|Entra user token| API["FastAPI: case policy and state"]
    API -->|Local lane| Local["Native MAF workflow"]
    Local --> Files["Private local checkpoints"]
    API -->|Azure workload start or delegated OBO| Hosted["Foundry Responses: hosted MAF"]
    Hosted -->|App-only hosted-state call| API
    Hosted -->|Selected native Toolbox call| Business["Business REST and MCP: case-bound reads and review"]
    API -->|Workflow writer| DB["PostgreSQL: cases, decisions, audit, effects and hosted checkpoints"]
    Business -->|Separate read-only login| DB
```

The local path runs in Compose; the Azure path adds Foundry-hosted execution
and native Toolbox. The hosted agent has no database credentials. Conversation
history, checkpoints, business records, audit, and approval are distinct even
when records share a physical database. The component links below describe
the current boundaries.

| Component | Owner and references |
| --- | --- |
| [`frontend/`](frontend/) | React/MSAL sign-in, case history and review; see [development](docs/development.md). |
| [`backend/`](backend/) | FastAPI admission, policy, approvals, persistence, and telemetry; see [architecture and extensions](docs/architecture.md) and [database migrations](backend/migrations/). |
| [`hosted-agent/`](hosted-agent/) | Foundry Responses workflow execution and native continuation; see [decisions and recovery](docs/order-resolution.md#decisions-and-recovery). |
| [`business-service/`](business-service/) | Shared Business REST/MCP authorization and case-bound order and payment projections; see the [service contract](business-service/README.md). |
| [`infra/`](infra/) and [`deployment/`](deployment/) | [Azure infrastructure definitions](infra/README.md) and [operator procedures](deployment/README.md). |
| [`verification/`](verification/) | Project tests, contracts, regression scenarios, telemetry queries, and evaluations. |

## Business workflow and identity

```mermaid
flowchart TD
    Intake["Authenticate submitter and bind the case to the order"] --> Policy["Evaluate deterministic business policy"]
    Policy --> Review{"Authorized review required?"}
    Review -->|No| Apply["Apply the synthetic effect idempotently"]
    Review -->|Yes| Pause["Pause at a native checkpoint"]
    Pause --> Decision{"Validate the reviewer and bound decision"}
    Decision -->|Approve| Resume["Continue the bound workflow"]
    Resume --> Apply
    Decision -->|Reject| Reject["Record rejection with no effect"]
    Apply --> Result["Record the outcome and audit trail"]
    Reject --> Result
```

A model or read tool can inform the request, not authorize a decision. The API
validates the Entra user and enforces case policy.

### Delegated identity and OBO

Payment-summary starts and checkpoint-backed review use the actor's delegated
**on-behalf-of (OBO)** authority. This sequence shows the two logical grant
boundaries, not the provider's internal token handling:

```mermaid
sequenceDiagram
    participant SPA as Signed-in SPA
    participant API as FastAPI
    participant Entra as Microsoft Entra ID
    participant Foundry as Foundry Blueprint
    participant Toolbox as Native Toolbox connection
    participant Business as Business API
    SPA->>API: Send API-audience user access token
    API->>Entra: Request OBO exchange for the Blueprint scope
    Entra-->>API: Blueprint-audience user access token
    API->>Foundry: Send Blueprint token for payment-summary start or review
    Foundry->>Toolbox: Invoke the selected delegated tool
    Toolbox->>Entra: Use separate delegated grant for the Business scope
    Entra-->>Toolbox: Business-audience user access token
    Toolbox->>Business: Send Business token and case-bound request
    Note over API,Business: No access token reuse across audiences
```

Consent for one hop is not consent for the other. Ordinary and order-summary
starts use workload identity, and the hosted app-only callback is separate
from both delegated hops. Business REST and MCP independently enforce the
case-bound permission.

| What you need | Where to look |
| --- | --- |
| Business rules and acceptance | The [executable acceptance contract](verification/scenarios/order-resolution/acceptance-contract.json) defines synthetic inputs, policy and invariants; [golden cases](verification/scenarios/order-resolution/golden-cases.json) define expected business and technical outcomes. The [cross-framework specification](docs/order-resolution-specification-proposal.md) is a proposal, not current implementation or authorization. |
| Actors and authorization | [Permissioned actors and projections](docs/order-resolution.md#permissioned-read-tool-increment), [approval modes and consent hops](docs/order-resolution.md#decisions-and-recovery), and the [Azure identity matrix](docs/azure-foundry/application-security.md#identity-and-authorization-matrix). An authorized same-user or cross-user decision does not establish independent oversight. |
| Technical design and stack | [Architecture and extensions](docs/architecture.md), the [current runtime and permissions](docs/order-resolution.md), and [development and static checks](docs/development.md#static-checks). The earlier [PRD](docs/design/prd.md), [technical specifications](docs/design/specs.md), [user flows](docs/design/userflow.md), and [stack design](docs/design/techstack.md) supply design history, not current commands or evidence. |
| Data and recovery | [Database migrations](backend/migrations/), [checkpoint-backed recovery](docs/order-resolution.md#decisions-and-recovery), and [recovery test boundaries](docs/testing.md). Reconcile an ambiguous outcome against authoritative state before any safe, authorized retry. |

## Run locally

Start with [local setup and Compose](docs/setup.md#local-compose-startup)
or [direct development and debugging](docs/development.md). The API and
Business service target Python 3.12, the hosted runtime Python 3.13, and
the frontend Node.js 22. Use only authorized development identities and
synthetic data. The [offline synthetic launcher](docs/offline-synthetic-tests.md)
needs no Azure credentials, but it is not a browser, Foundry, or native
Toolbox acceptance test.

## Verify changes

- **Engineering and tests:** See [Factory engineering
  standards](../../../../factory/standards/engineering-standards.md),
  [static and build checks](docs/development.md#static-checks),
  [testing and evidence](docs/testing.md), and the
  [application security boundary](docs/azure-foundry/application-security.md).
  Factory contract checks are separate from the project build.
- **Evaluation:** Use the [ten-case
  dataset](verification/evaluations/golden-cases-v1.jsonl) and
  [rubrics and runner](verification/evaluations/README.md) in an isolated
  database. Deterministic business and technical results, real model quality,
  and deployment acceptance are separate observations.
- **Observability:** See [signals and troubleshooting](docs/operations.md),
  the [event schema](verification/contracts/telemetry-event.schema.json),
  and the [transaction query](verification/queries/workflow-transaction.kql).
  Local correlation does not establish Azure export.

## Deploy the POC

Use the [contributor instructions](../../../../AGENTS.md), the selected
[POC](../../../../factory/maturity/poc.yaml) or
[Prototype](../../../../factory/maturity/prototype.yaml) policy, and the
approved task plan to establish scope. The [Azure operator
guide](deployment/README.md) owns the procedures for isolated foundations,
existing resources, and delegated Toolbox updates. Use the
[deployment skill](../../../../.github/skills/azure-poc-deploy/SKILL.md)
and, for selected Foundry operations, the `microsoft-foundry` skill if
installed. The [historical deployment plan and
record](deployment/plan.md) and [Factory change
history](../../../../factory/docs/issues-fixes-changes.md) retain past
evidence, not current authorization. Consult the [Azure evidence
guide](docs/azure-foundry/readiness.md#azure-evidence) for verification limits.

### POC disposition proposal

Propose using the isolated native **ORS-005 crash fixture** as POC recovery
evidence. The later successful hosted stop **before review** is supplemental
live evidence; neither it nor concurrent submission reconciliation verifies
the exact live interruption **after decision commit but before native
acknowledgment**. Propose deferring that exact live case to Prototype,
pending owner approval. It remains **unverified**; this is not a POC lock,
pass, waiver, or authorization to interrupt a live environment.
See the [tracker and evidence limits](../../../../factory/docs/master-checklist.md#current-work).
No POC observation establishes production or real-payment readiness.
