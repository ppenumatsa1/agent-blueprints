# Azure deployment execution plan

This is the living plan for an authorized task, not a standing authorization or
an execution log. Select only the operations and checks needed for the task,
its dependencies, and applicable mandatory gates. The foundation documentation
work authorizes no Azure operation and establishes no deployment status.

## Task and authorization

Before execution, record:

- Objective, non-goals, selected [maturity profile](../factory/maturity/README.md)
  and milestone, synthetic scenario when applicable, and acceptance criteria.
- Target environment, affected components and dependencies, exact source
  revision, intended operations, and any existing authorization with its target
  and limits. Keep tenant-specific values and private evidence outside Git.
- Scope category, applicable procedures and checks, genuinely inapplicable
  checks with reasons, evidence locations, and the responsible verifier.

Use an existing authorization only within its recorded target, operations, and
limits; do not repeatedly request the same approval when those conditions
remain satisfied. Resource creation, deployment, migrations, identity or RBAC
changes, and live submissions need their own applicable authorization. A
required gate does not grant authorization for an otherwise unauthorized action.

## Select the scope

| Scope | Selection and dependencies |
| --- | --- |
| Infrastructure only | Validate the authorized infrastructure change and its impact; use the applicable infrastructure procedure and provider checks. Do not deploy application components unless separately authorized and required. |
| Application only | Build and update the authorized application components; assess schema, configuration, identity, routing, and integration dependencies. Migrate only when required and separately authorized. Do not provision infrastructure by default. |
| Component specific | Change only the selected component and any authorized dependencies. Check affected interfaces and evidence; an unchanged component need not be redeployed merely because it exists. |
| Full deployment | Include all components and operations required for the selected target, subject to their individual authorizations and dependencies. |

For the Order Resolution existing-resource POC, use the
[deployment skill](../.github/skills/azure-poc-deploy/SKILL.md) and
[hosting runbook](../docs/azure-foundry/hosting.md). That skill does not
authorize infrastructure provisioning or substitute generic `azd deploy` for
the hosted-agent publisher. Other scopes use their applicable procedures.

## Execution and validation

1. **Preflight:** verify the authorized target, exact-head CI and applicable
   security evidence, required permissions, component compatibility, and
   existing state. A missing, stale, failed, or unverified required result is
   not a pass. Review applicable findings and stop at existing hard gates.
2. **Prepare:** run scope-appropriate local checks; plan required migrations,
   immutable image provenance, routing, verification, and recovery. Obtain
   separate authorization before any scoped cloud operation.
3. **Execute:** use one coordinated writer for authorized mutations. Preserve
   existing identities, secrets, networking, unrelated settings, and
   application security. Do not publish, migrate, or update an unchanged
   component unless the authorized task or a dependency makes it necessary.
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
[readiness contract](../docs/readiness-contract.md), and applicable
[application security requirements](../docs/azure-foundry/application-security.md).
The descriptive POC catalog is not an automated readiness gate.

## History and open evidence

The [historical deployment plan at `cb2bb16`](https://github.com/ppenumatsa1/agent-blueprints/blob/cb2bb16d2ea40af339a3865b417a1ac4a3048345/.azure/deployment-plan.md)
preserves prior scopes, approvals, failures, validation records, and execution
evidence. It is an immutable record, not proof of the current target's state,
current-head CI, or new authorization.

Policy findings in [#65](https://github.com/ppenumatsa1/agent-blueprints/issues/65)
and the SDK privacy follow-up in
[#66](https://github.com/ppenumatsa1/agent-blueprints/issues/66) were unresolved
in the historical record. Recheck their status and applicable dispositions;
never relabel a failed or unverified check as passed. Preserve the existing
security-gate hard stops and any explicitly scoped exception.
