---
name: azure-poc-deploy
description: Carry out selected Azure POC operations on existing resources, including builds, publishing, database checks, deployment and verification.
---

# Azure POC operations

Follow the [contributor workflow](../../../AGENTS.md). Use these procedures
only for operations and dependencies selected by an approved task plan.
Follow the selected Golden Path's deployment guide for targets, commands,
project-specific prerequisites, and recovery. The
[catalog](../../../factory/docs/blueprint-catalog.md#golden-path-entry-points)
indexes project-owned deployment guides. Use the documented interfaces and
inspect their side effects before invocation. If an operation or dependency
is missing from the plan, update the plan and confirm scoped authorization
before doing it; this skill does not provision or supply fallback tooling.

## Preflight

- Match tenant, subscription, targets, identities, and planned operations to
  scoped authorization. Management-plane visibility does not prove data-plane
  access.
- Identify prerequisites and approvals required by the selected policy, plan,
  cases, implementation, and applicable contracts. Verify required
  prerequisites before dependent operations; do not import gates from
  unselected maturity policies. A local fixture is not live evidence.
- Record the state needed for the selected operation or its implementation
  dependencies; keep credentials out of evidence.

## Approval modes and identities

Use the plan's approval mode; do not infer or switch modes. Preserve
server-side admission and decision authorization for each action, bound to
the validated actor, request, and case. Do not trust caller or model claims
of authority. When the selected mode, case, and policy permit the same
authorized person and identity to submit and review, do not require a
separate reviewer.

Prepare a reviewer only when selected and authorized, using the selected
project's documented procedure. Two accounts controlled by one person do
not prove independent human review. The user completes credentials and
MFA in a trusted interface.

## Database checks and conditional migrations

When database inspection is selected or required by the implementation, use
the project's documented read-only inspector, not a migration or seed
command that can change firewall rules, schema, data, or grants.
Compare the schemas, enabled features, and actual runtime role privileges
required by that inspection. Administrator access or successful TLS alone
does not prove runtime privileges. Stop dependent operations when an actual
required schema or privilege is missing.

Migrate or seed only when selected, needed, and authorized for that operation.
Use the project's migration procedure, a scoped migration identity, verified
TLS, bounded timeouts, and candidate-specific migration inputs. Do not
reapply compatible migrations, add unapproved grants, or use an elevated
migration identity for ordinary application writes. Reconcile unknown
outcomes before retry; do not automatically downgrade or delete data.

## Build and publish

Build selected components from the selected candidate. Push only when selected
and authorized, to the authorized registry. Record evidence for selected or
otherwise required checks. A tag, digest, or producer label alone does not
prove source-to-image binding or the running image. Apply any selected
compatibility checks when reusing an artifact.

### Publish a hosted agent

Use the project's documented publisher and avoid conflicting writes. Keep
archives and build contexts free of credentials and private data. Verify
required registry pull and hosted runtime permissions separately; do not
change either identity or its permissions without authorization.

Before a selected create or publish, account for endpoint activation on
creation and default or latest-version routing if the platform uses it.
Verify effective invocation access, including inherited grants, and any
expected route and immutable artifact required by the project or selected
policy. Do not create unless the authorized invocation boundary is verified
and immediate activation is permitted. Route readback and publication need
not be atomic; use any single-writer coordination required by the project.
Treat route changes as separately selected and authorized operations; a pinned
version does not enforce who can invoke it.

On an unknown create or promotion, use the project's documented read-only
reconciliation against authoritative versions, routes, or publication
metadata, with the original operation ID and inputs where supported. A
missing or ambiguous match does not prove no write occurred. Stop for
manual resolution; do not replay an acknowledged or unresolved write.
Retry a confirmed not-submitted operation only when safe and authorized.

## Update and recovery

Before a selected, authorized update or rollback, assess mixed-revision and
binary/schema compatibility for affected components, active cases, sessions,
decisions, and queued effects. Quiesce or drain only when needed and
authorized; if needed but unauthorized, stop the affected operation. This is
not a general preflight for unchanged components.

Limit update payloads to authorized settings; preserve identities, secrets,
networking, TLS verification, and unrelated configuration. Diagnose unexpected
changes and stop affected writes until reconciled. On Windows, avoid `az.cmd`
when shell metacharacters in a connection string can be reinterpreted; preserve
the string as one opaque argument.

On failure, record the actual error and state, determine the cause where
possible, and identify safe authorized recovery options. Do not infer missing
permissions from an unclassified error. Stop only affected operations when a
dependency fails; continue independent operations when authorized and safe.
Do not retry an ambiguous write until its outcome is reconciled; do not
fabricate checkpoints or replay effects.

For a selected, authorized rollback, follow the project's recovery procedure
and confirm what it restores. Restoring an image may leave routes, settings,
and database state unchanged. Account for incompatibilities and data-loss
risks. If recovery is unsafe, stop dependent operations and report authorized
recovery options; destructive recovery requires authorization and a data-loss
assessment.

## Verify selected work

- Run selected acceptance cases and required checks; compare observed outcomes
  with their expectations. A no-call is not evidence that a protected tool
  denied access. Verify any selected decision, checkpoint claim, or effect
  against the authoritative state required by the case.
- Record the candidate, observed revision or digest, evidence, and gaps for
  selected or otherwise required checks. Distinguish configuration from proof
  of running identity and provenance. Claim only the scope and maturity the
  evidence supports; apply formal readiness only when selected or required.
- Collect privacy-safe telemetry when selected or required; disclose missing
  correlation and visibility. Report functional, security, evaluation, and
  telemetry outcomes separately when performed or required. Local tests do not
  prove live or production readiness.

## Live browser authentication

For selected live tests, use the authorized origin and selected identities.
Keep contexts separate when needed to act as the intended identity or when
required by the plan or policy; a shared actor needs no separate context solely
for submitting and reviewing. Claim a user tab only with the required
browser approval. The user completes sign-in, autofill confirmation, consent,
MFA, and recovery prompts. Do not read, copy, mount, export, or import profile
files, passwords, cookies, browser storage, tokens, or credential vaults.
Release claimed user tabs without closing them. Report local fixtures and
authenticated live observations separately.
