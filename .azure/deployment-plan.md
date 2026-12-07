# POC 1 execution plan

This plan selects work; it is not authorization or evidence. Keep PR #62 draft.
Use the [Azure POC skill](../.github/skills/azure-poc-deploy/SKILL.md) for
operations and native Edge `browser-use` for selected live UI checks. Apply the
[POC 1 controls](../factory/maturity/poc.yaml) and
[security gate](../docs/azure-foundry/application-security.md#github-and-application-security-gate).

## Scope, parameters, and identities

- Rebuild and deploy the API, web, and hosted agent from the latest committed
  candidate to the existing isolated synthetic environment. Reuse
  the recorded authorization only within its target, operations, conditions,
  and limits. Confirm that necessary image, revision metadata, and route writes
  are covered before making them.
- Use the approved `app_users` policy and **No summary requested**. Preserve
  `ORDER_RESOLUTION_TOOL_MCP_ENABLED=true`,
  `ORDER_RESOLUTION_HOSTED_TOOLS_ENABLED=true`, and
  `ORDER_RESOLUTION_POC_SELF_DECISION=false`; reconfirm their actual values.
  Keep the nine case executions below and all applicable security checks.
- Preserve infrastructure, database, identities, permissions, and unrelated
  configuration. Exclude provisioning, direct database maintenance, migrations,
  seeding, grants, identity or RBAC changes, firewall or network changes, real
  data, and POC 2. Application-mediated synthetic case, decision, audit,
  idempotency, and effect records are within the recorded case authorization.
- Use the existing deployment operator for authorized registry, Container Apps,
  and Foundry operations; the existing Foundry project identity for registry
  pull; the hosted runtime identity for its existing `Hosted.Workflow.Invoke`
  API access; and the API's actual database identity. Use the admitted
  shared-policy user for cases.
  Verify effective access; report proven missing roles or scopes without
  granting them. Keep target identifiers and private evidence outside Git.

## Deployment prerequisites

1. Reconfirm the target, isolation, authorization, candidate and permissions.
   The candidate must equal the PR head and pass exact-head CI and the security
   gate before rollout or live testing. Review the required SARIF, OSV, and
   redacted Gitleaks reports and scoped findings dispositions. Stop on critical
   or unclassified findings, verified secrets, failed security-critical checks,
   or missing, stale, failed, or unavailable required evidence.
2. Record current immutable API/web images, revisions, settings, identities,
   secret preservation, hosted version and route, and active cases privately.
   Verify mixed-revision and rollback compatibility, including honoring
   persisted shared decisions, old sessions, and queued effects. Quiesce or
   drain only if authorized.

## Database prerequisite for dependent updates

The following checks block dependent service updates, not independent image
builds. Continue other authorized operations when safe.

Before starting a dependent component, verify base revision `0002`, profile
revisions `0007`-`0009`, and enabled-feature schemas and privileges against
the API's actual database role. With the recorded flags enabled, inspect demo
`0010`, tool-event `0011`, and hosted-tool `0012`; validate demo access. Use
`inspect-existing`, `inspect-tooling`, `inspect-hosted-tools`, and `validate-demo`
from the generated project's migration module and its
[inspection procedure](../profiles/order-resolution/overlay/docs/order-resolution.md#verification-assets-and-current-integration-limits).
Set `ORDER_RESOLUTION_RUNTIME_DATABASE_ROLE` to the verified API role for
`validate-demo`. The inspectors alone do not prove that role's privileges;
verify required access with an authorized role-aware, read-only check.
Diagnose failed connections and schema checks without assuming a missing role.

## Deployment

1. Generate from the verified candidate and build the three selected
   components without uncommitted source inputs. Record
   source, build inputs, image digests, and deployed revisions or hosted version.
   Link the candidate to its image digest with verifiable build records; stop
   the affected rollout if that traceability is unverified. Report trust limits;
   a digest alone does not establish independent provenance. Historical
   image-reuse gaps do not block these new builds. If reuse is later selected
   and authorized, verify independent provenance, deployed identity,
   compatibility, and security evidence.
2. Use the generated
   [journaled publisher](../scripts/foundry/publish_order_resolution_hosted.py)
   for the hosted image. Supply the selected project, agent, operation ID,
   private journal, `FOUNDRY_PROJECT_ENDPOINT`, `FOUNDRY_PROJECT_ID`,
   `SOURCE_REVISION`, `DEPLOYMENT_REVISION`, model, API settings, and the
   existing hosted-tool flag through its documented interface. Build its
   non-root `linux/amd64` context and use an immutable digest. Set
   `--image-reference` to the digest and
   `--expected-route-version` to the prior concrete serving version. Fix its
   `FixedRatio` route at 100% only if authorized; verify it before and after
   create. Verify existing pull and runtime access. Reconcile unknown writes
   before retry.
3. Update the API and web to their selected digests. Verify the hosted version
   is active, its callback base ends in `/api/internal/hosted/v1`, and its
   identity has existing access before any authorized promotion. Recheck the
   old route, promote only within authorization, and verify the resulting route
   and preserved endpoint settings. Compare service snapshots after each update.

Preserve the web's Entra build settings and HTTPS API upstream, the database
`verify-full` connection, and the image-owned `SSL_CERT_FILE`. Set actual
source and deployment revision metadata only within the recorded authorization.

## Application-testing prerequisites

- After deployment, verify health, actual revisions and configured digests,
  hosted version and route, runtime access, and preserved settings. Configured
  image metadata alone does not prove the running image.
- Verify the actor's server-side `Workflow.User` admission and effective
  `workflow.read`, `workflow.write`, and `workflow.approve` scopes. Before
  shared submissions, demonstrate denial of unauthenticated and unadmitted
  actors, missing or invalid scopes, and unauthorized non-shared-case access
  and decisions, with no protected effect. Use authorized synthetic actors and
  a suitable non-shared case.
- Apply POC-04/07 to exposed protected tool boundaries: demonstrate applicable
  allow and deny paths without unauthorized disclosure or effect. Apply POC-08
  role checks where required. Verify hosted workload and human/case/session
  binding; a no-summary no-call does not create that binding or prove denial.
  Confirm authorization for the invocation and any synthetic receipt or event.
  Stop affected checks if authorization or binding is missing; continue
  independent authorized checks.
- Establish authorized case snapshots, effect counts, and a same-key replay
  interface. The live acceptance driver additionally requires
  `Acceptance.Operator`, `workflow.read`, and matching supplied revisions;
  those are driver constraints, not a substitute for provenance. Use another
  authorized independent verification path if sufficient. Repeated UI clicks
  do not prove same-key replay.

## Acceptance and evidence

Run these nine executions using the
[canonical cases](../scenarios/order-resolution/golden-cases.json):

| Execution | Expected result |
| --- | --- |
| ORS-001 | Complete the low-risk $7.90 refund once. |
| ORS-002 | Pause before the $18.50 refund; the admitted submitter approves and one effect completes. |
| ORS-003 | Pause before replacement; the admitted submitter rejects, escalation follows, and no effect occurs. |
| ORS-004 | Replay the same key before and after completion; return the original result with one effect. |
| ORS-006 | Missing policy evidence fails explicitly with no effect. |
| ORS-007 | Conflicting policy evidence fails explicitly with no effect. |
| ORS-008, three executions | Digest-invalid, expired, and non-applicable evidence each fail explicitly with no effect. |

Use [independent project acceptance](../profiles/order-resolution/README.md#maturity-evidence)
to compare every case and applicable denial with its expected business and
technical outcome, including the ORS-008 aggregate. Record native pauses,
decisions and audit, case state, claims, effects, terminal counts, and authorized
event replay and cursor behavior. Record source, environment, deployed
revisions, digests, verifier and independence limits.
Capture sanitized telemetry and preview queries before execution; report
browser-to-API correlation and Foundry portal visibility separately. Use the
designated Edge test profile only on the authorized application origin, not
the Foundry portal. Report functional, security, evaluation, and telemetry
results as passed, failed, blocked, or unverified.

ORS-005 recovery and distinct-reviewer ORS-009 are not selected unless an
applicable gate requires them. Fault injection and its stronger provenance
requirements apply only if that workflow is selected. Issues #65 and #66 retain
their scoped dispositions; a no-summary run does not prove model/tool execution
or production readiness. Current live results remain unverified.
