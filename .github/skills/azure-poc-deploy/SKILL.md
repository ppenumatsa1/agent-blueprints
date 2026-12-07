---
name: azure-poc-deploy
description: Carry out selected Azure POC operations on existing resources, including builds, publishing, database checks, deployment and verification.
---

# Azure POC operations

The active plan selects operations and checks. Run only selected, authorized
work. Add a newly required operation to the plan and verify its authorization.
Use the project's scripts and their documented interfaces; inspect their
side effects before use.
[deploy.ps1](../../../scripts/azure/deploy.ps1) can provision and change
Entra/RBAC; [migrate.ps1](../../../scripts/azure/migrate.ps1) can change
firewall rules and grants. Neither is an existing-resource-only adapter.

## Preflight

- Match tenant, subscription, targets, identities, permissions, and planned
  operations to the authorization. Management-plane visibility does not prove
  data-plane access.
- Confirm the candidate and applicable CI, security, and approval evidence.
  Review required findings and dispositions; a green threshold or local fixture
  alone is not a complete gate.
- Privately record the current revisions, images, routes, identities, settings,
  active work, and recovery options relevant to the selected changes. Coordinate
  one writer and keep credentials out of evidence and journals.

## Approval modes and identities

Use the plan's approval mode and verify its server-side admission and decision
controls. Do not infer or switch modes. Check mixed-revision and rollback
compatibility for active cases and sessions before changing a service.

Prepare a reviewer only when selected and authorized. Use the project's
[reviewer procedure](../../../profiles/order-resolution/overlay/docs/order-resolution.md#optional-generic-development-reviewer)
where applicable. Verify identity, role, isolation, and any required human
independence; two accounts do not prove two people. The user completes
credentials and MFA in a trusted interface.

## Database checks and conditional migrations

For a selected database-backed component, use the project's read-only
inspection procedure, such as its
[migration inspector](../../../profiles/order-resolution/backend/app/order_resolution/migrations.py).
Compare the candidate's required schemas and enabled features with the live
state. Match the inspected role to the actual runtime identity and verify its
privileges; administrator access or successful TLS alone does not prove them.
Do not start a dependent component with drift, insufficient access, or missing
required evidence.

Migrate or seed only when selected, needed, and authorized for that operation.
Use the project's migration procedure, a scoped schema owner, verified TLS,
bounded timeouts, and the candidate's manifests. Do not reapply compatible
migrations, add grants, or use a schema owner for ordinary application writes.
Reconcile unknown outcomes before retry; do not automatically downgrade or
delete data.

## Build and publish

Build selected components from the verified candidate. Record source, build
inputs, image digest, and deployed revision or version. Push only to the
authorized registry; compare the returned digest with registry metadata and
use immutable references. A tag, digest, or producer label alone does not
prove source-to-image binding or the running image.

When reuse is selected, compare relevant inputs, dependencies, interfaces, and
runtime compatibility. Independently verify provenance and deployed identity
when the plan or applicable policy requires it. Do not demand a separate
attestation for a new build unless an applicable requirement selects it.

### Publish a hosted agent

When selected, use the project's journaled publisher, such as
[this publisher](../../../scripts/foundry/publish_order_resolution_hosted.py),
and its documented arguments. Keep archives and contexts free of credentials
and private data. Registry pull and hosted runtime identities have separate
permissions; verify both without changing them.

When the publisher requires a fixed route, record the concrete serving version
and verify the route before and after create. Change a route only when selected
and authorized. Route checks and creation are not atomic; coordinate one writer.
For publication modes without a route check, inspect the route separately.
An `@latest` route can send traffic to a newly created version.

Keep the operation ID and private journal. Reconcile an unknown create against
an authoritative unique version and its publication identity before any retry;
do not replay an acknowledged create. Verify the selected version, route,
identity, access, and health. Configured image metadata is not proof of the
running image.

## Update and recovery

Use a reviewed update payload limited to the authorized settings. Compare
before and after snapshots privately; preserve identities, secrets, networking,
TLS verification, and unrelated configuration. Diagnose unexpected changes
and stop affected writes until reconciled. On Windows, avoid `az.cmd` when
shell metacharacters in a connection string can be reinterpreted; preserve the
string as one opaque argument.

On failure, record the actual error and state, determine the cause where
possible, and identify safe authorized recovery options. Do not infer missing
permissions from an unclassified error. Stop only affected operations when a
dependency fails; continue independent operations when authorized and safe.
Do not retry an ambiguous write until its outcome is reconciled; do not
fabricate checkpoints or replay effects.

Before an authorized rollback, assess binary/schema compatibility and active
sessions, decisions, and queued effects; quiesce writers when needed and
authorized. The existing [rollback script](../../../scripts/azure/rollback.ps1)
restores images only, not routes, application settings, or the database. If
recovery is unsafe, stop for a reviewed forward fix or backup recovery with an
explicit data-loss assessment.

## Verify selected work

- Check deployed revisions, configured digests, routes, runtime identities,
  permissions, health, and preserved settings. Distinguish configuration
  observations from proof of the running image.
- Independently compare selected outcomes and negative tests with their
  expectations. Record relevant state, authorization, audit, and effect counts.
  A no-call is not evidence that a protected tool denied access.
- Collect privacy-safe telemetry and disclose missing correlation and visibility.
  Report functional, security, evaluation, and telemetry outcomes separately
  with source, environment, deployed revisions, digests, and gaps. Local tests
  do not prove live or production readiness.

## Live browser authentication

For selected live tests, use a designated isolated browser profile and the
authorized origin. Respect browser approvals; the user completes sign-in,
autofill confirmation, consent, MFA, and recovery prompts. Do not read, copy,
mount, export, or import profile files, passwords, cookies, browser storage,
tokens, or credential vaults. Keep actor contexts separate and release
claimed user tabs without closing them. Report local fixtures and authenticated
live observations separately.
