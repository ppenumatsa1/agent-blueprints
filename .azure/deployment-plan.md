# POC 1 execution plan

This plan selects operations and checks; it is not an authorization or an
execution log. Follow the [contributor instructions](../AGENTS.md), the
[Order Resolution POC skill](../.github/skills/azure-poc-deploy/SKILL.md),
the [POC catalog](../factory/maturity/README.md), and the applicable
[security gate](../docs/azure-foundry/application-security.md#github-and-application-security-gate).

## Selected scope and authorization

- **Milestone:** minimum functional Order Resolution POC 1 in the existing,
  isolated synthetic-development environment, using the approved `app_users`
  policy. Keep PR #62 draft.
- **Previously authorized operations:** the selected synthetic cases below on
  the existing deployment, with **No summary requested**. The last observed
  `ORDER_RESOLUTION_TOOL_MCP_ENABLED` and
  `ORDER_RESOLUTION_HOSTED_TOOLS_ENABLED` values were both `true`; leave them
  unchanged. The legacy `ORDER_RESOLUTION_POC_SELF_DECISION` remains `false`.
  Reuse authorization only within its recorded target, operations,
  conditions, and limits.
- **Business-state writes:** authorized case submissions and decisions may
  create their normal synthetic case, decision, audit, idempotency, and effect
  records through the application. This does not authorize direct database
  maintenance, schema changes, migrations, grants, or seeding.
- **Excluded:** deployment, image publication, configuration or route changes,
  identity, consent or RBAC changes, firewall or infrastructure changes, real
  business data, and POC 2 work. The current documentation-only task authorizes
  no live execution or Azure changes.

## Preflight and dependencies

1. Reconfirm the authorized target, isolated status, approval mode and
   permissions. Check the actual PR candidate and required exact-head CI and
   security evidence, including the applicable report review and finding
   dispositions. Passing results for an earlier head do not validate a later
   head or uncommitted edits.
2. Resolve independently verified source-to-image provenance, deployed
   component identity, compatibility and applicable security evidence before
   affected submissions, using the skill's component-reuse procedure. The
   API and hosted provenance gaps remain **blocked**; the web journal and
   digest are supporting evidence, not independent source-to-image proof.
   Rebuilding or deploying is outside this authorization.
3. Check current API/web health and routing, hosted version and route,
   database availability, runtime permissions and schema compatibility. The
   last checkpoint found the reviewed schema revisions present, but that is
   not a current check. Enabled tool features can require schema validation
   at startup even when no summary is requested. Do not repeat migrations or
   use a schema-owner identity for ordinary case writes. Before shared
   submissions, satisfy the skill's mixed-revision safety or quiesce/drain
   safeguard using authorized operations; otherwise stop. Historical
   compatibility observations are not proof for the current state.
4. Verify the designated actor's server-side `Workflow.User` admission and
   effective delegated read, write and approve scopes using the skill's
   authorized browser boundary. Before shared submissions, establish the
   required unadmitted-actor, missing/invalid-scope, and unauthorized
   non-shared-case denials with no protected effect. Use existing authorized
   synthetic identities and a suitable non-shared case; if a required
   pre-submission check cannot be established, stop affected submissions.
   Sign-in, an empty history, SPA preauthorization and CLI claims do not
   establish all browser-actor permissions.
5. Resolve applicability of POC-07 to the enabled protected tool endpoints.
   A no-call is not tool allow/deny evidence. If an applicable gate requires
   actual invocations that are not covered by the existing authorization,
   stop the affected work until it is authorized; never mark a required
   check inapplicable solely because this flow requests no summary.
6. Establish an authorized evidence path for case snapshots, effect counts and
   same-key replay. The existing acceptance driver has identity and
   revision-pair requirements; use it only with truthful inputs, or select
   another supported authorized verifier. Do not infer component provenance
   from the driver's revision check.

At 4:43 PM CST on 2026-12-06, PR #62 was draft at `b7db9e1` and its
[readiness](https://github.com/ppenumatsa1/agent-blueprints/actions/runs/47708753135)
and [security-gate](https://github.com/ppenumatsa1/agent-blueprints/actions/runs/47708753191)
runs had succeeded for that head. Review of the retained security reports and
finding dispositions remains unverified. Reconfirm the head and required
evidence before execution; these uncommitted documentation edits are not part
of that candidate. The earlier `19b336c` results, runtime observations and
private-evidence references are preserved in the
[historical record](poc-1-history.md), not carried forward as current passes.

## Execute and record

After the applicable preflight and authorization conditions are satisfied:

1. Run ORS-001, ORS-002, ORS-003, ORS-004, ORS-006, ORS-007 and every
   ORS-008 invalid-evidence variant with no summary. Use the
   [canonical scenarios](../scenarios/order-resolution/golden-cases.json) for
   expected outcomes, including the same-key pre- and post-completion replay.
2. Record actual authorization and decision audit, business state, claim,
   effect and terminal counts, and each scenario's expected-versus-observed
   result. Reconcile ambiguous effects before any retry. The ordinary UI repeat
   action alone does not establish same-key replay.
3. Independently evaluate observed results and collect applicable sanitized
   telemetry and privacy evidence. Display KQL before running it and report
   only observed correlation boundaries. Record functional, security,
   evaluation and telemetry outcomes separately as `passed`, `failed`,
   `blocked` or `unverified`, bound to the actual source, environment,
   deployment revision and image digest when applicable.

ORS-005 recovery remains blocked if selected or required; it is not
automatically a POC 1 gate. Shared-mode denial does not prove ORS-009's
distinct-reviewer oracle. Issues #65 and #66 retain their recorded
dispositions and unresolved findings; current privacy evidence is unverified.
Do not infer model/tool execution or production readiness from this no-summary
slice, or live results from earlier fixtures.
