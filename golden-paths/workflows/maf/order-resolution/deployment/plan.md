# Order Resolution POC deployment plan

## Scope

Use the existing Order Resolution Azure POC and synthetic data only. The
implementation branch is based on `e9633b9`; deployment uses the exact
verified candidate, not this base revision. Keep the PR open for review.
The authorized operations include building, publishing, deploying, and
verifying affected components and the required scoped identity and database
configuration. Do not provision a new environment, delete existing
resources or data, or apply Prototype checks.

Use the existing `app_users` approval mode and delegated native Toolbox
transport. The same authorized actor may submit and review; use other
authorized identities only where a selected case needs different permissions.

## Sequence and acceptance

1. Establish one canonical Golden Path. Verify an independent copy, including
   the existing API, SPA, hosted runtime, and Business REST/MCP.
2. Align runtime configuration, passwordless database roles, publication and
   recovery. Verify PostgreSQL state and effective permissions before any
   dependent change. Never replace an unverified database principal with a
   more privileged fallback.
3. Run existing regression and security checks and the ten-case POC baseline.
   Include authorized and denied payment reads. Report deterministic results
   separately from native model-quality scores; no fixture substitutes for a
   live model or identity result.
4. Publish approved images and update only affected components. Check active
   cases and mixed revisions before changing live traffic; no old checkpoint
   conversion or destructive cleanup. Reconcile uncertain writes before retry.
5. Smoke the resulting deployment, exercise selected cases and record
   functional, security, evaluation, and telemetry results separately.

Record target/identity details, source and deployed digests, permission
observations, and browser evidence outside Git. Keep credentials and tenant
data out of the PR.

## Progress and open items

- Canonical source materialized once from the tracked base and moved to this
  Golden Path. The original architecture HTML remains at its original path.
- Confirmed the existing Azure resource-group write scope, Entra sign-in,
  and PostgreSQL administrator access over verified TLS. The live schema
  has cases in nonterminal statuses; a traffic change requires resolving the
  impact on those cases without deleting data or replaying effects. Browser
  origin and signed-in access were observed for all three authorized profiles;
  those observations do not verify a workflow or a tool call.
- Draft PR [#68](https://github.com/ppenumatsa1/agent-blueprints/pull/68), first
  candidate `d6385a1`: independent API/SPA built and started; health and
  unauthenticated API denial passed; all ten deterministic cases passed.
  No live model-quality, identity, or token-usage result is implied.
- The source-only cleanup does not require a hosted publication unless an
  actual hosted runtime change is identified. SPA uses the canonical Nginx
  template with the live HTTPS upstream for an existing-resource rollout.
- Live database inspection showed one created case and eleven pending cases,
  including recent changes and ten stored decision intents. Preserve their
  decision authority and checkpoints. No separately mapped Business reader
  managed identity was present at preflight. The dedicated reader identity
  was created without other Azure roles; it is not yet attached to the API.
  The non-admin Entra mapping and scoped grants were committed and read back
  in live PostgreSQL. The reader can read payment projections but cannot
  write, create in `public`, or read checkpoints. The writer retained its
  checkpoint write privileges. The same grant script passed on a clean
  PostgreSQL fixture. No schema, application traffic, route, or case data
  changed during this preparation.
- The packaged hosted bridge and Business mount passed offline checks on
  `04a590e`, and the responsive browser suite passed. API and SPA images were
  rebuilt from the Git export of `04c0d85`; they were not published. Its
  readiness run (`49147125970`) passed seven shards but failed combined test
  discovery because one relocated test imported a sibling as a top-level
  module. Correct the import and verify exact-head CI before the image roll.
