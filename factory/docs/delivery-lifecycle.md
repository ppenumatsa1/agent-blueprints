# Factory delivery lifecycle

Use this map to connect decisions and evidence from customer need to an
owner-operated deliverable. Start with the smallest useful slice and iterate
when an assumption, acceptance check, or operating constraint changes.
These are handoffs, not mandatory gates or instructions to run every stage.
Select work under the [contributor workflow](../../AGENTS.md), the applicable
[POC](../maturity/poc.yaml) or [Prototype](../maturity/prototype.yaml) policy,
and the active plan. A plan, prior checkpoint, or passing check does not
authorize additional work.

```mermaid
flowchart LR
    Need["Customer requirements"] --> Business["Business specification"]
    Business --> Acceptance["Acceptance scenarios"]
    Acceptance --> Technical["Technical specification"]
    Technical --> Architecture["Architecture and technology selection"]
    Architecture --> Plan["Approved implementation plan"]
    Plan --> Work["Implementation"]
    Work --> Check["Verification and evaluations"]
    Check -->|when in scope and authorized| Release["Deployment"]
    Release --> Live["Live acceptance"]
    Live --> Ops["Observability and operations"]
    Ops --> Owner["Owner acceptance"]
    Check -->|deployment out of scope| Owner
    Check -.->|revise on findings| Work
```

The [engineering standards](../standards/engineering-standards.md) apply
throughout: trust and data during requirements and design, authorization and
correctness during planning and implementation, and evidence, supply chain
and recovery during verification, deployment and handoff.

| Stage | Inputs | Activities | Outputs and evidence | Responsible |
| --- | --- | --- | --- | --- |
| 1. Requirements | Approved call notes, requirements, or opportunity; customer constraints | Identify actors, business value, data sensitivity, and the smallest useful problem; separate facts from assumptions, unknowns, and exclusions. Escalate safety-critical gaps. | Scoped problem statement, sources, unknowns, data boundaries, and named decision owner. Use synthetic data by default. | Customer or product owner, with delivery lead |
| 2. Business specification | Scoped requirements and open questions | Describe what should happen and why: business rules, user journeys, allowable effects, and who may decide. Assign stable requirement IDs. | Reviewed business spec with requirement IDs, personas, exclusions, assumptions, and unresolved decisions. | Product or domain owner |
| 3. Acceptance scenarios | Business spec and intended maturity | Turn requirements into observable outcomes, including denial, failure, or recovery where relevant. Set expected evidence and thresholds before running applicable checks. | Requirement-to-scenario mapping: actor, inputs and preconditions, expected result and effects, failure criteria, checks, and evidence. Use a formal verification contract only when applicable. | Domain owner and verification lead |
| 4. Technical design | Specification, cases, service constraints | Define interfaces, data/state and authorization boundaries, integrations, failure behavior, and hosting needs; compare options against the cases. | Technical spec, interface and state decisions, dependency assumptions, risks, and unresolved compatibility. | Technical lead |
| 5. Architecture and Golden Path | Technical design and [catalog](blueprint-catalog.md) | Select a framework, execution model, and hosting approach; record reuse and deviations. Identify application-owned security, state, and operational boundaries. | Architecture decision, chosen path or justified alternative, and reference revision and compatibility limits. | Technical lead and project owner |
| 6. Task plan | Designs, cases, policies, and known environment | Select the smallest testable slice, affected components, operations and dependencies, checks, applicable contracts, and evidence. Confirm required scoped authorization before editing or executing. | Active plan with non-goals, acceptance criteria, applicability decisions, targets, approvals or limits, and stop conditions. See the [task-plan outline](creating-a-golden-path.md#lightweight-task-plan). | Delivery lead; authorized owner for decisions |
| 7. Implementation | Approved plan and chosen reference | Implement changes in the standalone project. Keep framework-native execution and app-owned policy; update affected tests, dependencies, configuration, CI, and docs. | Buildable source revision, dependency and configuration changes, and requirement/case links to implementation. | Builder or project maintainers |
| 8. Tests and evaluations | Candidate, cases, check definitions, and selected datasets | Run applicable unit, contract, integration, security, end-to-end, and evaluation checks. Compare with defined expectations; correct defects within scope and rerun affected checks. | Separate results with fixtures, coverage, versions and context, artifact references, and unresolved differences. | Verification lead and project maintainers |
| 9. Deployment | Candidate artifacts, selected target, checks, and scoped authorization | Use the selected project's deployment guide and selected skills; verify prerequisites, execute only authorized changes, and reconcile ambiguity before retry. Reuse deployments only as allowed and evidenced. | Deployment or reuse record, target and observed revision/image, configuration or state observations, and recovery limits. | Authorized operator |
| 10. Live validation | Authorized deployed target, selected cases, identities, and expected results | Smoke the selected interface and run applicable live scenarios using the intended actors. Verify authoritative outcomes and relevant side effects, not only agent messages. | Expected versus observed outcomes, identity and boundary context, evidence, and gaps. Keep fixture runs separate from authenticated observations. | Verification lead and authorized participants |
| 11. Observability and operations | Live evidence, telemetry plan and operating constraints | Check relevant exported signals and redaction when selected or required, correlate to the case and revision where possible, and determine detection and recovery limits. | Privacy-safe evidence, known visibility gaps, runbook, recovery and escalation paths, and backlog for missing controls. | Operating owner |
| 12. Owner handoff | Delivered source, evidence, runbook, and open risks | Demonstrate scoped results, record decisions and gaps, and transfer ownership for support and follow-up. Separate a demo from readiness, release, or customer approval. | Named owner, operating instructions, evidence and decision references, known risks, and next actions. | Project and operating owners; authorized customer representative for any customer acceptance |

## Traceability and reporting

Keep the chain visible: **requirement ID → case/check → implementation
revision → observed result → evidence → decision/owner**. Record coverage
and report functional, evaluation, security, and telemetry outcomes separately
when performed or required. Use `passed`, `failed`, `blocked`, or `unverified`
for work results; record justified applicability decisions separately. Bind
evidence to source and environment, including deployment revision or image
digest when required or observed. A local fixture, green CI result, artifact
digest, or configuration read is not proof of a live result or deployed
source identity. Keep private evidence and customer data out of Git.

The [readiness contract](readiness-contract.md) owns formal outcomes and
human decision semantics when applicable, including its reviewed
`not_applicable` outcome. Required blocked or unverified work does not become
a pass, and an authorized risk decision does not change an observed result.
Do not assume formal readiness applies merely because its tooling exists.

## What is available today

The [MAF Order Resolution path](blueprint-catalog.md#golden-path-entry-points)
shows standalone implementation, executable synthetic scenarios, a deployment
guide, and operations documentation. Factory verification formats and a local
validator exist; past synthetic Azure runs demonstrate selected cases only.
Specification Studio and automated handoff are not implemented; the other
catalog paths remain planned. The 2–3 hour aspiration remains unmeasured.
See the [master checklist](master-checklist.md) for current evidence and gaps.
