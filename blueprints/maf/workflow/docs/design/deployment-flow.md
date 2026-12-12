# Deployment architecture

This document describes deployment boundaries. [Setup](../setup.md) and
[operations](../operations.md) own local procedures. Infrastructure
limitations live in the [infrastructure guide](../../infra/README.md).

## Local Compose

The supported runnable topology is a single-host prototype. The browser uses
the loopback-bound UI. The UI calls the authenticated API; the API composes
the native MAF workflow and PostgreSQL business-state services. MAF file
checkpoints remain separate from PostgreSQL decisions, audit records, and
action ledger. API and database ports are not published.

```mermaid
flowchart LR
    Browser[Browser] -->|loopback| UI[React and MSAL]
    UI -->|bearer token and JSON| API[FastAPI]
    API --> Service[Workflow service]
    Service --> MAF[Native MAF local host]
    MAF --> Checkpoints[(Private file checkpoints)]
    Service --> DB[(PostgreSQL business state)]
    MAF --> DB
```

## Staged Azure components

The Bicep and azd definitions describe Foundry, PostgreSQL, monitoring,
identities, and optional registry and Container Apps resources. They are
staged infrastructure, not an end-to-end hosted application. Network paths,
identity bindings, database access, telemetry, and runtime behavior are not
established by these definitions.

A hosted workflow needs an integrated Agent A `WorkflowHost` adapter. It
must use Foundry's native Responses operations and hosted checkpoint/session
ownership; the API must not invent a separate runs protocol. The adapter
connects MAF workflow execution to Foundry's hosted runtime. Foundry owns
execution and checkpoint/session bytes. PostgreSQL owns business state,
caller/session binding, and effect idempotency. No hosted agent service or
verified recovery path is included.

```mermaid
flowchart LR
    Browser[Browser] -. not wired .-> UI[Optional Container App UI]
    UI -. not wired .-> API[Optional Container App API]
    API -. adapter not deployed .-> Agent[Future Foundry-hosted workflow]
    Agent -. checkpoint integration unverified .-> Foundry[Foundry]
    API -. identity and network not verified .-> DB[(Private PostgreSQL)]
    API -. export path not configured .-> Monitor[Azure Monitor]
```

The local prototype and staged Azure components are separate configurations.
Neither this design nor a local test establishes a live deployment,
production readiness, or deployment authorization.
