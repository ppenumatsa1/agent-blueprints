---
name: azure-poc-deploy
description: Carry out selected Azure POC operations on existing resources, including builds, publishing, database checks, deployment and verification.
---

# Azure POC operations

The selected [POC](../../../factory/maturity/poc.yaml) or
[Prototype](../../../factory/maturity/prototype.yaml) policy governs
maturity-specific flows and gates. The active plan selects operations and
checks; these procedures apply only to selected operations and their required
implementation dependencies. Add a newly required operation to the plan and
verify its authorization before performing it. Enforce applicable contracts
without importing unselected maturity controls. Use the project's scripts and
their documented interfaces; inspect their side effects before use.
Follow the [Order Resolution deployment procedure](../../../golden-paths/workflows/maf/order-resolution/deployment/README.md)
for this Golden Path. Its [migration command](../../../golden-paths/workflows/maf/order-resolution/deployment/azure/migrate.ps1)
can change firewall rules, schema, and grants; do not use it as a read-only check.

## Preflight

- Match tenant, subscription, targets, identities, and planned operations to
  scoped authorization. Management-plane visibility does not prove data-plane
  access.
- Identify checks and approvals required by the selected policy, plan, cases,
  and applicable contracts; confirm only those required before the operation.
  A local fixture is not live evidence.
- Record the state needed for the selected operation or its implementation
  dependencies; keep credentials out of evidence.

## Approval modes and identities

Use the plan's approval mode; do not infer or switch modes. Preserve
server-side admission and decision authorization for each action. When the
selected mode and case permit the same authorized person and identity to
submit and review, do not require a separate reviewer.

Prepare a reviewer only when selected and authorized. Use the project's
[reviewer procedure](../../../golden-paths/workflows/maf/order-resolution/docs/order-resolution.md#optional-generic-development-reviewer)
where applicable. Two accounts controlled by one person do not prove
independent human review. The user completes credentials and MFA in a trusted
interface.

## Database checks and conditional migrations

When database inspection is selected or required by the implementation, use
the project's read-only inspection procedure, such as its
[migration inspector](../../../golden-paths/workflows/maf/order-resolution/backend/app/order_resolution/migrations.py).
Compare the schemas, enabled features, and actual runtime role privileges
required by that inspection. Administrator access or successful TLS alone
does not prove runtime privileges. Stop dependent operations when an actual
required schema or privilege is missing.

Migrate or seed only when selected, needed, and authorized for that operation.
Use the project's migration procedure, a scoped schema owner, verified TLS,
bounded timeouts, and the candidate's manifests. Do not reapply compatible
migrations, add grants, or use a schema owner for ordinary application writes.
Reconcile unknown outcomes before retry; do not automatically downgrade or
delete data.

## Build and publish

Build selected components from the selected candidate. Push only when selected
and authorized, to the authorized registry. Record evidence for selected or
otherwise required checks. A tag, digest, or producer label alone does not
prove source-to-image binding or the running image. Apply any selected
compatibility checks when reusing an artifact.

### Publish a hosted agent

When the [hosted publisher](../../../golden-paths/workflows/maf/order-resolution/deployment/foundry/publish_order_resolution_hosted.py)
is selected, use its documented arguments. Its publication command uses an
operation ID in Foundry metadata and requires one publication owner; it does
not coordinate concurrent publishers. Keep archives and contexts free of
credentials and private data. Registry pull and hosted runtime identities
have separate permissions; do not change them without authorization.

For its image publication mode, the publisher requires a digest-pinned image
and an expected concrete version on a 100% fixed route, which it checks before
and after creation. Route checks and creation are not atomic; avoid conflicting
route writes. Change a route only when selected and authorized. Its other
publication mode does not check the route; account for an `@latest` route
potentially sending traffic to a newly created version within the operation's
authorization.

Reconcile an unknown create against Foundry's authoritative versions and
publication metadata using the same operation ID and inputs. The publisher's
`--reconcile-only` mode reads state without creating a version. A missing or
ambiguous match does not prove that creation did not occur; stop for manual
resolution. Do not replay an acknowledged or unresolved create; retry a known
not-submitted operation only when safe and authorized.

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
and account for known incompatibilities and data-loss risks. The existing
[rollback script](../../../golden-paths/workflows/maf/order-resolution/deployment/azure/rollback.ps1) restores images only,
not routes, application settings, or the database. If recovery is unsafe, stop
dependent operations and report authorized recovery options; destructive
recovery requires authorization and a data-loss assessment.

## Verify selected work

- Run selected acceptance cases and required checks; compare observed outcomes
  with their expectations. A no-call is not evidence that a protected tool
  denied access.
- Record evidence and gaps for selected or otherwise required checks. Distinguish
  configuration observations from proof of the running image.
- Collect privacy-safe telemetry when selected or required; disclose missing
  correlation and visibility. Report functional, security, evaluation, and
  telemetry outcomes separately when performed or required. Local tests do not
  prove live or production readiness.

## Live browser authentication

For selected live tests, use the authorized origin and selected identities.
Keep contexts separate when needed to act as the intended identity or when
required by the plan or policy; a shared actor needs no separate context solely
for submitting and reviewing. Respect browser approvals; the user completes
sign-in, autofill confirmation, consent, MFA, and recovery prompts. Do not
read, copy, mount, export, or import profile files, passwords, cookies, browser
storage, tokens, or credential vaults. Release claimed user tabs without
closing them. Report local fixtures and authenticated live observations
separately.
