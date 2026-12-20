# LangGraph Order Resolution: 4+1 architecture

## Scope and design constraints

The application explains and resolves synthetic order exceptions while
retaining a visible distinction between proposal, authorized decision and
verified effect. LangGraph is the workflow engine, not the identity provider
or business database. The [business specification](business-specification.md)
defines expected behavior; the [parity matrix](parity-matrix.md) records
acceptance boundaries rather than inherited MAF results.

This is the integration design. Component-owned source and checks establish
which parts are implemented. No deployment, identity, model or exported
telemetry result is implied by this document.

## 1. Logical view

| Component | Authority and responsibility |
| --- | --- |
| Studio | Obtain delegated credentials and display authorized cases, proposals, review controls, progress and outcomes. Client visibility does not grant authority. |
| FastAPI application | Validate identity; bind each request to its actor and case; authorize reads, submissions and explicit decisions; own synthetic effect records, bounded projections and actionable errors. |
| Native LangGraph workflow | Execute policy stages using `StateGraph`, durable checkpointing, native interrupt and resume. Model output may explain or request a bounded read, but cannot grant approval or prove execution. |
| Business service | Independently authorize case-bound, read-only order/payment projections. A read tool cannot approve a case or apply its synthetic action. |
| Business records | Persist cases, policy/proposal binding, decisions, audit and effect uniqueness. A checkpoint is not a business decision. |
| Checkpointer | Persist graph continuation separately from application records, scoped to the authorized case/thread. It is not a conversation transcript or effect ledger. |

The API is the business authority for case and decision bindings; the
Business service separately checks delegated access to protected projections.
The Foundry-hosted runtime holds workload authority for its internal callbacks,
not authority to impersonate a reviewer. Toolbox delegated reads and the
application claim must both be satisfied before a reviewed continuation.
See [identity flow](identity-flow.md) and [data and state](data-and-state.md).

```mermaid
flowchart LR
    Browser["Studio (MSAL)"] -->|"delegated API token"| API["FastAPI application"]
    API -->|"Responses start or resume"| Foundry["Foundry Responses"]
    Foundry --> Runtime["Hosted LangGraph StateGraph"]
    Runtime -->|"workload-authenticated callbacks"| API
    Runtime -->|"reviewer-delegated MCP read"| Toolbox["Foundry Toolbox"]
    Toolbox --> Business["Business REST and MCP"]
    API -->|"writer identity"| AppDB[("Application PostgreSQL records")]
    Business -->|"reader identity"| AppDB
    Runtime -->|"AsyncPostgresSaver"| CheckpointDB[("LangGraph checkpoint schema")]
```

The two PostgreSQL nodes denote separate schema ownership, not necessarily
separate servers. Toolbox provides delegated read access; it does not grant
the hosted runtime reviewer authority. The API independently authorizes
decision and effect callbacks.

## 2. Process view

1. A signed-in user submits a bounded issue with an idempotency key.
   The API derives identity from a validated token, authorizes the operation,
   and durably associates the request with its case.
2. The graph assesses current applicable synthetic policy evidence. Deterministic
   rules own the proposal and approval threshold. Optional protected reads
   use the current authorized actor, intended audience and case binding.
3. If review is required, the native graph interrupts before the effect.
   Studio renders that pending state; a chat affirmation is not a decision.
4. An explicit authorized decision is persisted against the current proposal.
   The runtime resumes the original graph continuation, not a fabricated
   local checkpoint or a newly created unrelated thread.
5. Rejection finishes without an effect. Approval permits execution, but
   completion is exposed only after checking authoritative effect state.

Native interrupt nodes may execute again on resume. Work before an interrupt
must therefore be side-effect free or independently idempotent. Persisted
business uniqueness and graph checkpoints solve different problems; neither
alone proves exactly-once external effects.

After an ambiguous write, reconcile authoritative state before any safe retry.
Interrupted decision/resume acknowledgment must recover the original decision
and produce no duplicate effect. A real payment or fulfillment system would
also require verified downstream idempotency, deadlines and reconciliation;
this synthetic reference does not establish those properties.

```mermaid
flowchart TD
    Submit["Owner submits with idempotency key"] --> Admit["API validates identity and admits case"]
    Admit --> Start["API starts Foundry Responses operation"]
    Start --> Triage["LangGraph: triage"]
    Triage --> Tool["LangGraph: tool_stage"]
    Tool --> Policy["LangGraph: policy"]
    Policy --> Resolve["LangGraph: resolution and durable proposal"]
    Resolve -->|policy failure| Failed["Record failure; end"]
    Resolve -->|proposal| Hitl["LangGraph: hitl"]
    Hitl -->|no review required| Effect["LangGraph: effect"]
    Hitl -->|review required| Pause["Native interrupt and PostgreSQL checkpoint"]
    Pause --> Decide["API validates pending/current proposal and records intent"]
    Decide --> Verify["Fresh delegated Toolbox verification"]
    Verify --> Claim["API claims decision and continuation"]
    Claim --> Resume["Resume original thread after checkpoint check"]
    Resume --> Effect
    Effect --> Done["Verify authoritative result and finish"]
    Effect -->|unknown result| Reconcile["Stop automatic takeover; reconcile authoritative state"]
```

In shared `app_users` mode an approved hosted decision additionally requires
`Order.Supervisor`; the application checks this before inserting the decision
intent. See [transaction and lock boundaries](data-and-state.md#transaction-and-lock-boundaries).

Automatic recovery is narrower than general restart: it claims only a
recorded, pre-effect reviewed continuation, under the case lock, and checks
the bound waiting checkpoint. Once an effect is started, the application
fences takeover; an unknown outcome requires authorized reconciliation.
See [runtime flow](technical-flow.md) for the phase and evidence limits.

## 3. Development view

All paths are relative to the copied Golden Path root.

| Boundary | Project-owned directory | Independent deliverable |
| --- | --- | --- |
| Workflow and hosting | `hosted-agent` | Native graph, pinned dependencies, checkpoint/resume and host tests |
| Application boundary | `backend` | FastAPI contracts, identity enforcement, case coordination, migrations and API tests |
| Business boundary | `business-service` | Scoped synthetic reads/effects and independent authorization tests |
| Browser | `frontend` | Studio, token acquisition, API client, lint/type/build and browser checks |
| Azure and identity declarations | `infra`, `deployment` | Public-network deployment inputs and explicit operator procedures |
| Verification and observability | `verification` | Versioned scenarios, evaluations, privacy checks and evidence commands |
| Composition | `compose.yaml`, `.env.example`, `.dockerignore` | Self-contained local build contexts and explicit configuration |

These are component contracts, not permission to import MAF packages.
The project-root npm workspace owns the frontend lock; Python packages own
their individual locks and verification commands.
The copied tree must run without a repository-root package workspace,
Factory modules, MAF source or another worktree.

```mermaid
flowchart LR
    UI["frontend: Studio and browser checks"] --> API["backend: API, persistence and migrations"]
    API --> Biz["business-service: protected REST and MCP"]
    API -. "Responses integration; separately deployed" .-> Runtime["hosted-agent: Responses host and native graph"]
    Runtime -. "internal callback contract" .-> API
    Verify["verification: API, hosted, browser, evaluation and telemetry fixtures"] --> UI
    Verify --> API
    Verify --> Biz
    Verify --> Runtime
    Deploy["infra and deployment: declarations and operator procedures"] -. separate selected operations .-> API
    Compose["compose.yaml: local api-only stack"] --> UI
    Compose --> API
```

Verification packages and deployment procedures are separate from runtime
authority; a test fixture does not grant a cloud identity or publish an agent.

## 4. Physical view

**Local development.** A loopback-only web endpoint serves Studio and proxies
API calls. The API and PostgreSQL communicate on the Compose network.
The default Compose topology is explicitly `api-only`; it does not run
the graph or create a checkpointer. Database persistence survives process
restarts. In the target runtime topology, native PostgreSQL checkpoints
and application records have distinct ownership even if they share a server.
There is no legacy file-checkpoint volume.
The API and database do not expose host ports by default. Local development
still requires server-validated identity for protected operations.

**Azure target, not a deployment claim.** The selected design uses public
HTTPS application endpoints with application-enforced authentication,
managed identities where supported, verified PostgreSQL TLS, and a separately
published Foundry-hosted LangGraph runtime. Publication, route configuration,
effective permissions and compatibility require their own revision-bound
evidence. Source integration neither provisions these resources nor selects
an alternative host after an error.

```mermaid
flowchart LR
    subgraph Local["Local Compose: explicit api-only lane"]
        LocalBrowser["Browser"] --> Web["web container: loopback port"]
        Web --> APIOnly["API container: WORKFLOW_HOST=api-only"]
        APIOnly --> LocalDB[("PostgreSQL 17 container")]
        APIOnly -. "no graph execution" .-> NoGraph["No hosted runtime or checkpointer"]
    end
    subgraph Target["Azure target topology: not deployment evidence"]
        User["Signed-in user"] -->|"HTTPS"| Studio["Studio Container App"]
        subgraph ApiApp["API Container App: cohosted FastAPI and Business REST/MCP"]
            Api["FastAPI API"]
            Business["Business REST/MCP"]
        end
        User -->|"delegated HTTPS"| Api
        Studio -->|"API request"| Api
        Api -->|"Responses transport"| Foundry["Foundry project and hosted agent"]
        Foundry --> Runtime["LangGraph runtime container"]
        Runtime -->|"internal callbacks"| Api
        Runtime -->|"delegated user read"| Toolbox["Toolbox custom MCP"]
        Toolbox --> Business
        Api -->|"writer identity and TLS"| Pg[("PostgreSQL Flexible Server")]
        Business -->|"reader identity and TLS"| Pg
        Runtime -->|"checkpoint saver and case lock"| Pg
    end
```

The local stack deliberately does not instantiate the hosted target. In the
target topology the API/business database and the runtime checkpoint schema
may share PostgreSQL infrastructure, but their identities and ownership stay
distinct.

Keep tokens out of graph state, checkpoints, browser storage beyond the
identity library's selected policy, telemetry and audit projections. Model
and tool credentials must not flow to unintended audiences. Public ingress
does not authorize a protected request.

## +1. Scenario view

This acceptance-oriented view states required observations, not results from
the MAF reference or from the integration candidate.

| Scenario | Architectural boundary exercised | Required observation |
| --- | --- | --- |
| Low-value late order | Rules, graph and effect ledger | USD 7.90 synthetic refund, no review, one effect |
| High-value late order | Native interrupt, decision API and resume | Pending before review, authorized approval, one USD 18.50 effect |
| Damaged order rejected | Review and effect boundary | Recorded rejection, no replacement effect |
| Same-key duplicate | Admission, durable identity and effect uniqueness | Original case returned or reconciled; changed payload conflicts |
| Decision committed, acknowledgment lost | Checkpointer, decision ledger and recovery | Original decision recovered, one effect, no duplicated terminal event |
| Invalid evidence or unauthorized caller | Rules and independently protected boundaries | Explicit denial/failure with no protected disclosure or effect |

The parity matrix keeps acceptance IDs distinct from evaluation IDs.
Evidence must name source, environment and actual boundary exercised;
passing a local fixture does not establish a deployed Foundry continuation.
