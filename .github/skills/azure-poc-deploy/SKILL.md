---
name: azure-poc-deploy
description: Deploy and verify the Order Resolution development POC on existing Azure resources. Use when explicitly asked to deploy this POC or run its Azure end-to-end scenarios without provisioning infrastructure.
---

# Azure Order Resolution POC deployment

Use this workflow only for an explicitly authorized development deployment.
Creating or reviewing this skill does not authorize deployment. Follow applicable
higher-priority instructions and other mandatory requirements; if they
conflict with this existing-resource-only scope, stop and report the exact
source and the authorization or guidance change needed. Never relabel a failed
or unverified check as passed or mark a plan Validated without its required
validation.

## Deployment authority

This POC does not define the hosted agent as an `azure.ai.agent` service in
`azure.yaml`. The generated project's services are the API and web Container
Apps; the hosted version is published separately by the repository's journaled
publisher. General Foundry `azd deploy` guidance for an `azure.ai.agent`
service is not the deployment procedure for this POC. Use the publisher and
the fixed-route, journal, image provenance, and preservation checks below;
do not substitute an unjournaled deployment.

## Two separately authorized phases

1. **Reviewed Entra reviewer preparation.** Before any write, perform a
   read-only check of the target tenant, development API, proposed reviewer
   and existing permissions. By default, require independent human review and
   independent verification of nonproduction isolation. A narrow exception
   allows the owner of a personal, single-operator, isolated nonproduction
   tenant to record an **owner-attested** confirmation for this synthetic
   Order Resolution POC. It is an assertion, not independent verification.
   The exception never applies to shared or production tenants or workflows
   requiring two different people; production provisioning is outside this
   skill. After the applicable review and explicit authorization, use the
   [reviewer reconciler](../../../profiles/order-resolution/overlay/docs/order-resolution.md#optional-generic-development-reviewer)
   to create or adopt one dedicated test member and assign only the existing
   Order Resolution API `Workflow.Approver` role. The personal POC owner may
   operate both accounts, but the requester and reviewer must be distinct
   Entra accounts; this is not independent human oversight. Do not modify the
   application, other project assignments, existing reviewer credentials, or
   tenant policy.
   The offline preview is conditional and is not a tenant diff. Record only
   non-secret target bindings and journal status privately, then open Studio
   in an isolated reviewer browser profile and pause for the user to complete
   first sign-in and MFA. Do not inspect browser storage or extract tokens.
   Record the user's confirmation as an assertion, not independent MFA proof.
   When the agent has no interactive TTY, the operator runs new-user password
   entry in their own trusted terminal; never collect or pipe the password.
2. **Existing-resource Azure rollout and synthetic test.** Resume only after
   that confirmation, exact-head CI and separately scoped Azure, migration and
   synthetic-test authorization. Recheck the target and journal; never repeat
   an ambiguous write. Follow the safeguards and execution steps below. The
   reviewer phase is the sole Entra exception and does not authorize identity
   or RBAC changes during the Azure rollout.

The existing `scripts/azure/deploy.ps1` provisions and changes Entra/RBAC;
`scripts/azure/migrate.ps1` changes firewall rules and grants. Neither is an
existing-resource-only rollout command. Do not invoke either for this phase.
The [closeout runbook](../../../docs/azure-foundry/hosting.md#pr-62-resumable-distinct-identity-closeout)
describes the safe handoff, current blockers and rollback boundaries.

The planned GitHub scanning and application security gate is backlog for the
next iteration; it has not passed and no model-review verdict exists. This
does not waive existing critical or security-critical checks or any safeguards
below. See the [security gate backlog](../../../docs/azure-foundry/application-security.md#planned-github-and-application-security-gate).

## Azure rollout scope and safeguards

- Use only the authorized existing subscription, registry, PostgreSQL database,
  Foundry project and agent, and Container Apps. Never run `azd provision`,
  provision infrastructure, or modify Azure Policy, firewall rules, networking,
  Entra configuration, managed identities, or unrelated resources.
- Preserve existing Container Apps secrets and references; never print or log
  their values, credentials, or tokens. Keep self-approval disabled and do not
  create self-decision grants to run the selected cases. Approval and rejection
  require distinct authenticated requester and approver identities and an
  audited decision.
- Old development sessions and traces are disposable; their preservation or
  historical cleanup is not a rollout prerequisite. Preserve existing
  authentication, conversation and case bindings, authorization, and
  idempotency; routing new traffic alone is not a callback authorization
  boundary. Stop for an actual uncontrolled unauthorized side-effect risk.
- Track the nine unresolved Azure Policy audit findings in
  [issue #65](https://github.com/ppenumatsa1/agent-blueprints/issues/65),
  including the PostgreSQL TLS reporting discrepancy. Defer private networking
  changes; do not claim the findings passed or changed. Keep the PR draft and
  unmerged.

## Execute

1. **Verify the target and candidate.** Confirm the subscription and all
   existing resource identities against the user's authorization. Verify the
   intended commit SHA matches the PR head, the source used to build, and the
   exact-head CI results. Confirm required Azure and database permissions
   without expanding runtime API privileges. Read the database migration state
   and schema; if required migrations are absent, apply only the authorized
   forward migrations `0007` and `0008` using the generated profile's
   `inspect-existing` and separately authorized `upgrade-existing` migration
   actions. They use bounded lock and statement timeouts without firewall
   or grant changes; the latter checks the existing runtime role before
   commit. Stop on schema drift, insufficient privileges or an uncertain
   result and inspect the actual state before any forward retry.
2. **Publish immutable images.** Build or verify the API, web, and hosted-agent
   images from that exact candidate. Preserve the deployed web's Entra build
   settings and HTTPS API upstream. Push only to the existing authorized
   registry, compare push digests with registry manifest metadata, and use
   digest references rather than mutable tags. Do not treat a local image ID
   as a registry digest or a digest alone as proven build provenance.
3. **Publish and pin the hosted agent.** Read the existing agent route and
   serving version. Before publication, keep the current concrete serving
   version fixed at 100%, replacing `@latest` if necessary, preserving other
   endpoint settings and coordinating writers. Do not hard-code a historical
   version. Use the repository's journaled publisher and verify the new
   version's configured image, callback base ending in
   `/api/internal/hosted/v1`, identity, access, and active state. Do not replay
   an ambiguous publish. Confirm the new version has the existing required
   access without changing identities or Entra assignments. Only after these
   checks, promote the authorized version with a route-only update and verify
   the new 100% route and unchanged endpoint settings.
4. **Update existing apps.** Before each scoped API or web update, privately
   snapshot both apps' secret values or references, identities, configuration,
   networking, and unrelated settings. Use a verified update payload that
   excludes secret configuration and identity. Immediately compare after each
   update without exposing sensitive data; stop on unexpected changes. Set
   the API's concrete hosted version, source/deployment revision, and
   `ORDER_RESOLUTION_POC_SELF_DECISION=false`. Verify the observed image digests,
   revisions, route, health, and preserved settings.
5. **Verify telemetry independently of browser checks.** Run a fresh ORS-001
   and inspect sanitized Application Insights and available, authorized
   non-tab Foundry evidence for connected API, Foundry, hosted, MAF, and
   callback spans. Check URL-bearing dependency fields and metrics for paths
   and query strings, retain meaningful failures and metrics, and report
   unverified signals separately. Display each KQL query before running it.
   Do not equate Application Insights rows with Foundry portal visibility.
   The user deferred the unresolved SDK privacy follow-up in
   [issue #66](https://github.com/ppenumatsa1/agent-blueprints/issues/66) for
   the synthetic-only development POC. Keep it failed or unverified as
   applicable, never passed; use the existing issue and retain all critical
   and security-critical safeguards.
6. **Verify UI and remaining synthetic cases.** Use isolated Playwright
   sessions for local and authorized live verification. Do not open, claim,
   or inspect the user's tabs or use their browser state. Only use
   explicitly authorized authentication and record signed-out smoke separately
   from authenticated behavior. Missing distinct requester/reviewer
   authentication blocks only the affected human approval/rejection checks,
   not independent authorized checks. Execute ORS-004, ORS-006, ORS-007, and
   all ORS-008 variants with authorized identities. If the driver
   unnecessarily requires a separate
   reviewer for these non-approval cases, narrowly fix it and run affected
   tests; do not weaken authorization or enable self-approval. Capture
   sanitized actual API responses, database evidence, Foundry execution
   traces,    and individual outcomes. First submit a fresh approval-required synthetic
   case as the requester, then approve as the assigned reviewer. Check the
   decision audit, actual business outcome, single synthetic effect and
   authorized event replay. Record separately whether browser-to-API-to-Foundry
   correlation is actually observed. The existing failure runner does not
   implement the required `ORS-005` interruption; report it blocked rather
   than treating a completed response as recovery. Mark other missing evidence
   unverified and do not infer the full `ORS-009` oracle from self-denial.

Stop for actual permission, safety, or technical failures. Report the exact
failure, evidence, and minimum corrective action; do not silently retry
ambiguous side effects. Report deployed resource revisions, image digests,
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
