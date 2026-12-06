# POC 1 execution plan

This plan selects work; it is not authorization or execution evidence. Use the
[POC skill](../.github/skills/azure-poc-deploy/SKILL.md), the
[maturity catalog](../factory/maturity/README.md), and the applicable
[security gate](../docs/azure-foundry/application-security.md#github-and-application-security-gate).
Keep PR #62 draft.

## Scope and authorization

- Select the minimum functional Order Resolution POC 1 in the existing isolated
  synthetic-development environment. Use the approved `app_users` policy and
  **No summary requested**.
- Reuse the recorded authorization for the selected cases within its target,
  operations, conditions, and limits. Leave the last observed
  `ORDER_RESOLUTION_TOOL_MCP_ENABLED=true`,
  `ORDER_RESOLUTION_HOSTED_TOOLS_ENABLED=true`, and
  `ORDER_RESOLUTION_POC_SELF_DECISION=false` settings unchanged.
- Authorized case submissions and decisions may create normal synthetic case,
  decision, audit, idempotency, and effect records through the application.
  They do not authorize direct database maintenance, schema changes, migration,
  grants, or seeding.
- Exclude deployment, image publication, configuration or route changes,
  identity, consent or RBAC changes, firewall or infrastructure changes, real
  business data, and POC 2 work. This documentation task authorizes no live
  execution or Azure changes.

## Preflight and dependencies

1. Reconfirm the authorized target, isolation, mode, permissions, candidate,
   exact-head CI, and security gate. Review the retained reports and finding
   dispositions. Earlier-head results do not validate this candidate. Required
   report review and current-candidate evidence remain unverified.
2. Verify each reused component's independent source-to-image provenance,
   immutable digest, deployed identity, compatibility, and applicable security
   evidence using the skill. API and hosted provenance remain **blocked**;
   the web journal and digest do not prove provenance.
3. Check current API/web health and routing, hosted version and route, database
   availability, runtime permissions, schema compatibility, and mixed-revision
   safety using the skill. Historical observations do not prove current state.
4. Verify the actor's server-side `Workflow.User` admission and effective
   `workflow.read`, `workflow.write`, and `workflow.approve` scopes. Before
   shared submissions, establish the required unadmitted-actor,
   missing/invalid-scope, and unauthorized non-shared-case denials with no
   protected effect. Use authorized synthetic identities and a suitable
   non-shared case.
5. Resolve POC-07 applicability to enabled protected tool endpoints. A no-call
   does not prove tool allow/deny. If a required invocation is not authorized,
   stop the affected work; do not mark the check inapplicable merely because
   this flow requests no summary.
6. Establish an authorized path for case snapshots, effect counts, and
   same-key replay. The driver's revision check does not prove provenance.

Historical results are in the [change history](../docs/issues-fixes-changes.md)
and [prior plan](https://github.com/ppenumatsa1/agent-blueprints/blob/ab79eb084c12051cc8e56459bb2de1bf06bfa3e5/.azure/deployment-plan.md).
They are not current passes.

## Execute and record

After applicable preflight and authorization conditions are met:

1. Run ORS-001, ORS-002, ORS-003, ORS-004, ORS-006, ORS-007, and every
   ORS-008 invalid-evidence variant with no summary. Use the
   [canonical scenarios](../scenarios/order-resolution/golden-cases.json),
   including same-key replay before and after completion.
2. Independently evaluate outcomes and collect applicable security, telemetry,
   and privacy evidence using the skill.

ORS-005 recovery is blocked if selected or required; it is not automatically
a POC 1 gate. Shared-mode denial does not prove the distinct-reviewer ORS-009
oracle. Issues #65 and #66 retain their dispositions and unresolved findings;
current privacy evidence is unverified. A no-summary slice does not prove
model/tool execution or production readiness.
