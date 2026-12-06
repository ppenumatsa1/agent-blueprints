---
name: azure-poc-deploy
description: Deploy and verify the Order Resolution development POC on existing Azure resources. Use when explicitly asked to deploy this POC or run its Azure end-to-end scenarios without provisioning infrastructure.
---

# Azure Order Resolution POC deployment

Use this workflow only for authorized Order Resolution development operations
on existing resources, including synthetic tests without deployment. Creating
or reviewing this skill does not authorize an operation. Follow applicable
higher-priority instructions and mandatory requirements; if they conflict
with this scope, stop and report the source and the authorization or guidance
change needed. Never relabel a failed or unverified check as passed or mark a
plan Validated without its required validation.

## Deployment authority

This POC does not define the hosted agent as an `azure.ai.agent` service in
`azure.yaml`. The generated project's services are the API and web Container
Apps; the hosted version is published separately by the repository's journaled
publisher. General Foundry `azd deploy` guidance for an `azure.ai.agent`
service is not the deployment procedure for this POC. Use the publisher and
the fixed-route, journal, image provenance, and preservation checks below;
do not substitute an unjournaled deployment.

## Applying this skill to the task

The authorized task plan selects the maturity milestone, operations, changed
components, dependencies, and applicable verification. This skill covers only
the Order Resolution existing-resource POC and authorized synthetic tests; it
is not an infrastructure-provisioning procedure.

- Verify the target, permissions and dependencies for each selected operation.
  Before a rollout or live synthetic scenario, verify the exact candidate and
  required CI and security gates. Read-only evidence collection does not
  establish those gates or authorize a write.
- Perform a migration, image publication, hosted-agent publication, app update,
  reviewer preparation, or live scenario only when the task plan selects it
  and scoped authorization covers it. If a dependency or gate requires an
  unselected operation, update the plan and establish authorization before
  proceeding, or stop. Reuse existing authorization as described in the
  [contributor instructions](../../copilot-instructions.md). Preserve the
  selected operation's prerequisites, permissions, recovery, and validation.
- A selected full rollout uses its full applicable procedure. A narrower task
  uses only applicable steps and checks, recording why others do not apply.
  This does not waive required security, privacy, approval, or evidence checks.
- Do not publish or update an unchanged component unless the authorized task
  or a dependency makes it necessary. Record the reason, actual outcomes, and
  unverified boundaries.

## Mode selection and separately authorized phases

Select and record the approval policy for the isolated development target
before any write. Do not infer the mode from a feature flag, fall back between
modes, or combine their authorization rules. A separately scoped phase may be
covered by an existing authorization; it does not require a repeated approval.

- **`assigned_reviewer` (strict/default).** This remains the default. Reviewer
  preparation below is conditional on this mode and retains its existing
  distinct requester/reviewer, reviewer sign-in/MFA, platform-permission, and
  production requirements. A shared-mode admission or decision is not a
  substitute or bypass for any of those requirements.
- **`app_users` (opt-in shared MVP).** This branch is permitted only for an
  explicitly authorized, isolated synthetic development environment. The
  approved application policy must opt in; each admitted Entra app user must
  present server-validated delegated scopes already authorized for the
  application. Admission is application-level state, not permission to create
  Entra identities or grant/consent scopes. In this mode, an admitted user
  with those scopes may submit and decide any shared-mode case, including a
  case they submitted. This does not grant tenant-wide access, change the
  strict/default policy, or authorize production use. Reviewer-account
  preparation is not required for this branch, but omitting it waives none of
  the branch's rollout gates. Before shared submissions, follow the
  [mixed-revision safeguard](../../../profiles/order-resolution/overlay/docs/order-resolution.md#planned-approval-modes)
  using authorized operations; stop if it cannot be satisfied. This does not
  waive provenance or other gates.

1. **Conditional `assigned_reviewer` reviewer preparation.** For strict/default
   work requiring reviewer preparation, before any relevant write perform a
   read-only check of the target tenant, development API, proposed reviewer
   and existing permissions. By default,
   require independent human review and independent verification of
   nonproduction isolation. A narrow exception allows the owner of a personal,
   single-operator, isolated nonproduction tenant to record an
   **owner-attested** confirmation for this synthetic Order Resolution POC.
   It is an assertion, not independent verification. The exception never
   applies to shared or production tenants or workflows requiring two
   different people; production provisioning is outside this skill. After the
   applicable review and explicit authorization, use the
   [reviewer reconciler](../../../profiles/order-resolution/overlay/docs/order-resolution.md#optional-generic-development-reviewer)
   to create or adopt one dedicated test member and assign only the existing
   Order Resolution API `Workflow.Approver` role. The personal POC owner may
   operate both accounts, but the requester and reviewer must be distinct
   Entra accounts; this is not independent human oversight. Do not modify the
   application, other project assignments, existing reviewer credentials, or
   tenant policy. The offline preview is conditional and is not a tenant
   diff. Record only non-secret target bindings and journal status privately,
   then open Studio in an isolated reviewer browser profile and pause for the
   user to complete first sign-in and MFA. Do not inspect browser storage or
   extract tokens. Record the user's confirmation as an assertion, not
   independent MFA proof. When the agent has no interactive TTY, the operator
   runs new-user password entry in their own trusted terminal; never collect
   or pipe the password.
2. **Existing-resource Azure rollout and synthetic test.** For
   `assigned_reviewer`, resume reviewer-dependent work only after the
   applicable reviewer confirmation;
   for `app_users`, resume only after confirming the isolated synthetic target,
   the approved opt-in policy and existing delegated-scope authorization.
   Both paths require exact-head CI and security gates for selected rollout
   and live synthetic work. Each selected operation must be covered by
   applicable scoped authorization; one existing approval may cover multiple
   operations within its recorded limits. Recheck the target and journal;
   never repeat an ambiguous write. Follow the safeguards and
   execution steps below. Reviewer preparation is conditional, not a bypass
   of the `app_users` gates. Neither path authorizes identity or RBAC changes
   during the Azure rollout.

The existing `scripts/azure/deploy.ps1` provisions and changes Entra/RBAC;
`scripts/azure/migrate.ps1` changes firewall rules and grants. Neither is an
existing-resource-only rollout command. Do not invoke either for this phase.
The [closeout runbook](../../../docs/azure-foundry/hosting.md#pr-62-resumable-distinct-identity-closeout)
describes the historical strict-mode handoff and conditional migration and
rollback procedures; the active plan records current blockers.

Rollout and live synthetic work are blocked unless their required security
gate is available and passes for the exact candidate SHA; do not treat local
fixtures, a missing result, or a model-review verdict as a pass. This does not
waive existing critical or security-critical checks or any safeguards below.
See the [security gate](../../../docs/azure-foundry/application-security.md#github-and-application-security-gate).

## Azure rollout scope and safeguards

- Use only the authorized existing subscription, registry, PostgreSQL database,
  Foundry project and agent, and Container Apps. Never run `azd provision`,
  provision infrastructure, or modify Azure Policy, firewall rules, networking,
  Entra configuration, managed identities, or unrelated resources.
- Preserve existing Container Apps secrets and references; never print or log
  their values, credentials, or tokens. Do not create self-decision grants.
  `assigned_reviewer` keeps self-approval disabled and requires distinct
  authenticated requester and reviewer identities with an audited decision.
  Only the explicitly opted-in `app_users` synthetic-development branch allows
  an admitted, scope-validated user to decide their own shared-mode case; it
  must not change `assigned_reviewer` behavior.
- Old development sessions and traces are disposable; their preservation or
  historical cleanup is not a rollout prerequisite. Preserve existing
  authentication, conversation and case bindings, authorization, and
  idempotency; routing new traffic alone is not a callback authorization
  boundary. Follow the [state boundary](../../../docs/azure-foundry/hosting.md#runtime-and-state-boundary):
  PostgreSQL owns business state and the framework host owns checkpoints.
  Never fabricate checkpoints; stop for an actual uncontrolled unauthorized
  side-effect risk.
- Track unresolved policy findings and their approved dispositions in the
  active plan and issue records. Do not claim a finding passed or changed,
  waive a required safeguard, or expand the approved networking scope.
- Do not add push-to-deploy automation before the authorized synthetic cycle
  is observed and triaged.

## Live browser authentication

For explicitly authorized synthetic POC testing, use a user-designated,
dedicated Edge test profile and its existing app sign-in or browser-managed
saved credentials only through the browser on the authorized application
origin. Do not use personal or production profiles, unrelated tabs, or the
Foundry portal under this exception. Respect native browser and tool approvals.
The user completes authentication, autofill confirmation, consent, MFA, and
recovery prompts. Do not read, copy, mount, export, or import browser profile
files, passwords, cookies, browser storage, tokens, or credential vaults.
Release claimed user tabs without closing them. Keep actor contexts separate
and preserve existing authorization and distinct-reviewer safeguards.

Local credential-free Playwright tests remain isolated. Report live browser
automation separately from an actual isolated Playwright-suite result.

## Execute

1. **Verify the target and candidate.** Confirm the subscription and all
   existing resource identities against the user's authorization. Verify the
   intended candidate SHA matches the PR head and passing exact-head CI and
   security-gate results. Newly built components must use that candidate.
   An unchanged component may be reused at its own build revision only when
   its source-to-image provenance and immutable digest are independently
   verified, together with its deployed app revision or hosted version and
   route. Compare the relevant build inputs, including generated context,
   dependencies, base images and build configuration, with the candidate;
   verify affected interfaces, runtime dependencies and applicable security
   evidence. Record the actual component revisions, evidence and compatibility
   assessment. A configured revision, digest, source diff or CI result alone
   does not establish image provenance or compatibility. Stop the affected
   operation if required evidence is missing, stale, failed, mismatched or
   unverified. Preserve any stricter applicable single-revision or
   independent-provenance gate; this reuse procedure does not waive it.
   Confirm required Azure permissions and, for affected database operations,
   database permissions without expanding runtime API privileges. Read
   the retained SARIF, OSV and redacted Gitleaks reports for that exact SHA;
   record every non-blocking finding with disposition, owner and follow-up
   before rollout. A green critical-threshold gate does not mean there were
   zero lower-severity findings. For affected database-backed components,
   inspect migration state, schema and the actual runtime role and verify
   candidate compatibility using the
   [migration procedure](../../../docs/azure-foundry/hosting.md#phase-2-one-existing-resource-rollout-and-verification).
   Apply only migrations required by the candidate and covered by authorization.
   Do not start a dependent component until both migration layers and the
   selected feature schemas validate at their reviewed heads. Stop on missing
   evidence, checksum mismatch, schema drift, insufficient privileges or an
   uncertain outcome; inspect actual state before any authorized retry.
2. **Publish immutable images when in scope.** Build any selected new API, web
   and hosted-agent images from that exact candidate; reuse unchanged
   components only after the checks above. For web changes, preserve its Entra
   build settings and HTTPS API upstream. Push only to the existing authorized
   registry, compare push digests with registry manifest metadata, and use
   digest references rather than mutable tags. Do not treat a local image ID
   as a registry digest or a digest alone as proven build provenance.
3. **Publish and pin the hosted agent when in scope.** Read the existing agent
   route and serving version, then follow the runbook's
   [fixed-route, journaled publication and recovery procedure](../../../docs/azure-foundry/hosting.md#opt-in-image-based-publishing).
   Verify the configured image, callback, identity, access and active state
   before an authorized promotion. Do not hard-code a historical version or
   replay an ambiguous publish.
4. **Update selected apps when in scope.** Before each scoped API or web
   update, privately snapshot both apps' secret values or references,
   identities, configuration, networking, and unrelated settings. Use a
   verified update payload that
   excludes secret configuration and identity. Immediately compare after each
   update without exposing sensitive data; stop on unexpected changes. When
   updating the API, set its concrete hosted version, source/deployment
   revision, and the exact policy-approved approval mode. Both modes keep
   `ORDER_RESOLUTION_POC_SELF_DECISION=false`; an explicitly approved
   `app_users` decision uses the shared policy, not the legacy flag. Do not
   enable an unapproved mode. The shared branch must use its policy-pinned
   opt-in and existing authorization configuration without changing Entra
   identities, grants, roles, or platform permissions. Verify applicable
   observed image digests, revisions, route, health, and preserved settings.
5. **Verify telemetry independently of browser checks.** For a full rollout,
   or when required for the scoped verification, run a fresh ORS-001 and
   inspect sanitized Application Insights and available, authorized
   non-tab Foundry evidence for connected API, Foundry, hosted, MAF, and
   callback spans. Check URL-bearing dependency fields and metrics for paths
   and query strings, retain meaningful failures and metrics, and report
   unverified signals separately. Display each KQL query before running it.
   Do not equate Application Insights rows with Foundry portal visibility.
   For narrower scopes, perform the applicable required telemetry and privacy
   checks and identify unobserved boundaries. Track unresolved privacy
   findings and dispositions in the active plan and existing issues; keep
   them failed or unverified as applicable, never passed, and retain all
   critical and security-critical safeguards.
6. **Verify UI and remaining synthetic cases.** Use isolated Playwright
   sessions for local verification. For authorized live verification, use
   isolated sessions or the scoped dedicated test-profile exception above.
   Only use explicitly authorized authentication and record signed-out smoke separately
   from authenticated behavior. Missing distinct requester/reviewer
   authentication blocks only affected `assigned_reviewer` approval/rejection
   checks, not independent authorized checks. For a full rollout, execute
   ORS-004, ORS-006, ORS-007, and all ORS-008 variants with authorized
   identities. For narrower scopes, run the applicable scenarios and required
   security and evidence checks in the authorized plan. If a driver limitation
   prevents a selected check, stop that check and use a supported authorized
   alternative or obtain authorization for any needed code and deployment
   change. Do not weaken `assigned_reviewer` authorization or use self-approval
   as a substitute for the explicit `app_users` opt-in. Capture sanitized
   actual API responses, database evidence, Foundry execution traces, and
   individual outcomes. When `app_users` behavior is in scope or required,
   verify live synthetic behavior for an admitted user with the required
   delegated scopes, an unadmitted user, and
   missing or invalid scopes; confirm the admitted user can submit and decide
   a shared-mode case they submitted, and verify that `app_users` alone does
   not authorize a non-shared case. Record observed authorization outcomes
   without using real user
   or business data. For `assigned_reviewer`, preserve the distinct
   requester/reviewer and reviewer sign-in/MFA checks above. When the decision
   flow is required by scope or a gate, perform it only when covered by scoped
   authorization: in `assigned_reviewer`, submit a fresh approval-required
   synthetic case as the requester, then approve as the
   assigned reviewer. In `app_users`, submit a fresh shared-mode case and
   decide it as the same admitted user. For each applicable mode, check the
   decision audit, actual business outcome, single synthetic
   effect and authorized event replay. Record separately whether
   browser-to-API-to-Foundry correlation is actually observed. When `ORS-005`
   is required, the existing failure runner does not implement its interruption;
   report it blocked rather than treating a completed response as recovery.
   Mark other missing evidence unverified and do not infer the full `ORS-009`
   oracle from self-denial or any single authorization result.

   The existing live acceptance driver requires an `Acceptance.Operator` with
   `workflow.read` for case snapshots, even in `app_users`, and requires its
   supplied source and deployment revisions to match. This driver check does
   not verify each component's provenance. Use truthful inputs and existing
   authorized identities; do not grant roles or extract browser tokens to make
   it pass. A successful UI submission clears its request key, so ordinary
   repeated clicks do not prove ORS-004's same-key pre- and post-completion
   replay. Use an authorized interface that retains the key; if the
   pre-completion boundary is missed, report it unverified. The Test Tools
   panel exercises isolated rules, not a live workflow or effect.

   With no summary intent, the tool stage makes no model or tool call. A
   no-call is not evidence of protected tool authorization; apply the
   catalog and any security gate to exposed boundaries without changing
   their applicability or acceptance criteria.

Stop for actual permission, safety, or technical failures. Report the exact
failure, evidence, and minimum corrective action; do not silently retry
ambiguous side effects. Report applicable deployed revisions, image digests,
agent version, secret-preservation results, each case outcome, and remaining
gaps. Do not infer production readiness from a development POC.

## References

- `docs/azure-foundry/hosting.md` describes the existing image publisher,
  fixed-route precondition, and ambiguous-operation recovery.
- `profiles/order-resolution/overlay/backend/tests/live_acceptance.py` and the
  canonical Order Resolution scenarios define the live evidence and cases.
- Consult Microsoft Learn for current
  [Container Apps secret](https://learn.microsoft.com/azure/container-apps/manage-secrets)
  and [revision](https://learn.microsoft.com/azure/container-apps/revisions)
  behavior. For additional documentation, use Microsoft Learn MCP search,
  fetch, or code-sample search. If unavailable, use `npx @microsoft/learn-cli`
  with `search`, `fetch`, or `code-search`, respectively.
