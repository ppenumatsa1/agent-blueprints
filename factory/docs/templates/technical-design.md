# Technical design and architecture

> Keep the required design content proportionate; several views may share one diagram. Keep the user journey, technical/data flow, and applicable agent/tool flow together here. For a non-agent application, omit agent/tool details. Link canonical content rather than duplicate it.

## Scope and choices
- Selected maturity and applicable profile, if used:
- Requirements/cases addressed and exclusions:
- Framework, runtime, hosting, and exact versions:
- Alternatives considered, sources, tradeoffs, and compatibility evidence:

## Stack and dependency versions
| Component / dependency | Technology and exact version | Manifest / lockfile / source | Rationale and compatibility evidence |
| --- | --- | --- | --- |
| | | | |

## Architecture and interfaces
- Components and responsibilities (frontend, backend, database, agents, and tools where applicable):
- External interfaces, dependencies, and trust boundaries:
- Deployment shape and project-specific configuration choices (link [networking defaults](../../maturity/README.md#networking-defaults) and applicable reusable infrastructure patterns):

### Component and trust-boundary diagram
Show protected interfaces and state; omit only components outside the actual scope.
```text
<entry point / frontend> -> | <backend / authorization boundary> |
                           -> <database / source of truth>
                           -> <agent / tool / external service, if applicable>
```

## 4+1 architecture views
Describe or link all four views and the scenarios that validate them. Reuse
diagrams/sections where they cover several views; do not create five redundant files.

| View | Required perspective | Project diagram / section / case reference |
| --- | --- | --- |
| Logical | Components, responsibilities, domain boundaries, and interfaces | |
| Process | Runtime interactions, concurrency, asynchronous work, and error paths | |
| Development | Modules/packages, dependency direction, separation of concerns, and test ownership | |
| Physical | Local or hosted topology, component placement, infrastructure, and trust boundaries | |
| +1 Scenarios | User journeys and acceptance cases that exercise the four views | |

## User journey
1. <User action and visible outcome>
2. <Next interaction / decision>
3. <Completion, failure, or recovery>

## Technical and data flow
```text
<source> -> <component/interface> -> <state or downstream effect> -> <observable result>
```
- Data classification, source of truth, retention/deletion, and state lifecycle (as applicable):
- Failure, retry, idempotency, and reconciliation behavior (as applicable):
- Centralized error handling, bounded timeouts, and safe retry boundaries:

## Agent and tool flow (only for agent applications)
```text
<user/request> -> <agent step> -> <tool/API> -> <authorized effect> -> <response>
```
- Tool boundaries, untrusted inputs/outputs, and server-side enforcement:

## Canonical end-to-end identity flow (when identity applies)
Record ONE canonical end-to-end path from the initiating user or service identity
to the protected resource. Link other docs and supplementary component diagrams
back here instead of maintaining alternate copies. If no identity/protected
boundary applies, record the scope reason rather than inventing a flow.
```text
<user/service> -> <sign-in / credential source and token issuer>
               -> <frontend, if any> -> <backend/API token validation>
               -> <delegation/OBO, if used> -> <agent/tool authorization, if any>
               -> <resource authorization and allowed effect>
               -> <result, or safe failure/denial with no protected effect>
```
- Identity owner, token issuance/credential handling, issuer/audience/scopes, and validation at each boundary:
- Server-side authorization of the trusted actor, action, resource, and applicable user/role/tenant boundary:
- Delegation/OBO and downstream identity/audience binding, only where used:
- Expected unauthenticated/unauthorized behavior and evidence of no protected effect:

## Verification design
- Requirement/case IDs, E2E boundaries, automation, and any justified manual POC steps/evidence:
- Formatting/lint/typing/build checks and automated secrets/SAST/dependency scans:
- AI/model/agent behavior only: Foundry Native Evals or framework-native equivalent, exact runner/model versions, representative datasets, rubrics, predeclared thresholds, and results location:
- Applicable CI/CD, IaC, and lightweight project structural-compliance command/evidence:
- Prototype only: expanded automated integration/E2E, browser/Playwright where applicable, expanded evaluations, and separate builder/verifier runs:

## Risks, observability, and recovery
- Applicable security, privacy, and operational concerns (link canonical standards):
- Privacy-safe structured logs, traces, actionable error visibility, and evidence needed to diagnose selected cases:
- Applicable recovery/rollback, idempotency, authoritative reconciliation, and unsupported boundaries:
- Known limitations and decisions to revisit:
