---
name: azure-poc-deploy
description: Deploy and verify the Order Resolution development POC on existing Azure resources. Use when explicitly asked to deploy this POC or run its Azure end-to-end scenarios without provisioning infrastructure.
---

# Azure Order Resolution POC operations

Use this skill only for the existing-resource development POC or its authorized
synthetic tests. The task plan selects operations, dependencies, and checks.
Run selected operations and required checks. Add any newly required operation
to the plan and verify its authorization before execution. Reuse authorization
within its recorded scope; obtain authorization for uncovered work. A plan,
checkpoint, or green check does not authorize a write. Stop and report conflicts
with higher-priority requirements or actual permission, safety, and technical
failures.

Prioritize the smallest authorized end-to-end synthetic cycle on the current
CI-validated candidate. Defer non-blocking refinements; do not make historical
unknowns or aspirational checks new gates unless needed to prevent an immediate
safety, security, or data-integrity risk. Preserve existing explicit safeguards.

Do not provision infrastructure or use `azd provision`. The hosted agent is not
an `azure.ai.agent` service in this project's `azure.yaml`; publish it with the
journaled publisher below, not generic `azd deploy`. The broad
`scripts/azure/deploy.ps1` changes provisioning and Entra/RBAC;
`scripts/azure/migrate.ps1` changes firewall rules and grants. Neither is an
existing-resource-only adapter. Do not modify Azure Policy, firewall, network,
Entra configuration, managed identities, or unrelated resources under this
scope.

## Preflight

1. Match the tenant, subscription, resource identities, approval mode, and
   permissions to the scoped authorization. Use only the authorized existing
   registry, database, Foundry project and agent, and Container Apps. Resource
   visibility or ARM permissions alone do not prove data-plane access. Do not
   expand runtime privileges.
2. Before rollout or live synthetic work, confirm the candidate matches the PR
   head and has passing exact-head CI and the
   [security gate](../../../docs/azure-foundry/application-security.md#github-and-application-security-gate).
   Read the retained SARIF, OSV, and redacted Gitleaks reports for that SHA.
   Record non-blocking findings, dispositions, owners, and follow-up. Stop on
   missing, stale, failed, or unavailable required evidence; a green threshold,
   local fixture, or model-review verdict is not a complete gate.
3. Build selected new components from that candidate. Reuse an unchanged
   component at its own build revision only after independently verifying its
   source-to-image provenance, immutable digest, deployed app revision or
   hosted version and route, compatibility, and applicable security evidence.
   Compare generated context, dependencies, base images, build configuration,
   interfaces, and runtime dependencies with the candidate. A configured
   revision, digest, source diff, journal, or CI result alone proves neither
   provenance nor compatibility. Retain stricter applicable provenance gates.
4. For affected database-backed components, inspect schema and the actual
   runtime role, even when no migration is selected. Follow
   [database checks](#database-checks-and-conditional-migrations). Stop on
   drift, checksum mismatch, insufficient access, missing evidence, or an
   uncertain outcome. Do not start a dependent component until its required
   schema layers validate.
5. Record actual component revisions, evidence, and compatibility. Privately
   retain operation checkpoints and journals without credentials or tokens.
   Coordinate one writer and reconcile unknown writes before retry.

## Approval modes and identities

Select and record the policy before a write. Do not infer it from a flag,
fall back between modes, or mix their authorization rules. Keep
`ORDER_RESOLUTION_POC_SELF_DECISION=false`. Never create legacy self-decision
grants.

- **`assigned_reviewer`** is the strict default. The requester and reviewer
  are distinct authenticated Entra accounts. Preserve the assigned-reviewer
  policy, applicable reviewer sign-in/MFA, platform permissions, and audited
  decision. Two accounts run by one person are not independent human oversight.
- **`app_users`** is opt-in only for an explicitly authorized, isolated
  synthetic-development environment. The approved policy requires
  server-verified `Workflow.User` admission and all delegated scopes:
  `workflow.read`, `workflow.write`, and `workflow.approve`. An admitted user
  may submit and decide a shared case, including their own. Login or tenant
  membership alone is not admission. This grants no authority over a non-shared
  case and does not change strict or production policy. Before shared
  submissions, prove mixed-revision safety or use an authorized quiesce/drain
  as described in the
  [approval-mode boundary](../../../profiles/order-resolution/overlay/docs/order-resolution.md#planned-approval-modes).
  Verify the applicable admission and denial checks in the plan; stop affected
  submissions if they cannot be established.

### Conditional reviewer preparation

Prepare a reviewer only when selected or required for strict-mode work and
covered by identity authorization. Read the target tenant, API registration,
requester, reviewer, and existing permissions first. Require independent human
review and independent verification of nonproduction isolation by default.
For this synthetic POC only, the owner of a personal, single-operator, isolated
nonproduction tenant may record an **owner-attested** isolation assertion.
It is not independent verification and does not apply to shared or production
tenants or workflows requiring two people.

Use the [reviewer reconciler](../../../profiles/order-resolution/overlay/docs/order-resolution.md#optional-generic-development-reviewer)
and its private journal to create or adopt one dedicated test member and assign
only the existing API `Workflow.Approver` role. Inspect actual user, assignment,
and journal state before retrying an ambiguous write. Preserve existing passwords,
application settings, other project assignments, and tenant policy. An offline
preview is not a tenant diff; review any broad existing Graph permissions.
If a new-user password requires a terminal and the agent has no interactive
TTY, the operator enters it in a trusted terminal; never collect or pipe it.

Use a separate isolated reviewer browser profile. Pause for the user to complete
first sign-in, password change, and MFA. Do not inspect browser storage or
extract tokens. Record confirmation as an assertion, not independent MFA proof.
Recheck target, candidate, assignment, permissions, and authorization before
resuming. Reuse on another project requires an explicit assignment there.

## Database checks and conditional migrations

Use existing authorized database access to inspect the exact candidate's base
and profile revisions. Match the checked role to the API's actual database
identity; inspection alone does not prove its privileges. API MCP startup
validates demo and tool-event schemas. If hosted tools are enabled, it also
validates hosted-tool schema and runtime role, even for no-summary flows.
Do not reapply compatible revisions or use a schema owner for ordinary case
writes. Synthetic seeding requires its own applicable authorization.

Run the relevant read-only inspections from the generated `backend` directory:

```text
python -m app.order_resolution.migrations inspect-existing
python -m app.order_resolution.migrations inspect-tooling
python -m app.order_resolution.migrations inspect-hosted-tools
```

Only when migration is selected, needed, and authorized, coordinate writers
and use the existing schema owner, the exact candidate's manifests, verified
TLS, bounded connection timeout, and `MIGRATION_DATABASE_URL`. Provide
short-lived credentials only to the invoking process, never in the URL, command
history, journal, or logs. Set `ORDER_RESOLUTION_RUNTIME_DATABASE_ROLE` to the
verified existing API role for commands that require it.

1. Read `alembic_version` and verify candidate base head `0002`. Only from
   `0001`, run `python -m app.infrastructure.migrations upgrade`.
2. After reviewing `inspect-existing`, run
   `python -m app.order_resolution.migrations upgrade-existing --confirm-authorized`
   only for needed and authorized `0007`-`0009`. It checks pinned SQL and
   runtime privileges and applies missing revisions transactionally.
3. After `0009`, inspect tooling. If `0010` is needed and authorized, run
   `python -m app.order_resolution.migrations upgrade-demo --confirm-authorized`.
   Run `python -m app.order_resolution.migrations validate-demo` against the
   actual runtime role even if `0010` was already present. The upgrade commits
   before this separate privilege check; on failure, stop and inspect state.
4. If `0011` is needed and authorized, run
   `python -m app.order_resolution.migrations upgrade-tool-events --confirm-authorized`,
   then inspect tooling again.
5. After `0010` and `0011`, inspect hosted tools separately. If `0012` is needed
   and authorized, run
   `python -m app.order_resolution.migrations upgrade-hosted-tools --confirm-authorized`.
   Its schema, function, and runtime-role checks are transactional.

These scoped migrations use bounded lock and statement timeouts; they do not
change firewall rules, grants, identities, or roles. Do not add grants on
validation failure. If a layer fails or a write is ambiguous, stop and
reconcile the actual state before any authorized retry. Do not downgrade or
repeat an uncertain write. Local migration tests do not prove live access.

## Build and publish

Build only selected API, web, and hosted images. Preserve web Entra build
settings and its HTTPS API upstream. Push only to the authorized registry.
Compare each push digest with registry manifest metadata and use immutable
digest references. A local image ID, digest, or producer metadata alone does
not prove source-to-image or deployed-runtime provenance.

### Publish a hosted agent

Use the generated `scripts/foundry/publish_order_resolution_hosted.py` with the
explicit project endpoint and resource ID, agent, operation ID, private
journal, and runtime inputs: `FOUNDRY_PROJECT_ENDPOINT`,
`AZURE_AI_MODEL_DEPLOYMENT_NAME`, `APPLICATIONINSIGHTS_CONNECTION_STRING`,
`SOURCE_REVISION`, `DEPLOYMENT_REVISION`, `ORDER_RESOLUTION_API_ENDPOINT`,
`ORDER_RESOLUTION_API_SCOPE`, and `ORDER_RESOLUTION_API_TIMEOUT_SECONDS`.
Supply `FOUNDRY_PROJECT_ID` as the project resource ID. Its source archive and
publication identity bind the target, archive, runtime, protocol, entry point,
model, and allowlisted configuration; conflicting reuse fails closed. Do not
put credentials or private data in the archive or container context. The
hosted container receives no PostgreSQL URL, credentials, TLS setting, or
database role.

Before creating a hosted version, record the current concrete serving version
and fix the existing route to that version with one `FixedRatio` rule at 100%,
preserving other endpoint settings. Re-read the route and coordinate one writer:
route checks and create are not atomic. A `draft` flag does not prevent an
`@latest` route from sending traffic to a new release.

For image publication, create an archive and a new context outside the project
using `--archive <zip>` and `--container-context <new-directory>`. Build for
`linux/amd64` with the provided non-root Dockerfile. A credentialless HTTPS
`PYTHON_PACKAGE_INDEX` is allowed; never pass credentials in build arguments.
The Foundry project identity needs existing registry pull access; it is distinct
from the hosted version's runtime identity. The publisher does not push images
or grant access.

Publish the digest reference with `--publish`, `--image-reference`, and
`--expected-route-version` set to the recorded numeric version. The image
publisher checks the fixed route before and after create, during polling, and
after reconciliation reads. For source publication, verify the fixed route
around the create and reconciliation separately; source mode does not accept
the image route argument. Do not substitute an unjournaled create.

The journal lock and unique owner permit only the process that acquired a new
pending claim to send the create. An unsuccessful pre-create route check is
`not_submitted` and may be retried after correction. A lost or ambiguous
create is `unknown`: do not replay it. Reconcile only an authoritative unique
version matching operation ID, publication identity, and archive or image
digest; check and report the fixed route even when listing fails or finds no
match. An acknowledged create may reuse its journal for read-only identity
discovery or `--require-active` polling, not another create.

For an authorized hosted-tool rollout, enable
`ORDER_RESOLUTION_HOSTED_TOOLS_ENABLED=true` only after schema and privileges
validate. Set API-side flags only in the separately scoped API update. Verify
both sides and actual tool execution; publication alone proves neither. Foundry
injects its reserved project and Application Insights variables for image
containers; do not override them.

Before testing or authorized route-only promotion, verify the exact version's
configured image, runtime identity, existing access, `active` state, and
callback base ending in `/api/internal/hosted/v1`. Recheck the old route, then
verify the promoted 100% route and unchanged endpoint settings. A version GET
or `observed_image_reference` is configuration evidence, not proof of the
running image.

## Update and recovery

Before an authorized rollout, privately record the current immutable API/web
images, concrete Foundry route, relevant revision settings, and
secret-preservation results.

Before each selected API or web update, privately snapshot both apps' images,
revisions, identities, configuration, networking, and secret values or
references. Use a reviewed update payload that excludes secret configuration
and identity. Compare after each update without exposing sensitive data; stop
on unexpected changes. For API updates, set actual source and deployment
revisions and, when applicable, the concrete hosted version and exact
policy-approved mode. Set only selected settings. Verify observed digests,
revisions, route, health, and preserved settings. Identity, RBAC, consent,
firewall, network, grants, and unrelated changes need their own authorization;
this rollout does not authorize them.

Preserve the PostgreSQL `verify-full` connection string as one opaque argument
and do not override the image-owned `SSL_CERT_FILE`. On Windows, use the Azure
CLI Python module rather than `az.cmd` when its `&sslrootcert=system` suffix
could be reinterpreted by `cmd.exe`.

Before rollback, review old binary and schema compatibility. Quiesce writers
and account for all sessions, queued effects, grants, and POC case states.
Existing sessions remain bound to their original hosted versions. Zero
incompatible journal rows alone is insufficient; do not rewrite outcomes or
replay effects to make rollback appear safe. Check whether the prior API can
honor a persisted same-actor approval without the legacy grant check, even if
it denies new self-decisions. Migrations `0007` and `0008` are forward-only;
do not automatically downgrade or delete data. `scripts/azure/rollback.ps1`
restores images only, not the Foundry route, API environment, or database.
If compatibility is absent, stop for a separately reviewed and authorized
forward fix or backup recovery with an explicit data-loss assessment.

Preserve authentication, conversation and case bindings, authorization, and
idempotency. Routing alone is not callback authorization. PostgreSQL owns
business state; the framework host owns checkpoints. Never fabricate
checkpoints. Old development sessions or traces need not be preserved merely
for history, but stop for an uncontrolled unauthorized side-effect risk. Do
not add push-to-deploy automation before the authorized synthetic cycle is
observed and triaged.

## Verify selected work

- For a full rollout, run ORS-001, ORS-004, ORS-006, ORS-007, and all
  ORS-008 variants. For narrower work, run the plan's applicable scenarios and
  checks. Use the
  [canonical cases](../../../scenarios/order-resolution/golden-cases.json).
  Record actual authorization, audit, business state, claim, effect, terminal
  counts, and expected versus observed results. Reconcile ambiguous effects.
- When a decision flow is selected or required, use the authorized mode:
  a distinct assigned reviewer for strict cases, or the admitted submitting
  user for shared cases. Verify decision audit, outcome, one synthetic effect,
  and authorized event replay and cursor behavior. Shared-mode denial does not prove the full
  distinct-reviewer ORS-009 oracle.
- A selected full strict-mode rollout, ORS-005, or an applicable recovery gate
  requires a real post-decision interruption and native continuation. The
  existing hosted failure runner cannot perform it; mark it blocked until a
  reviewed, authorized method exists.
- Run selected fault controls only with their required authorization,
  `Acceptance.Operator`, matching revision, and hosted mode. They are
  process-local: live fault execution requires one API replica. Do not change
  configuration without authorization or create effects outside the synthetic
  destination.
- The live acceptance driver needs `Acceptance.Operator`, `workflow.read`, and
  matching supplied source/deployment revisions for case snapshots. Its
  revision check is not component provenance. Use truthful inputs and existing
  authorized identities; do not grant roles or extract tokens to make it pass.
  The UI clears its request key after success, so repeat clicks do not prove
  ORS-004 same-key replay. Use an authorized interface retaining the key; if
  pre-completion replay is missed, mark it unverified.
- No summary means no model or tool call. This is not tool allow/deny evidence.
  Apply the catalog and security gate to exposed boundaries. Test Tools exercises
  isolated rules, not a live workflow or effect.
- For a full rollout or when applicable, run a fresh ORS-001 and inspect
  sanitized Application Insights and authorized non-tab Foundry evidence for
  API, Foundry, hosted, MAF, and callback correlation. Inspect URL-bearing
  dependencies, query strings, and metrics; retain meaningful failures. Display
  KQL before running it. Report unobserved privacy, browser-to-API tracing,
  and Foundry portal visibility separately; telemetry rows do not prove portal
  visibility. Track unresolved findings and dispositions without relabeling them.
- Report functional, security, evaluation, and telemetry results separately,
  with the actual candidate, deployed revisions, image digests, agent version,
  preservation checks, and gaps. Do not infer live or production readiness
  from local tests.

## Live browser authentication

For explicitly authorized synthetic testing, use a user-designated dedicated
Edge test profile only on the authorized application origin. Do not use personal
or production profiles, unrelated tabs, or the Foundry portal. Respect browser
and tool approvals. The user completes authentication, autofill confirmation,
consent, MFA, and recovery prompts. Do not read, copy, mount, export, or import
profile files, passwords, cookies, browser storage, tokens, or credential vaults.
Release claimed user tabs without closing them. Keep actor contexts separate.

Use isolated fixtures for local Playwright. Report signed-out smoke,
authenticated live behavior, and actual isolated Playwright-suite results
separately. Missing strict-mode reviewer authentication blocks only affected
approval/rejection checks, not independent authorized checks.
