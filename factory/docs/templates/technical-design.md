# Technical design and architecture

> Select relevant sections for this project. Keep the user journey, technical/data flow, and any agent/tool flow together here. For a non-agent application, omit agent/tool details.

## Scope and choices
- Selected maturity and applicable profile, if used:
- Requirements/cases addressed and exclusions:
- Framework, runtime, hosting, and exact versions:
- Alternatives considered, sources, tradeoffs, and compatibility evidence:

## Architecture and interfaces
- Components and responsibilities:
- External interfaces, dependencies, and trust boundaries:
- Deployment shape and configuration boundary (link existing Azure/GitHub conventions where applicable):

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

## Agent and tool flow (only for agent applications)
```text
<user/request> -> <agent step> -> <tool/API> -> <authorized effect> -> <response>
```
- Tool boundaries, untrusted inputs/outputs, and server-side enforcement:

## Canonical end-to-end identity flow (when identity applies)
Record the one supported path from the initiating user or service identity to the protected resource; link other docs to this flow rather than describing alternate copies.
```text
<actor> -> <sign-in / credential source> -> <application/API> -> <audience and scope>
       -> <authorization decision> -> <downstream resource and effect>
```
- Identity owner, token/credential handling, audience, permissions, and enforcement point:
- Expected unauthenticated/unauthorized behavior and evidence of no protected effect:

## Risks, observability, and recovery
- Applicable security, privacy, and operational concerns (link canonical standards):
- Signals and evidence needed to diagnose selected cases:
- Known limitations and decisions to revisit:
