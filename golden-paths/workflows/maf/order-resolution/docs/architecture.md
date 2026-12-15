# Order Resolution architecture

## Business problem and scope

The Order Resolution Golden Path turns a synthetic delivery or damage issue
into a policy-backed refund or replacement proposal. It can record a low-risk
action automatically, or wait for an authorized human to decide a higher-risk
case. Developers need to see the difference between a proposal, a recorded
decision, and a verified effect—even after an interrupted request or restart.
The effect is a synthetic database record, not a real refund or shipment.

This is the architectural map for the code and infrastructure in **this**
repository. It uses the logical, process, development, physical and scenario
views of the [comparative 4+1 architecture](https://github.com/ppenumatsa1/maf-monorepo/blob/main/agents/order-resolution/foundry-public/docs/design/architecture.md)
for organization only. The reference is not a runtime dependency or evidence
for this project. See the [business specification](business-specification.md)
for the supported issues, decisions and scope.

## 1. Logical view — who owns what

```mermaid
flowchart LR
    Human["Submitter or reviewer"] --> UI["Order Resolution Studio"]
    UI --> API["FastAPI: authentication and case authorization"]
    API --> Graph["Native MAF: triage → policy → resolution → HITL"]
    API --> Records[("Authoritative business records")]
    Graph --> Records
    Graph --> State[("Host-specific continuation state")]
    Graph -. "optional, case-bound read" .-> Tools["Order MCP or delegated Business Toolbox"]
    Tools --> Reads[("Synthetic order and payment projections")]
    API -->|"Authorized projections"| UI
```

| Boundary | Responsibility |
| --- | --- |
| Browser Studio | Gets delegated tokens via MSAL, submits commands, and presents authorized history, review controls, execution output and recorded progress. It is not an authority for decisions or effects. |
| API and case service | Admit callers, choose the host through configuration, enforce case and approval policy, validate bindings, and expose safe projections and errors. |
| Microsoft Agent Framework (MAF) | Executes native graph stages and request/response continuation. Deterministic application rules own the proposal. An optional tool stage may gather read-only context; neither a tool result nor model text grants approval or changes the action policy. |
| Business data and effects | PostgreSQL holds authoritative cases, decisions, audit and effect records. A verified database action and its ledger commit in one transaction; this does not establish exactly-once behavior for an external system. |
| Continuation and hosted transport | The selected host owns workflow restoration. A conversation, a checkpoint, an operation acknowledgment, and an approval are distinct facts. |

See [identity flow](identity-flow.md) for principals and consent,
[data and state](data-and-state.md) for authority and lifetimes, and
[observability](observability.md) for what is captured or exported.
Consequential external effects are outside the synthetic implementation.
An outbox records intent; it cannot establish whether a remote effect
actually happened after a lost acknowledgment. Without independently
verified downstream idempotency and reconciliation, use manual resolution.

## 2. Process view — local, hosted and approval

**Local.** Compose starts the API in local mode. The API executes the native
graph in-process and keeps private, per-case MAF file checkpoints on the API
volume. The host coordinates checkpoint and SQL transitions with a per-case
database lock; file and SQL writes are not atomic together. It reconciles
durable state on recovery, rather than trusting the last browser response.
The default local lane requires neither a Foundry agent nor hosted read tools.

**Hosted.** The API-side `ResponsesWorkflowHost` calls native Foundry
Conversations and Responses, not a custom run protocol. A separate hosted
container executes the graph. It calls the API's workload-authenticated
hosted-state routes for authoritative business reads/writes. Ordinary starts
use workload authentication. A configured delegated payment start uses the
authenticated submitter in a fresh synchronous Responses turn, while keeping
the case's separately bound correlation. Hosted reads use the configured,
independently authorized MCP or Toolbox path; they are not a local fallback.
The native hosting provider retains ordinary continuation state. In the
delegated lane, the host also publishes the case-bound approval checkpoint
through the API into PostgreSQL; it does not copy a browser conversation into
a new reviewer session.

**Human-in-the-loop (HITL).** The decision is bound to a current proposal,
action, destination and continuation; server policy checks who can submit it.
Local review restores the exact file checkpoint. Hosted review can use the
bound native Responses continuation or, in the checkpoint-backed delegated
lane, a fresh review turn that verifies reviewer authority before claiming and
restoring the exact persisted MAF checkpoint. Rejection has no action.
Approval alone is not completion; the authoritative effect and completion
records are checked separately. The [technical flow](technical-flow.md)
details dispatch, continuation, failure and read-projection behavior.

## 3. Development view — source ownership

Paths below are relative to the Golden Path root.

| Responsibility | Source |
| --- | --- |
| Authenticated browser and Order Resolution Studio | [`frontend/src/authenticated-app.tsx`](../frontend/src/authenticated-app.tsx), [`order-resolution.tsx`](../frontend/src/order-resolution.tsx), [`api.ts`](../frontend/src/api.ts), [`components/studio-shell.tsx`](../frontend/src/components/studio-shell.tsx) |
| API composition, identity and HTTP contracts | [`backend/app/composition.py`](../backend/app/composition.py), [`infrastructure/identity.py`](../backend/app/infrastructure/identity.py), [`api/routes/cases.py`](../backend/app/api/routes/cases.py), [`api/routes/studio.py`](../backend/app/api/routes/studio.py) |
| Case coordination, deterministic policy and native graph | [`backend/app/order_resolution/service.py`](../backend/app/order_resolution/service.py), [`approval_policy.py`](../backend/app/order_resolution/approval_policy.py), [`rules.py`](../backend/app/order_resolution/rules.py), [`workflow.py`](../backend/app/order_resolution/workflow.py) |
| Local checkpoints, durable business state and synthetic action | [`backend/app/order_resolution/host.py`](../backend/app/order_resolution/host.py), [`persistence.py`](../backend/app/order_resolution/persistence.py), [`durability.py`](../backend/app/order_resolution/durability.py), [`action.py`](../backend/app/order_resolution/action.py), [`backend/migrations`](../backend/migrations) |
| Hosted API adapter and callback boundary | [`hosted-agent/src/order_resolution_hosted/bridge.py`](../hosted-agent/src/order_resolution_hosted/bridge.py), [`client.py`](../hosted-agent/src/order_resolution_hosted/client.py), [`backend/app/api/routes/hosted_service.py`](../backend/app/api/routes/hosted_service.py), [`hosted_journal.py`](../backend/app/order_resolution/hosted_journal.py) |
| Hosted entry, graph composition and continuation | [`hosted-agent/main.py`](../hosted-agent/main.py), [`host.py`](../hosted-agent/src/order_resolution_hosted/host.py), [`application.py`](../hosted-agent/src/order_resolution_hosted/application.py), [`business.py`](../hosted-agent/src/order_resolution_hosted/business.py), [`checkpoint_store.py`](../hosted-agent/src/order_resolution_hosted/checkpoint_store.py) |
| Tool policy and separate Business read service | [`backend/app/order_resolution/order_mcp.py`](../backend/app/order_resolution/order_mcp.py), [`tool_policy.py`](../backend/app/order_resolution/tool_policy.py), [`order_resolution_hosted/tools.py`](../hosted-agent/src/order_resolution_hosted/tools.py), [`business-service/src/business_service`](../business-service/src/business_service) |

[`ApplicationComponents`](../backend/app/application.py) is the composition
seam, not a new workflow framework. The explicitly selected
[generic synthetic example](../backend/examples/synthetic_application.py)
demonstrates native MAF extensions; it is neither the Order Resolution graph
nor a fallback for a failed provider. See [technology stack](technology-stack.md)
for version sources and rationale, [technical specification](technical-specification.md)
for contracts, and [development](development.md) and
[engineering standards](engineering-standards.md) for changes and checks.

## 4. Physical view — where the processes run

```mermaid
flowchart TB
    subgraph Local["Local Compose — one host"]
        LB["Browser"] -->|"Loopback only"| LW["Nginx web"]
        LW -->|"Internal /api proxy"| LA["FastAPI + MAF local host"]
        LA --> LP[("PostgreSQL container")]
        LA --> LF[("Private checkpoint volume")]
    end
    subgraph Azure["Azure topology — deployment inputs required"]
        AB["Browser"] -->|"HTTPS"| AW["Web Container App"]
        AW -->|"HTTPS /api proxy"| AA["API Container App"]
        AA -->|"Native Conversations / Responses"| AH["Foundry hosted agent"]
        AH -->|"Authenticated hosted-state callbacks"| AA
        AH -. "configured model or Toolbox" .-> AT["Foundry project resources"]
        AT -. "delegated Business MCP" .-> AA
        AA -->|"Entra authentication and verified TLS"| AP[("PostgreSQL Flexible Server")]
        AA -. "scoped export" .-> AM["Application Insights / Log Analytics"]
        AH -. "scoped export" .-> AM
    end
```

| Surface | Declared or implemented topology | Evidence boundary |
| --- | --- | --- |
| [`compose.yaml`](../compose.yaml) | A loopback-only web port; the API and PostgreSQL remain on the Compose network. PostgreSQL and private checkpoints have separate volumes. | A local run or fixture is not evidence of Azure identities, network access, hosted recovery or model quality. |
| [`infra/main.bicep`](../infra/main.bicep) | Foundation declares public Foundry, Container Apps environment, ACR, Key Vault, managed identities, monitoring and PostgreSQL 17. `appDeployment` adds HTTPS-only API/web apps; Foundry publication and route selection are separate operations. | Source declarations are not proof of provisioning, ingress, effective RBAC, active images or an end-to-end clean bootstrap. |
| Configured Azure POC | Browser calls the web origin; Nginx proxies to API HTTPS ingress. FastAPI and the optional cohosted Business REST/MCP service enforce application authentication. Business uses a separate read-only database identity. PostgreSQL has public networking subject to configured firewall rules, Entra-only login and enforced TLS. This is not a private-network or production topology. | Tests and live observations apply only to their recorded component revisions and selected cases; see the [deployment record](../deployment/plan.md). |

Use the [deployment runbook](../deployment/README.md) for configuration and
authorization boundaries; the diagrams do not select or authorize any change.

## +1. Scenario view — decisions that exercise the architecture

| Scenario | Views exercised | Evidence to look for |
| --- | --- | --- |
| Low-risk automatic resolution | Rules, native graph, transactional store | Deterministic proposal, no approval required, one verified synthetic action. |
| Approval or rejection | Case policy, MAF pause/resume, effect ledger | A bound decision from an eligible actor; approval with one effect, rejection with zero. In shared mode, cross-user success does not prove separation is enforced. |
| Duplicate delivery or process restart | Host, checkpoint and durable records | Matching requests converge on one case/effect. An ambiguous hosted create is reconciled, not blindly replayed. |
| Missing, conflicting or invalid policy evidence | Deterministic rules and projections | Safe failure without a verified effect; no model substitution. |
| Protected summary or decision | Hosted adapter, independent checks, UI observations | A successful protected read or explicit denial at the actual boundary; no-call, upstream authentication failure, and unavailable tools are not a verified denial. |

The [local golden cases](../verification/scenarios/order-resolution/golden-cases.json)
define automatic, review, replay, recovery, evidence and authorization
scenarios. The [user flow](user-flow.md) explains how developers see those
states. The [verification guide](../verification/README.md) owns commands
and evidence rules. The deployment record retains scoped live approval,
rejection and payment authorization observations on recorded synthetic POC
revisions. It does not verify this documentation revision, all actors, other
deployment profiles or production readiness.
