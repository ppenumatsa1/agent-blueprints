# Creating a Golden Path

A Golden Path is a small, independently buildable reference that demonstrates
a bounded capability on a specific framework and execution strategy. Start
with a business case, not a framework adapter. The Factory does not
generate a project or provide shared runtime code.

## Build a standalone reference

1. **Scope a useful slice.** Write the business and technical specifications
   and selected acceptance cases using the [delivery lifecycle](delivery-lifecycle.md).
   Record stable requirement and case IDs, observable expected outcomes and
   effects, exclusions, identity boundaries, and failure criteria. Use
   synthetic data. Document unsupported or untested boundaries.
2. **Choose the maturity, framework, host, and stack.** Record the selected
   scope, verify native capabilities on the proposed versions, and explain
   the choice and tradeoffs in the technical specification or architecture.
   Place workflow
   references under `golden-paths/workflows/<framework>/<project>/`, or
   use the `agents/`, `harnesses/` or `apps/` family as appropriate. Ordinary
   managed prompt-agent references belong under `golden-paths/agents/<project>/`.
   Review
   [catalog](blueprint-catalog.md) compatibility claims for the exact scope.
   Adopt native framework primitives; keep application policy, authenticated
   actions, and authoritative state outside model instructions.
3. **Make it reproducible outside the Factory.** Keep code, pinned
   dependencies, safe configuration examples, and executable checks in the
   project. Document supported runtimes and commands; build and test from
   the project root (or an isolated copy) without a Factory import or an
   external reference repository. Do not copy third-party code, prompts,
   fixtures, or configuration without approved reuse and license review.
4. **Wire verifiable claims.** Link the entry point, scope, compatibility
   status, and evidence from the catalog. When the selected integration
   consumes blueprint metadata, use the
   [manifest schema](../verification/contracts/blueprint-manifest.schema.json).
   The [manifest example](../verification/contracts/examples/blueprint-manifest.valid.json)
   is a fixture, not a generator or evidence; there is no automatic
   catalog discovery. Keep executable scenario definitions and checks with
   the project. For applicable formal verification or evidence, use the existing
   [contracts](../verification/contracts/README.md); a manifest does not
   imply a formal readiness assessment.
5. **Connect checks and hand off.** Wire required or selected checks into
   the appropriate [repository workflows](../../.github/workflows/) when CI
   is in scope. Use credential-free hosted CI with synthetic fixtures, keep
   project checks separate from [Factory verification](../verification/README.md).
   The current [CI workflow](../../.github/workflows/ci.yml) names Order
   Resolution explicitly. For a new path, wire its jobs and working directory;
   if its jobs are selected as required security evidence, update the
   [exact-head job list](../scripts/security_gate.py#L419-L431) accordingly.
   Review the [security workflow](../../.github/workflows/security-gate.yml)
   for project-specific analysis, secret and dependency scan inputs.
   Document live operations only for selected targets. Record what ran, where,
   evidence, gaps and a named owner. A catalog entry is not a verified deployment.

## Recommended project layout

Use existing conventions when they fit. These directory names are suggestions
except where a consuming tool, selected check, or contract requires a
specific interface. Do not create empty infrastructure, UI, or evaluation
packages solely to match this layout.

| Path | Put here | When needed |
| --- | --- | --- |
| Project root | Entry README, dependency manifests and locks, and reproducible run/build/test commands | Standalone delivery; blueprint manifest only when consumed |
| `docs/` | Business and technical specs, architecture decisions, threat and trust boundaries, development and operating notes | Use right-sized documentation; link an existing canonical document rather than duplicate it |
| `src/` or component directories | Agent/workflow code and application-owned integrations or state; API/UI only when selected | Match the framework and the chosen slice |
| `verification/` | Synthetic cases, tests, applicable contract files, and evaluation datasets or telemetry queries | Cases and checks for stated behavior; evaluation, formal readiness, and telemetry assets only as applicable |
| `deployment/` and `infra/` | Operator guide and applicable scripts or infrastructure definitions; read-only, mutation, and recovery interfaces | Selected deployment or hosting scope; optional for local-only paths |

## Documentation template

Use these headings in a single small project guide, or split the topics when
they need separate owners:

```text
Overview and quickstart — problem, audience, supported lanes, prerequisites
Business and acceptance — actors, rules, observable cases, non-goals
Technical design — components, interfaces, identity, state, recovery, sources
Development — configuration, local run, build and debug commands
Verification — case IDs, runnable checks, observed evidence and limits
Deployment and operations (when selected) — targets, bootstrap, rollback, signals
```

Link to executable schemas, manifests, and scripts for exact definitions
instead of reproducing them. Keep approved task plans and dated evidence
out of the current procedures.

## Lightweight task plan

Copy and adapt as useful. The active plan selects work, not authority to
perform it. Record evidence separately.

```text
Outcome and owner:
Candidate / environment / selected maturity or other applicable scope:
Scope and non-goals / affected components:
Assumptions and unknowns:
Requirement → case → expected result and effect → check → evidence:
Selected operations and dependencies / skill and project guide:
Applicable policy, contracts, and required checks; applicability reasons:
Authorization scope, approver, approval mode, and stop/reconcile conditions:
Evidence location and known limits / handoff or next action:
```

## Replication thought experiment: LangGraph

**Unimplemented and unverified.** Suppose a local-only POC under
`golden-paths/workflows/langgraph/<project>/` proposes and applies a synthetic
refund. No remote deployment or full parity with MAF is implied.

1. Select observable cases before choosing adapters: low-risk completion,
   a review-required pause and accepted decision, an unauthorized denial,
   and restart at the selected decision/acknowledgment boundary. Consult
   the [historical framework-neutral proposal](../../golden-paths/workflows/maf/order-resolution/docs/order-resolution-specification-proposal.md)
   for the problem shape and the [Order Resolution business specification](../../golden-paths/workflows/maf/order-resolution/docs/business-specification.md)
   for a current traceability example. Neither specifies requirements for
   the new project. Choose parity and excluded cases in its task plan.
2. Use LangGraph-native checkpointing, interrupts, and continuation against
   a durable store supported by the selected versions. Keep actor validation,
   case-bound decisions, idempotency, and authoritative effects in the new
   application. Reuse these boundaries, not MAF sessions, Foundry audiences,
   database migrations or the Order Resolution Business service by default.
3. Pin and document the new runtime, lockfile, local start and test commands.
   Use isolated synthetic cases to verify the selected pause, denial,
   continuation and one-effect outcome. Wire project jobs and review scan
   coverage as above; do not inherit unrelated MAF gates.
4. Record local evidence in the catalog. Hosting, SDK pins, identity and
   checkpoint semantics on a selected host need separate compatibility
   evidence. Treat the documented host option as unverified, not as a
   reason to import MAF dependencies or provision Azure.
