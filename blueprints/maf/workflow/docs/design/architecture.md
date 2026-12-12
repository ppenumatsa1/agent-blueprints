# Architecture

## Purpose and status

The runnable blueprint is a local React/MSAL client, FastAPI service, native
MAF workflow, PostgreSQL store, and private file-checkpoint store. The
synthetic application is explicit. Staged infrastructure and profile-specific
hosted integrations are separate from this local runtime.

## Components and state

```mermaid
flowchart LR
    User[Submitter or reviewer] --> UI[React and MSAL]
    UI -->|Bearer token and JSON| API[FastAPI]
    API --> Identity[Entra validation and case policy]
    API --> Service[Workflow service]
    Service --> MAF[Native MAF workflow]
    MAF --> Host[Local workflow host]
    Host --> Checkpoints[(Private file checkpoints)]
    Service --> Store[(PostgreSQL business state)]
    Host --> Store
    Store --> DB[Cases, decisions, audit, action ledger]
```

| Component | Responsibility |
| --- | --- |
| Browser | Acquire delegated tokens and call protected API routes |
| FastAPI | Validate identity, enforce application policy, and return safe errors |
| Workflow service | Coordinate case state, decisions, and workflow operations |
| MAF workflow and host | Execute native workflow and persist local continuation state |
| PostgreSQL | Store business records, decisions, audit, and action ledger |
| File checkpoints | Store private, single-host MAF continuation state |

PostgreSQL and MAF checkpoints are separate state stores. Their writes are not
one transaction. Recovery reconciles them under per-case locking.

The per-case PostgreSQL lock serializes host activity across checkpoint and
SQL transitions; it does not make the writes atomic. Consequential external
effects require service-specific authorization, downstream idempotency, and
authoritative reconciliation. Otherwise fail closed and use manual resolution.
An outbox only persists intent; it cannot deduplicate an external effect after
a lost acknowledgment.

For an interrupted start, the host reconciles the recorded pending request
with its persisted local checkpoint before resuming.

The action ledger protects database effects in the same PostgreSQL transaction;
it does not make remote effects exactly once.

## Request interaction

```mermaid
sequenceDiagram
    actor Owner
    actor Reviewer
    participant UI as React/MSAL
    participant API as FastAPI
    participant Service as Workflow service
    participant DB as PostgreSQL
    participant Host as Local MAF host

    Owner->>UI: Submit request
    UI->>API: Bearer token and idempotency key
    API->>API: Validate identity and submission policy
    API->>Service: Create case and start workflow
    Service->>DB: Persist case and audit
    Service->>Host: Start workflow
    Host-->>API: Pending decision
    Reviewer->>API: Submit authorized decision
    API->>Service: Validate and persist decision
    Service->>DB: Commit decision
    Service->>Host: Resume matching request
    Host->>DB: Apply approved action and ledger atomically
```

The server derives the actor from the validated token. It checks case access
and decision authority on every protected operation. Model output, client
fields, workflow history, and hosted workload identity do not grant human
authority. Tool handlers must reauthorize protected reads and effects.

## Hosting boundaries

Compose runs the local workflow on one host. Only the loopback UI port is
published; API and database ports are internal. See [setup](../setup.md) for
local configuration and [operations](../operations.md) for diagnostics.

The generic blueprint has no hosted workflow adapter. The Order Resolution
profile's hosted adapter is a separate application boundary: Foundry owns
hosted execution and checkpoint/session state; the API owns business state,
human authorization, and effects. See Profile overlays may add a hosted adapter; the generic blueprint does not
provide one. The [infrastructure guide](../../infra/README.md) describes
staged resources and their unverified connections. These references do not
select or authorize a deployment.

## Telemetry

The application records allowlisted operational signals. Local mode does not
export telemetry; Azure export is explicit. Payloads, credentials, prompts,
and identities are excluded. Export configuration and local tests do not prove
cloud ingestion. See [operations](../operations.md) for signal details.

## Acceptance ownership

The [PRD](prd.md) owns product scope and acceptance criteria. The
[specifications](specs.md) map requirements to implementation and checks. The
active plan selects current work; this architecture document does not add
execution steps or deployment gates.
