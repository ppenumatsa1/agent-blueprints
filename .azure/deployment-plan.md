# Deployment execution plan

This is the living plan for an authorized task, not a standing authorization or
an execution log. Select only the operations and checks needed for the task,
its dependencies, and applicable mandatory gates. The foundation documentation
work authorizes no Azure operation and establishes no deployment status.

## Task and authorization

For the task, record:

- Objective, non-goals, selected maturity profile and milestone when applicable,
  scenario when applicable, and acceptance criteria.
- Target environment, affected components and dependencies, exact source
  revision, intended operations, and any existing authorization with its target
  and limits. Keep tenant-specific values and private evidence outside Git.
- Scope category, applicable procedures and checks, genuinely inapplicable
  checks with reasons, evidence locations, and the responsible verifier.

Confirm each intended operation is covered by applicable authorization.
Continue to use an existing approval while its recorded target, operations,
conditions, and limits cover the task; do not request it again unnecessarily.
Request additional or amended authorization only when an operation is not
covered or a required condition is not met. A required gate does not itself
authorize an operation. Resource creation, deployment, migration, identity or
role changes, and live submissions must be covered by applicable authorization;
an existing approval may cover them within its recorded scope and conditions.

## Select the scope

| Scope | Selection and dependencies |
| --- | --- |
| Infrastructure only | Validate the authorized infrastructure change and its impact; use the applicable infrastructure procedure and provider checks. Do not deploy application components unless separately authorized and required. |
| Application only | Build and update the authorized application components; assess schema, configuration, identity, routing, and integration dependencies. Migrate only when required and separately authorized. Do not provision infrastructure by default. |
| Component specific | Change only the selected component and any authorized dependencies. Check affected interfaces and evidence; an unchanged component need not be redeployed merely because it exists. |
| Full deployment | Include all components and operations required for the selected target, subject to their individual authorizations and dependencies. |

Use the execution procedure and runbook applicable to the selected components
and target. Follow their documented dependencies and constraints; this plan
does not select a provider-specific deployment tool or grant permission to use
one.

## Execution and validation

1. **Preflight:** verify the authorized target, exact-head CI and applicable
   security evidence, required permissions, component compatibility, and
   existing state. A missing, stale, failed, or unverified required result is
   not a pass. Review applicable findings and stop at existing hard gates.
2. **Prepare:** run scope-appropriate local checks; plan required migrations,
   provenance, routing, verification, and recovery. Confirm authorization
   covers each intended operation before executing it.
3. **Execute:** use one coordinated writer for authorized mutations. Preserve
   existing identities, secrets, networking, unrelated settings, and
   applicable security controls. Do not change an unchanged component unless
   the task or a dependency makes it necessary.
4. **Verify:** exercise the selected interface and workflow, including
   applicable positive and negative authorization, approval, effect safety,
   privacy, and telemetry checks. Distinguish tests, evaluations, security,
   and live observations. Apply all mandatory CI, security, and release gates;
   the active plan cannot waive them.
5. **Record and recover:** bind results to the source revision, environment,
   deployment revision, and image digest when applicable. Record `passed`,
   `failed`, `blocked`, or `unverified` and relevant owners and next actions.
   Stop and reconcile ambiguous writes before retrying; use only authorized
   recovery actions. Do not present local fixtures or earlier-head evidence as
   current live validation.

Follow [engineering standards](../docs/engineering-standards.md), the
[readiness contract](../docs/readiness-contract.md), and security requirements
applicable to the selected task. The descriptive maturity catalog is not an
automated readiness gate.

## History and open evidence

The [historical deployment plan at `cb2bb16`](https://github.com/ppenumatsa1/agent-blueprints/blob/cb2bb16d2ea40af339a3865b417a1ac4a3048345/.azure/deployment-plan.md)
preserves prior scopes, approvals, failures, validation records, and execution
evidence. It is an immutable record, not proof of the current target's state,
current-head CI, or new authorization.

Check the current status and disposition of any open findings relevant to the
task. Preserve existing hard gates and scoped exceptions; do not relabel a
failed or unverified check as passed.
