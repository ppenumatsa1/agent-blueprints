# Order Resolution POC deployment plan

> **Target selection:** The sections below document the prior existing-POC
> rollout. They do not select or authorize a new deployment. For an approved
> isolated clean-environment operation, use the currently approved plan and
> the foundation checkpoint in [README.md](README.md); never apply this
> historical target or its app configuration to the new environment.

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

The rollout follow-up also covers a frontend-only dependency fix for
[GHSA-mrhx-c7xc-m3w5](https://github.com/advisories/GHSA-mrhx-c7xc-m3w5).
The relocated npm lock still pins the affected Zod version. Verify the
patched release, refresh only the affected dependency, and run the existing
frontend, browser, image and security checks. If the exact candidate passes
and its package is reproducible in CI, replace only the SPA image in the
existing POC and verify the live UI, proxied health, and protected boundary.
Keep API, Entra, PostgreSQL, and Foundry unchanged for this follow-up; it does
not resolve the payment discovery failure.

The live selection is the SPA and API authentication smoke, Bob's case-bound
synthetic payment read, Alice's denial for the same requested capability on
her own case, and a new high-risk approval in the existing `app_users` lane.
Verify a real delegated call, zero protected output on denial, and one
recorded effect on an allowed approval. For the functional baseline also
select fresh Alice-to-Bob approval, rejection, and authorized same-user
approval; verify their durable decisions and effect counts. Observe native
checkpoint restore during review by submitting ORS-002 with **Order summary**
selected; a no-summary approval exercises the ordinary hosted decision lane,
not the PostgreSQL-backed delegated checkpoint lane. Use existing bounded idempotency and
recovery regression cases. A live replay or interruption is permitted only
when the exact fresh case, idempotency key and reconciliation method are
established and no shared workload is disrupted. Never reuse an earlier
ambiguous or pending case. Check scoped distributed traces and run the ten
deterministic evaluations in an isolated database. Separate local, prior
live and newly observed evidence; distinguish selected tool calls from formal
provider quality scores. Broader engineering review and additional Golden
Paths remain deferred.

The existing resource group, PostgreSQL, API and SPA are the authorized
target; Alice, Bob and the owner's signed-in browser profiles are the
selected actors. These operations do not authorize bypassing MFA, browser
consent, identity boundaries or user decisions. Do not delete resources or
data, or merge the PR. Fix confirmed defects separately; if an operation is
blocked, continue independent checks and record the precise limitation.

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
  module. The next candidate corrected the import before rollout.
- **Candidate and rollout: passed.** `33b919d` fixed test discovery and passed
  [exact-source readiness](https://github.com/ppenumatsa1/agent-blueprints/actions/runs/49147808820)
  and the [security workflow](https://github.com/ppenumatsa1/agent-blueprints/actions/runs/49147808892).
  API and SPA were built independently from that Git export and deployed by
  registry digest. Both became healthy and served 100% of traffic, with
  authenticated browser access and smoke responses of `200` (SPA), `204`
  (health), and `401` (anonymous protected workflow and Business MCP).
  The API uses the dedicated reader identity and passwordless DSN; the
  existing writer/registry identity, verified TLS and approval mode were
  preserved. The SPA verifies TLS to the existing API ingress. No migration,
  seed, Foundry publication, route move, or treatment of historical cases
  was needed. The recovery record includes the starting image digests and
  settings to remove, not just image rollback.
- **Functional: partial.** A fresh authenticated high-risk case entered
  `app_users` approval, completed after an allowed decision, and recorded
  exactly one verified synthetic partial-refund effect. That case did not
  record a PostgreSQL checkpoint; it does not qualify checkpoint recovery
  or the native delegated review path on its own.
- **Later distinct-account review: passed for one fresh ORS-002.** The
  documented endpoint cleanup and reviewer-only consent enabled a separate
  submitter and reviewer to complete one checkpoint-backed approval with one
  verified synthetic refund. See the
  [change history](../../../../../factory/docs/issues-fixes-changes.md#2026-12-13---shared-synthetic-poc-endpoint-cleanup).
  This does not establish independent human oversight or resolve the separate
  payment-summary allow and deny cases below.
- **Protected payment reads: failed before authorization could be evaluated.**
  Both new case-bound requests entered `created` and acknowledged the hosted
  start. App Insights correlated both with Foundry v24 Toolbox `tools/list`
  returning HTTP `500` and JSON-RPC `-32007`. Neither case recorded a payment
  tool execution, terminal decision, or synthetic effect. Thus there is no
  verified allow for Bob or authorization denial for Alice. A direct
  Responses read under the operator identity returned `session_not_accessible`;
  do not bypass that boundary, change credentials, or replay either case.
  A separate read-only Toolbox discovery request under the operator identity
  returned the same RPC error, with nested upstream `HTTP_400` and no more
  specific safe diagnostic. The API's public OAuth discovery document and
  unauthenticated challenge matched the protected MCP path. The supported
  read-only lookup of the exact Toolbox version returned `Forbidden` under
  the operator identity. That blocks configuration inspection but does not
  explain the upstream `HTTP_400` or establish a missing consent.
  A separate credential-free ARM read found one `RemoteTool` project
  connection with `AgentOnBehalfOfUser` and the exact API MCP target. It did
  not show the OAuth resource or scopes, or prove that Toolbox version 1
  references that connection. A scoped App Insights query found the two
  correlated discovery errors but no matching MCP ingress spans in the
  sampled window; missing spans do not establish where the request stopped.
  A Foundry project operator with existing read access should inspect the
  Toolbox version's connection binding, OAuth resource and scopes, and the
  upstream failure. Make no speculative access changes. After a confirmed
  correction, use fresh cases to verify a permitted payment projection and
  an explicit server-side denial without disclosure or effect.
- **Evaluation: 10/10 deterministic cases passed** in candidate CI,
  including the authorized payment read, denied payment read and authorized
  order read. Live model-quality scores, read latency and token use are not
  qualified.
- **Telemetry: partial.** App Insights correlated API, workflow and failure
  traces to the fresh cases and recorded the successful effect stage. The
  scoped rows had no matches for the tested bearer/JWT or payment-projection
  markers. This is a bounded sample, not an all-export privacy guarantee or
  evidence of an otherwise invisible tool invocation.
- **SPA dependency follow-up: deployed and smoke-tested.** `993ecfc` pins Zod
  `4.6.6`. The independent frontend build, 271 unit tests, CSP check and 17
  responsive browser tests passed. Exact-source
  [readiness](https://github.com/ppenumatsa1/agent-blueprints/actions/runs/49151385163)
  and [security](https://github.com/ppenumatsa1/agent-blueprints/actions/runs/49151385162)
  passed, including installation from the committed lock on hosted CI.
  The initial push did not confirm completion. Registry readback found the
  candidate tag absent; one retry after refreshing the registry login
  succeeded and the digest matched readback. The new SPA revision is healthy
  at 100% traffic. The served bundle matches the built image bytes, the sign-in
  page renders, proxied health returns `204`, and anonymous workflow and MCP
  requests still return `401`. Existing signed-in drafts were left untouched,
  so the fresh signed-in UI was not reverified after this SPA-only rollout.
  API, Entra, PostgreSQL, and Foundry did not change.

### Functional baseline follow-up (2026-12-13 CST)

- **Live frontend and approval behavior: passed.** Alice and Bob used the
  authenticated SPA. Fresh no-summary cases confirmed Alice-to-Bob approval,
  Alice-to-Bob rejection, and authorized Bob-to-Bob approval. Read-only
  PostgreSQL queries confirmed one decision per case, distinct actors for
  cross-user cases, and the same actor for the same-user case. Each approval
  committed one verified USD 18.50 synthetic refund; rejection committed
  zero effects. No-summary cases did not record a hosted pause checkpoint.
- **Live delegated checkpoint resume: passed.** A separate Alice-to-Bob
  ORS-002 with Order summary selected completed. PostgreSQL recorded one
  claimed hosted checkpoint, one decision from a different actor, and one
  verified USD 18.50 refund. App Insights correlated checkpoint preparation,
  successful discovery on Toolbox v1, and HITL resume. This proves normal
  pause/resume, not a fresh live worker restart or same-key replay. Those
  interruption and replay cases remain isolated regression coverage.
- **Live payment read: failed before authorization.** A fresh Bob case
  remained `created`; PostgreSQL showed zero tool receipts, decisions, or
  effects. App Insights correlated the failure to the Foundry v24 v1 Toolbox
  `tools/list` operation (HTTP `500`). This is the same discovery failure
  class as the earlier runs. The same Toolbox version succeeded from Bob's
  delegated review, so this is not a blanket Toolbox outage or evidence of
  a role denial. Compare the start and review invocation authorization
  contexts before considering any consent or configuration change.
  Do not replay these cases. No additional Alice case was submitted against
  the failing discovery path; her live payment denial remains unverified.
  The subsequent CLI inspection succeeded with the existing operator identity;
  portal sign-in is not required for this operation. The MCP connection used
  a different principal and returned an explicit missing data-action error.
  Do not broaden that fallback principal's permissions when CLI already
  supports the selected operation.
- **Deployment unchanged.** Azure confirmed the existing API
  `aborsfoundpv2n45-api--golden-33b919d` and SPA
  `aborsfoundpv2n45-web--zod-993ecfc` revisions each serve 100% of traffic
  by pinned digest. Live SPA and proxied health returned `200` and `204`;
  anonymous studio and Business MCP returned `401`. PostgreSQL 17 was
  `Ready`; the existing operator mapping authenticated over verified TLS
  for case-scoped, read-only queries. No application image, route, schema,
  role, or consent changed for this follow-up.

### Replicable payment correction (2026-12-14 CST)

- **Confirmed configuration defect:** Toolbox v1 exposes only
  `verify_resume_review`, while the payment stage requests
  `orders___get_payment_summary`. Hosted v24 pins the immutable v1 endpoint.
  The missing tool and discovery HTTP 500 are separate observations; the
  allowlist defect alone does not establish the cause of the HTTP 500.
- **Confirmed invocation difference:** initial workflow starts use the API
  workload identity; successful fresh review uses the authenticated reviewer's
  delegated Blueprint token. The Business connection uses
  `AgentOnBehalfOfUser`. Diagnose this difference before changing consent or
  accepting a discovery failure as an Alice authorization denial.
- **Selected implementation:** express the exact Business tool allowlist and
  version publication in tracked deployment code/configuration, with project,
  connection and server values supplied per environment. Preserve the review
  tool, existing server-side authorization and case binding. Reconcile
  uncertain version creates rather than blindly replaying them. Do not perform
  a portal-only correction. Use the existing hosted publisher if a dependent
  pinned environment change is required, and correct confirmed request-context
  defects in code rather than substituting a privileged identity.
- Payment starts must carry the authenticated submitter's existing Blueprint
  delegation. Use a fresh synchronous stored response for native checkpoint
  support, without attaching the workload-owned Responses conversation.
  Retain its API-prebound business correlation and the native MAF checkpoint
  for fresh cross-user review. Do not share a
  workload-owned Responses conversation with a different token subject or
  persist user tokens. Ordinary and order-summary starts remain unchanged.
- **Rollout dependencies and checks:** record the starting API/SPA revisions,
  hosted fixed route and Toolbox version; inspect active cases before routing.
  Run focused configuration/identity regression cases and the existing ten
  evaluations. Publish only affected components, then use fresh Bob-allow and
  Alice-deny cases and a delegated checkpoint review regression. Verify real
  protected calls, authoritative database effects and scoped distributed
  traces. Preserve earlier pending/ambiguous cases; do not replay them.
- **Recovery:** retain the old immutable Toolbox/hosted versions and image
  digests. Restore only affected routes/settings/images if needed; no schema
  change, destructive cleanup or resource deletion is selected.
- **Follow-up analysis:** compare the resulting implementation with the
  user-linked Foundry Agent Service best-practices article. Record aligned,
  missing and deferred capabilities separately; this does not authorize
  broader optimization, new evaluation gates or a merge of PR #68.
- **Configuration checkpoint, December 14 08:16 CST:** the tracked native azd
  service published Toolbox v2. Readback confirmed exactly
  `verify_resume_review` and `get_payment_summary`, the existing Business
  connection and endpoint, and the unchanged hosted v24 pin to v1.
  The supported azd CLI-auth setting selected the already-authorized CLI
  identity; its original global value was restored. No role was granted to
  the different default azd/MCP principal.
- **Runtime preflight:** PostgreSQL is `Ready`; read-only inspectors found
  existing tooling and checkpoint schemas. Effective writer checkpoint
  privileges and reader payment-table access passed. The database retains
  four created cases, eleven pending cases and five unclaimed bound
  checkpoints. Preserve them: the checkpoint format and existing review path
  are unchanged; this correction selects only fresh payment starts and does
  not migrate checkpoints or replay cases. Retain the old hosted version for
  rollback; do not assume old cases stay on it after a route change. The starting
  API/SPA images and fixed v24 route were recorded privately for recovery.
- **Local verification:** 566 backend cases passed against an isolated
  PostgreSQL 17 fixture after selecting the Windows-compatible asyncio
  event-loop policy and adding the existing Business source package to the
  test path. All 202 hosted cases, including real fixture-backed native
  checkpoints, and 18 publisher cases passed. The ten-case deterministic
  evaluation passed against the isolated database. The first run's missing
  package and Proactor-loop errors are local runner issues, not live failures.
  These results cover the working-tree correction, not a live payment or
  model-quality result. Exact-head CI/security and affected rollout remain
  pending.
- **CI synchronization:** candidate `009a6f3` built both affected images and
  passed packaged offline checks. Its infrastructure shard caught the stale
  assertion that azd must expose no services. Update that existing contract
  to allow only the selected native Toolbox service while keeping runtime
  image/agent publication separate; do not waive the failed check. Candidate
  runtime rollout has not started.
- **Qualified rollout, December 14 09:03 CST:** `570bd5b` passed exact-head
  readiness (`49313913499`) and security (`49313913660`). Both affected images
  were built from its independent Git export and pushed; registry digests
  matched readback. The existing publisher acknowledged active hosted v25
  under one stable operation ID, with the same agent identity and an explicit
  Toolbox v2 pin. A native selector-only merge-patch moved the fixed route
  from v24 to v25; readback preserved all other endpoint configuration.
  The API's new digest-pinned revision became ready at 100% traffic. SPA
  returned `200`, proxied health `204`, anonymous workflow and Business MCP
  `401`. No new consent, role grant, database migration or SPA deployment
  was performed. Fresh live payment acceptance and correlated traces are
  still unverified.
- **Fresh live checks:** Bob's new payment case reached pending approval.
  Its correlated trace confirms successful Toolbox v2 discovery and the
  actual `orders___get_payment_summary` call. Alice's separate fresh case
  failed at API OBO before the protected tool, so it is not an authorization
  denial. Graph inspection found neither per-user delegated hop for Alice;
  existing grants cover only the earlier selected actors. Select the native
  per-user consent procedure for Alice's existing roles: API-to-Blueprint
  `access_agent` and hosted identity-to-Business `Payments.Read` only.
  No supervisor role, tenant-wide consent or additional Azure role is selected.
  Verify readback and use a new case after correction; do not replay the
  failed request. Bob's pending decision can continue independently.
- **Consent readback and dependency:** both selected Alice grants were
  acknowledged and read back. A new case passed the first OBO hop but failed
  Toolbox discovery, still before a protected payment call. Inspection of the
  actual shared connection confirmed it requests both `workflow.approve` and
  `Payments.Read`, including discovery. Complete that exact existing
  per-user second-hop grant, preserving its other fields and all user roles.
  The earlier `Payments.Read`-only selection was insufficient for the shared
  connection; it was not a verified denial. Bob's completed payment case
  has one claimed persisted checkpoint, one approved decision, one verified
  synthetic effect and one USD 18.50 action in authoritative database reads.
- **Confirmed response-classification defect:** after the shared consent was
  completed, Alice's next fresh case reached `get_payment_summary` and the
  native response explicitly completed with `status=failed` and a response ID.
  The synchronous client's completion check incorrectly classified that known
  failure as unknown before the existing failure handler. Select the minimal
  ordering correction and a content-free Business MCP denial log, with focused
  native-client and protocol regressions. Build and roll only the affected API;
  keep hosted v25, Toolbox v2, SPA, identities and schema unchanged.
  Unknown/nonterminal responses must remain non-replayable; no prior case is
  selected for retry or state repair.
- **Correction verification:** all 204 hosted regressions, including native
  PostgreSQL checkpoints and failed/nonterminal response no-replay cases,
  passed locally. All 28 Business protocol/authorization cases passed.
  The changed runtime sources passed lint. The API-only correction does not
  change workflow topology, checkpoint payloads, database schema, case
  authorization or effect semantics; preserve active cases across the roll.
  Exact-head CI/security, API image qualification and fresh live checks
  remain separate pending results.
- **API-only rollout, December 14 09:33 CST:** `305520c` passed readiness
  (`49321626383`) and security (`49321625573`). Its independently built API
  image passed offline packaged checks and registry digest readback. The
  digest-pinned revision became healthy at 100% traffic. Readback preserved
  all unselected environment, identity, ingress and template settings.
  Hosted v25, Toolbox v2, SPA and schema remain unchanged. The fresh Alice
  payment invocation now records a known failed response with its remote ID,
  rather than an ambiguous create; it has no decision or effect.
- **Fresh cross-user review dependency:** the new Alice Order-summary case
  persisted one bound, unclaimed checkpoint. Bob's decision request failed
  at API OBO before any hosted resume operation or decision was recorded.
  Graph readback found no API-to-Blueprint Principal grant for the exact Bob
  directory user. Select the same documented, least-privilege per-user
  `access_agent` consent for Bob, inspect the existing second hop, and preserve
  his roles. Reconcile readback before continuing this selected fresh case;
  its failed review did not submit a hosted operation or effect. Do not retry
  any earlier ambiguous create or historical pending case.
- **Consent procedure defect confirmed:** adding Bob with the native
  permission-grant helper replaced Alice's first-hop principal; the shared
  second-hop grant likewise retained only Alice after her earlier grant.
  Correct the tracked procedure to use explicit Graph POST for a missing
  exact-principal grant and scope-only PATCH for an existing exact grant.
  Reconcile the original selected actors' consent from directory audit
  history, restore affected grants without replacing another principal, and
  verify the complete unrelated grant set. This changes neither application
  roles nor tenant-wide consent and requires no runtime image rebuild.
- **Consent recovery and checkpoint review, 09:44-09:45 CST:** directory
  audit confirmed the CLI helper removed both original selected actors'
  grants when adding Alice. Exact Graph creates restored the owner's and
  Bob's audited grants and retained Alice's grants. All three users now have
  separate Principal grants for both hops, with existing grant records
  preserved on readback. The selected fresh Alice-to-Bob Order-summary case
  then completed: one persisted/bound/claimed checkpoint, one decision from
  a different actor, and one verified USD 18.50 synthetic effect. The earlier
  failed review stopped before hosted submission; no ambiguous create was
  replayed.
- **Explicit negative payment result:** the fresh Alice invocation on
  `305520c` reached Toolbox v2 and the actual Business payment tool.
  Correlated native telemetry recorded `fastmcp.exceptions.ToolError` with
  `Read not authorized.`, not an authentication or unavailable error.
  PostgreSQL recorded a failed start with its response ID retained and zero
  checkpoints, decisions, effects or actions. The SPA displayed its existing
  generic failure message, not a successful summary. The new Business warning
  was not found in App Insights; the denial claim uses the explicit
  correlated native exception rather than claiming that warning was exported.
- **Final selected live cases, 09:45-09:48 CST:** a separate fresh Bob payment
  request succeeded through OBO, Toolbox v2 and the actual protected payment
  tool. His authorized same-user approval claimed one persisted checkpoint
  and committed one decision and one verified USD 18.50 synthetic refund.
  A fresh Alice-to-Bob Order-summary rejection claimed one checkpoint,
  recorded one rejected decision from a different actor, and committed zero
  effects or actions. UI showed applied receipts for the approved cases and
  rejected/no execution receipt for rejection. Native span layers are not
  duplicate business effects.
- **Deployment provenance:** API source `305520cb2988a2d918eb508925badbbc6d02eb2f`,
  image digest `sha256:969561a910d3d49b27953a04228022c166522c9d73ae581876d4ebfde1c20799`;
  hosted v25 source `570bd5b29fbb86d0ae5881131adeedb828deda1a`, digest
  `sha256:a7fc909412ddcfc4b065c3ed615dd6617dabf68ba1e34676ace201b6b07e91fd`;
  unchanged SPA source `993ecfc`, digest
  `sha256:d20a7a47fdb890419ef19def1d723fc43665efa18f04ebcf22e0cb634945353b`.
  The API revision is healthy at 100%; SPA `/` returned `200`, proxied
  `/healthz` returned `204`, and anonymous studio/Business MCP returned `401`.
  Private evidence retains starting/updated configuration, scoped consent
  reconciliation, case/effect counts and correlated native calls.
- **Bounded telemetry sample:** 3,159 correlated rows across API/native
  requests, dependencies, traces and exceptions contained zero tested
  bearer/JWT markers. This includes read-only UI polling operations, not just
  agent invocations; it is not an all-export privacy guarantee. Existing
  synthetic model/tool-argument capture remains the documented
  production-readiness backlog, not permission to log credentials or use
  real sensitive data.
- **Evaluation and limits:** the downloaded readiness artifact names exact
  source `305520c` and `isolated-fixture`, with 10/10 cases passed. Live
  checkpoint pause/restore and decision/effect counts passed; current
  interruption, concurrent replay and duplicate-effect failure scenarios
  remain isolated regression evidence, not fresh live worker interruption or
  same-key replay. Formal live model-quality, model comparison and token/cost
  baselines remain unqualified. The Foundry article comparison is a separate
  private review artifact, not new POC gates. Keep PR #68 open and unmerged
  for the user's final review; broader Golden Path optimization follows later.
