# POC 1 execution plan

This plan selects work; it is not authorization or execution evidence. Use the
[POC skill](../.github/skills/azure-poc-deploy/SKILL.md) and the applicable
[security gate](../docs/azure-foundry/application-security.md#github-and-application-security-gate).
Apply the selected POC 1 requirements in the
[maturity catalog](../factory/maturity/README.md) and any other applicable
controls. Unrelated profiles do not add gates. Keep PR #62 draft.

## Scope and authorization

- Select the minimum functional Order Resolution POC 1 in the existing isolated
  synthetic-development environment. Use the approved `app_users` policy and
  **No summary requested**. The functional scope is frozen to the nine case
  executions below; applicable security checks remain required.
- Reuse the recorded authorization for the selected cases within its target,
  operations, conditions, and limits. Leave the last observed
  `ORDER_RESOLUTION_TOOL_MCP_ENABLED=true`,
  `ORDER_RESOLUTION_HOSTED_TOOLS_ENABLED=true`, and
  `ORDER_RESOLUTION_POC_SELF_DECISION=false` settings unchanged.
- Select the previously authorized rebuild and deployment of the API, web,
  and hosted agent to the existing isolated environment. Preserve existing
  infrastructure, database, identities, permissions, and configuration.
  Reconcile any necessary image, revision metadata, or route change with the
  recorded authorization before the write.
- Authorized case submissions and decisions may create normal synthetic case,
  decision, audit, idempotency, and effect records through the application.
  They do not authorize direct database maintenance, schema changes, migration,
  grants, or seeding.
- Exclude identity, consent or RBAC changes, unrelated configuration, firewall
  or infrastructure changes, real business data, and POC 2 work. The current
  documentation cleanup performs no Azure operations or live cases.

## Preflight and dependencies

1. Reconfirm the authorized target, isolation, mode, permissions, candidate,
   exact-head CI, and security gate. Review the retained reports and finding
   dispositions. Earlier-head results do not validate this candidate. Required
   report review and current-candidate evidence remain unverified.
2. Verify each reused component's independent source-to-image provenance,
   immutable digest, deployed identity, compatibility, and applicable security
   evidence using the skill. For selected new builds, record candidate-to-build,
   image, and deployment traceability; apply any operation-specific stronger
   requirement. API and hosted reuse provenance remain **blocked**; the web
   journal and digest do not prove provenance.
3. Check current API/web health and routing, hosted version and route, database
   availability, runtime permissions, schema compatibility, and mixed-revision
   safety using the skill. Historical observations do not prove current state.
4. Verify the actor's server-side `Workflow.User` admission and effective
   `workflow.read`, `workflow.write`, and `workflow.approve` scopes. Before
   shared submissions, establish the required unadmitted-actor,
   missing/invalid-scope, and unauthorized non-shared-case denials with no
   protected effect. Use authorized synthetic identities and a suitable
   non-shared case.
5. If a protected tool endpoint remains exposed, POC-04/07 require applicable
   allow/deny evidence, and POC-08 requires role checks where applicable. The
   selected cases need no agent-driven tool calls; a no-call is not tool denial
   evidence. An authorized allow path and the hosted workload and
   human/case/session binding remain unverified. The no-summary flow does not
   create the hosted tool binding. Reuse authorization only if it covers the
   check and any synthetic receipt or event; stop affected tool checks if
   authorization or required binding is missing.
6. Establish an authorized path for case snapshots, effect counts, and
   same-key replay. The driver's revision check does not prove provenance.

Historical results are in the [change history](../docs/issues-fixes-changes.md)
and [prior plan](https://github.com/ppenumatsa1/agent-blueprints/blob/ab79eb084c12051cc8e56459bb2de1bf06bfa3e5/.azure/deployment-plan.md).
They are not current passes.

## Execute and record

After applicable preflight and authorization conditions are met:

1. Build and deploy the selected components with the POC skill. Record
   candidate-to-image traceability, deployed revisions, compatibility, and
   preservation checks. Reconcile ambiguous writes before retry.
2. Run ORS-001, ORS-002, ORS-003, ORS-004, ORS-006, ORS-007, and the
   digest-invalid, expired, and non-applicable ORS-008 variants separately.
   Use the [canonical scenarios](../scenarios/order-resolution/golden-cases.json),
   including same-key replay before and after completion. For ORS-002 and
   ORS-003, the admitted submitter decides the authorized shared case.
3. Independently evaluate selected outcomes using
   [project acceptance](../profiles/order-resolution/README.md#maturity-evidence).
   Collect applicable tool-boundary, security, telemetry, and privacy evidence
   using the skill.

ORS-005 recovery is blocked if selected or required; it is not automatically
a POC 1 gate. Shared-mode denial does not prove the distinct-reviewer ORS-009
oracle. Issues #65 and #66 retain their dispositions and unresolved findings;
current privacy evidence is unverified. A no-summary slice does not prove
model/tool execution or production readiness.
