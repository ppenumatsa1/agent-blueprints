# Creating a Golden Path

A Golden Path is a small, independently buildable reference that demonstrates
a bounded capability on a specific framework and execution strategy. Start
with a business case, not a framework adapter. Use this playbook both to
replicate an accepted path and to build a greenfield application. It offers
handoffs and templates, not additional gates. The
[contributor workflow](../../AGENTS.md), [engineering standards](../standards/engineering-standards.md),
selected [maturity policy](../maturity/README.md), active plan, and applicable
contracts govern the work. The Factory does not generate a project or provide
shared runtime code.

The six engineering standards describe the framework-neutral **what**;
technology-specific templates, pinned dependencies, and project commands supply
the **how**. Documentation applies across all six. Use the existing
[G1–G6 mapping](../maturity/README.md#organizational-categories-g1g6) to organize
checks, not to create sequential gates or new approvals.

## Start with the need

1. Capture the source and date or revision of each durable requirement, its
   decision owner, business rule, actors, assumptions, and exclusions. Link
   approved source material rather than embedding private customer information.
   Record unresolved decisions separately; do not turn an assumption into an
   approved requirement. Keep requirements and acceptance cases in the project,
   not only in a chat or task plan.
2. Give requirements and cases stable, scoped IDs. For each selected case,
   define preconditions and actor, input, observable result, authoritative
   effect or absence of effect, failure criteria, and the check and evidence
   that can establish it. Include denial and recovery cases where relevant.
   Trace each result back to its source and owner; changing a requirement or
   case should make the affected implementation and evidence discoverable.
3. Compare the need with the [catalog](blueprint-catalog.md). Record one
   decision for each useful capability:

   | Decision | Use when | Record |
   | --- | --- | --- |
   | Reuse | An accepted reference fits the need and its constraints | Reference revision, capability, evidence and its environment, and what remains to be verified for this project |
   | Adapt | A reference is useful but differs in requirements, framework, host, or boundaries | Starting revision, intended changes, compatibility risks, and project-owned checks |
   | New | No reference fits, including a greenfield application | Reason, chosen approach, assumptions, and alternatives considered |

   Reuse a pattern or accepted behavior only within its demonstrated scope;
   a catalog entry, historical run, or source copy is not evidence that the
   new project works. Review licenses and obtain approval before copying
   third-party material. The [MAF Order Resolution reference](../../golden-paths/workflows/maf/order-resolution/README.md)
   illustrates a standalone project and traceable synthetic cases, not a
   mandate to reuse its infrastructure, identity, code, or business policies.

## Build a standalone reference

1. **Plan the slice.** Use the [delivery lifecycle](delivery-lifecycle.md)
   and task-plan template below. Select scope, maturity, operations and
   dependencies, checks, applicable contracts, and authorization boundaries.
   Document unsupported or untested boundaries. Obtain required scoped
   approval before editing or executing; a plan or prior pass is not approval.
   The POC time objective does not make its baseline optional; distinguish
   required baseline checks from genuinely applicable extras in the selected policy.
2. **Choose the stack and host.** Compare native framework and host capabilities
   against the selected cases: execution, checkpoint and continuation
   semantics, tool interfaces, identity, persistence, recovery, and supported
   runtime and SDK versions. Record sources, exact versions, configuration,
   tradeoffs, and which combinations remain unverified. Platform documentation
   alone is not evidence that this project works on that host. Use native
   primitives where supported; keep policy, authenticated actions, and
   authoritative state outside model instructions. Do not silently substitute
   a fallback host.
   Use the [technical design format](templates/technical-design.md) for the
   architecture/trust-boundary diagram, explicit 4+1 views, exact dependency
   versions, and linked user, technical/data, applicable agent/tool, and canonical
   identity flows. Keep this design proportionate rather than omitting required views.
3. **Design trust and data boundaries.** Identify users and service actors,
   protected APIs and tools, least-privilege permissions, case and approval
   bindings, and server-side authorization. Treat inputs, retrieved material,
   model output, and tool responses as untrusted. Separate workflow state,
   business records, audit, and decisions. For consequential effects, establish
   downstream authorization, idempotency, and reconciliation; an unknown
   result is not success and must not be blindly retried. Use synthetic data
   by default; define classification, retention, access, and deletion before
   processing real customer data. Follow the engineering standards for the
   applicable safeguards.
4. **Make it reproducible outside the Factory.** Place workflow references
   under `golden-paths/workflows/<framework>/<project>/`, or use the existing
   `agents/`, `harnesses/` or `apps/` family as appropriate. Ordinary managed
   prompt-agent references belong under `golden-paths/agents/<project>/`.
   Review [catalog](blueprint-catalog.md) compatibility claims for the exact
   scope. Keep code, pinned
   dependencies, safe configuration examples, and executable checks in the
   project. Document supported runtimes and commands; build and test from
   the project root (or an isolated copy) without a Factory import or an
   external reference repository.
5. **Wire verifiable claims.** Link the entry point, scope, compatibility
   status, and evidence from the catalog. When the selected integration
   consumes blueprint metadata, use the
   [manifest schema](../verification/contracts/blueprint-manifest.schema.json).
   The [manifest example](../verification/contracts/examples/blueprint-manifest.valid.json)
   is a fixture, not a generator or evidence; there is no automatic
   catalog discovery. Keep executable scenario definitions and checks with
   the project. For applicable formal verification or evidence, use the existing
   [contracts](../verification/contracts/README.md); a manifest does not
   imply a formal readiness assessment.
6. **Connect checks and hand off.** Wire required or selected checks into
   the appropriate [repository workflows](../../.github/workflows/). For POC and
   higher, retain baseline automated quality, secrets/SAST/dependency, required
   test/evaluation, and structural-compliance checks, with CI/CD and IaC for
   applicable infrastructure. Use credential-free hosted CI with synthetic fixtures, keep
   project checks separate from [Factory verification](../verification/README.md).
   The current [CI workflow](../../.github/workflows/ci.yml) names Order
   Resolution explicitly. For a new path, wire its jobs and working directory;
   if its jobs are selected as required security evidence, update the
   [exact-head job selection](../scripts/security_gate.py) accordingly.
   Review the [security workflow](../../.github/workflows/security-gate.yml)
   for project-specific analysis, secret and dependency scan inputs. Follow the
   [blocking scan policy](../standards/engineering-standards.md#supply-chain-and-ci-security);
   investigate, remediate, and retest authorized findings without bypass or suppression.
   Security-exception/waiver management is deferred, not another approval step.
   Record tests, evaluations, security checks, and telemetry separately when
   performed or required, with result, coverage, source revision, environment,
   evidence, and gaps. Document deployment and operations for selected targets:
   authorized operator and scope, prerequisites, configuration, signals,
   recovery and rollback, escalation, and operating owner. Record an observed
   deployment revision or image digest when required or observed. Verify
   business effects against authoritative state when in scope; a catalog entry,
   fixture, CI result, or deployment record alone is not live acceptance.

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
| `verification/` | Synthetic cases, tests, applicable contract files, and evaluation datasets or telemetry queries | Cases and checks for stated behavior; AI/model/agent evaluations mandatory when that behavior applies; formal readiness only when selected or required |
| `deployment/` and `infra/` | Operator guide and applicable scripts or infrastructure definitions; read-only, mutation, and recovery interfaces | CI/CD and IaC for applicable infrastructure; genuinely local-only paths record applicability without creating unnecessary cloud resources |

## Project documentation templates

Retain the six concise [templates](templates/) as editable formats, not a
project generator or a requirement for six separate files. The selected maturity
policy determines required content; several template roles may share one
canonical document. Omit inapplicable sections rather than produce empty
paperwork, but do not omit required content. The technical design template
keeps the user journey, technical/data flow, and (for agent applications) the
agent/tool flow together, with one canonical end-to-end identity flow where
identity applies. Do not impose agent-specific sections on non-agent projects.
Keep approved task plans and dated evidence separate from current procedures.

Use the [project-compliance manifest schema](../verification/contracts/project-compliance-manifest.schema.json)
for profiled projects and run the
[lightweight structural validator](../verification/README.md#project-structural-compliance)
against the project root. Start from the
[synthetic fixture](../verification/fixtures/project-compliance/project-compliance.json)
for the exact current shape, not application acceptance evidence. The manifest
links declared template roles, actual project sections, check IDs/categories, and
local evidence; it does not prove that the declared checks passed or that the
application meets its maturity policy. AI/model/agent projects also declare
representative datasets, thresholds, and executed evaluation-result artifacts.
Link to canonical standards,
contracts, schemas, and scripts for exact definitions rather than duplicating
long policy. A profile, template, or example does not add a gate. Keep the
repository's Azure deployment and GitHub source-control defaults unless
project requirements select a justified alternative; do not introduce a new
cloud target or infrastructure merely to fill a template.

## Lightweight task plan

Copy and adapt as useful. The active plan selects work, not authority to
perform it. Record evidence separately.

```text
Outcome and owner:
Candidate / environment / selected maturity or other applicable scope:
Scope and non-goals / affected components:
Assumptions and unknowns:
Requirement ID and source / owner → case ID, actor and preconditions →
  expected result and effect → check → revision, environment, result and evidence:
Reuse / adapt / new decision, reference revision, deviations and compatibility limits:
Selected operations and dependencies / skill and project guide:
Applicable policy, contracts, and required checks; applicability reasons:
Authorization scope, approver, approval mode, and stop/reconcile conditions:
Independent work / parallel execution and bounded retry or recovery:
Azure, when selected: target, expected resources/SKUs, budget and permitted
  fallback boundaries; select early preflight and group scoped approvals:
Evidence location, known limits, operating owner and next action:
```

For an identified Azure target and architecture, use the existing
[Azure POC preflight](../../.github/skills/azure-poc-deploy/SKILL.md#preflight)
within scoped authorization; feed findings into the active plan.

Record work results as `passed`, `failed`, `blocked`, or `unverified`; keep
applicability decisions separate. The [readiness contract](readiness-contract.md)
governs formal outcomes and risk decisions only when applicable. Do not
relabel missing observations as passes or import unselected maturity controls.
Keep sensitive evidence outside Git and link to an appropriately protected
location.

## Measure adoption, not promises

When measuring delivery speed, record actual start and end timestamps with UTC
offset, elapsed time,
scope and environment, operator, reference revision, prerequisites already in
place, and waiting or excluded time. Compare like-for-like runs and disclose
manual work and gaps; the Factory's 2–3 hour aspiration is not a measured
result or a bypass of required baseline checks. For a reuse claim, name the source revision and exact capability reused
or adapted, then link independent project checks and their results. Distinguish
pattern reuse, successful standalone build, and verified deployment or live
acceptance; do not infer one from another.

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
