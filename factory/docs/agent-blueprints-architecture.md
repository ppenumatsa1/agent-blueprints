# Factory and Golden Path architecture

## The build-time boundary

The Factory packages guidance, compatibility claims and their limits, and
shared verification formats and tooling. It is not a generator, orchestration
service, runtime library, or control plane. A Golden Path builds and runs from
its own project root using its own dependencies and configuration. An adopting
project owns its source, policy, infrastructure, tests, evidence, and
operations. Shared guidance and contract formats are delivery inputs, not
application dependencies.

The [delivery lifecycle](delivery-lifecycle.md) links business requirements to
acceptance, design, implementation, results, and owner decisions. The proposed
Specification Studio handoff is a document interface; the standalone MAF
path, Factory verification tools, and repository CI are implemented without
that integration. The [catalog](blueprint-catalog.md) distinguishes the
available path from planned combinations.

```mermaid
flowchart LR
    Spec["Specifications and acceptance cases"] --> Plan["Approved task plan"]
    subgraph Factory["Software Factory"]
        Catalog["Blueprint catalog"]
        Rules["Instructions, standards, maturity policies and skills"]
        Verify["Contracts and verification tooling"]
        CI["Repository CI and security workflows"]
    end
    subgraph Project["Independent Golden Path"]
        App["Application and native runtime"]
        Checks["Tests and evaluations"]
        Deploy["Deployment and operations"]
    end
    Catalog -->|reference selection| Plan
    Rules -->|scope and safeguards| Plan
    Plan -->|selected work| Project
    App --> Checks
    App --> Deploy
    Verify -.->|applicable formats and checks| Checks
    CI -.->|runs configured checks| Checks
    Checks --> Evidence["Results, evidence and owner decisions"]
    Deploy --> Evidence
    Evidence --> History["Tracker and dated history"]
```

The arrows across the Factory boundary represent selection, guidance, or
verification, not application runtime dependencies.

## Which source owns which decision?

| Source | Owns | Does not do |
| --- | --- | --- |
| [Contributor instructions](../../AGENTS.md) and [engineering standards](../standards/engineering-standards.md) | Universal behavior, security, and authorization safeguards | Select project operations or grant approval |
| Selected [POC](../maturity/poc.yaml) or [Prototype](../maturity/prototype.yaml) policy | Maturity-specific flows, requirements, applicability, and gates | Import another maturity's controls merely because they are documented elsewhere |
| Active task plan | Scope, non-goals, selected operations and dependencies, cases, checks, and evidence; records authorization boundaries | Authorize work, waive safeguards, or inherit release status from a previous run |
| Selected skill | Conditional procedures and implementation prerequisites for selected operations, e.g. [Azure POC operations](../../.github/skills/azure-poc-deploy/SKILL.md) | Add maturity gates, select a project, or expand the plan |
| Golden Path | Application design, business policy, executable scenarios and their expected results, test commands, and deployment interfaces | Grant cloud or live authorization or confer readiness on an adopting project |
| Applicable contracts | Evidence formats and decision semantics, including [formal readiness](readiness-contract.md) when applicable | Select the assessed maturity, prove an assertion by schema validation, or grant authorization |
| References and history | Design rationale, compatibility comparisons, examples, and prior evidence | Select work, add gates, or establish a current pass |
| Authorized owner, operator, or reviewer | Scoped authorization and decisions reserved to humans, including risk and acceptance when applicable | Turn a failed or missing check into a passing observation |

Prepare a task from the active plan, applicable instructions, and only the
selected procedures and contracts. Open path-specific references when needed
for the selected operation; do not load unrelated guides and history into
execution. A case can require its own checks within the selected scope.

## Inside a standalone path

| Layer | Responsibility |
| --- | --- |
| Application entry point and policy | Authenticate actors, authorize protected actions and data server-side, and own business rules and effects. |
| Agent definition | Define model instructions, tool inputs and limits, and allowed capabilities; model output does not authorize effects. |
| Framework and execution strategy | Use native agent, workflow, or harness primitives for execution, checkpointing, continuation, and recovery. |
| State, identity, and hosting | Bound sessions and requests to validated actors; own data lifetimes, deployment targets, and workload identities. |
| Verification and operations | Run project-owned checks and evaluate claimed behavior against evidence; operate, observe, and reconcile the deployment. |

Keep conversation history, workflow checkpoints, business records, approval
decisions, and audit history distinct. Enforce case and actor bindings for
protected transitions, and verify external effects against authoritative
state before retrying an ambiguous result.

## Follow the implemented example

- [Order Resolution architecture](../../golden-paths/workflows/maf/order-resolution/docs/architecture.md)
  shows a native MAF workflow with application-owned policy and identity.
- Its [scenarios](../../golden-paths/workflows/maf/order-resolution/verification/scenarios/order-resolution/)
  define executable acceptance inputs and expected outcomes. Its
  [deployment guide](../../golden-paths/workflows/maf/order-resolution/deployment/README.md)
  owns operator procedures and links to the project's executable interfaces.
- The [operations guide](../../golden-paths/workflows/maf/order-resolution/deployment/operations.md)
  describes telemetry and recovery for that path. The
  [master checklist](master-checklist.md) and [change history](issues-fixes-changes.md)
  distinguish recorded observations from open gaps. No dated result establishes
  readiness for a different revision, environment, or scope.
