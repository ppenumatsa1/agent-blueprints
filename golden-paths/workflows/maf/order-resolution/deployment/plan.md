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
  impact on those cases without deleting data or replaying effects. Hosted
  publication privileges and browser-origin access remain to be observed.
  No Azure writes yet.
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
  A clean PostgreSQL fixture verified the reader's allowed payment reads and
  denied writes, schema creation and unrelated checkpoint reads.
- Candidate `04a590e` built the API and SPA from Git exports. The packaged
  hosted bridge and Business mount passed offline startup verification; the
  responsive browser suite passed. The exact-head CI job reported a moved
  Business test formatting failure; fix and rerun before the image roll.
