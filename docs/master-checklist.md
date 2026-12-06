# Software Factory master checklist

This is the living tracker for the three-repository Software Factory. Update
it, the [implementation plan](implementation-plan.md), and relevant
architecture documentation with each meaningful PR. Use **Planned**,
**In Progress**, **Completed**, or **Blocked**; mark work completed only
when it is implemented and supported by evidence. A plan link is a design
reference, not proof that functionality exists.

The original [interactive architecture](software-factory.html) is a preserved
historical source; this checklist records current status. The 2–3 hour
prototype objective has not yet been measured.

## POC 1 procedural consolidation

**Completed locally; documentation only.** Acceptance: make instructions,
the skill, runbook and [active plan](../.azure/deployment-plan.md) scope-aware,
reuse existing authorization, retain safeguards and preserve prior evidence
separately. Local links, archive preservation, generated-profile copy and two
independence tests passed. Uncommitted edits have no exact-head CI or live POC
evidence. Next: resolve POC-07 applicability and the plan's provenance,
identity and denial-evidence gaps without expanding authorization.

## Golden Path maturity catalog

**2026-12-06 — Refinement in PR #62 — Completed:** the
[`factory/maturity/`](../factory/maturity/README.md) remains framework-,
platform-, and application-neutral. POC 1 demonstrates the minimum functional
end-to-end workflow and its required controls; POC 2 demonstrates additional
capabilities required by the project. Tool authentication follows protected
boundaries and risk, and existing scoped approvals are reused without
re-requesting them. MAF mapping and Order Resolution requirements stay in
their respective layers. The deployment plan remains task- and
dependency-driven. Three maturity YAML files parsed, 212 local file links
resolved, factory neutrality was checked, and `git diff --check` passed. The
isolated root suite passed 126 tests with three skips. No schema, validator,
application behavior, or Azure operation changed. Exact-head PR checks remain
to be confirmed after publication.

## Golden Path instruction cleanup

**Completed for repository instructions.** Acceptance: remove stale phase and
task history, clarify scope-dependent local verification, and preserve
mandatory CI, security, release, approval, and cloud-authorization safeguards.
The [contributor playbook](../AGENTS.md) and
[Copilot instructions](../.github/copilot-instructions.md) passed 18 local
link and anchor checks, 19 static safeguard checks, and `git diff --check`.
These checks do not establish live behavior or readiness.

## Golden Path skill and deployment plan

**Refinement in PR #62 — Completed:** the
[active plan](../.azure/deployment-plan.md) selects deployment operations by
task scope and dependencies, reuses approvals within recorded conditions,
and leaves provider-specific execution to applicable procedures. Historical
evidence remains linked and is not current authorization. The isolated root
suite passed 126 tests with three skips; local links and `git diff --check`
passed. No Azure operation or live validation was performed.

## Golden Path MAF maturity mapping

**Refinement in PR #62 — Completed:** the
[MAF mapping](../blueprints/maf/maturity-mapping.md) maps generic catalog
requirements to MAF-native boundaries and candidate checks. The
[Order Resolution profile](../profiles/order-resolution/README.md) owns its
application scenario and policies. Catalog IDs and local links were checked;
the root suite passed 126 tests with three skips. Live evidence, trusted
provenance, independent human oversight, and automatic `poc` validation remain
unverified. Next: record revision-bound evidence for the selected milestone.

## Order Resolution permissioned read tools

The dated updates below are historical workstream evidence, not the current
deployment selection. See the [active plan](../.azure/deployment-plan.md).

**2026-12-03 rollout blocker — In Progress:** the journaled hosted publisher
previously discarded `ORDER_RESOLUTION_HOSTED_TOOLS_ENABLED`, so an otherwise
successful image publication would leave the requested model/tool path off.
The publisher now preserves only an explicit `true` opt-in, rejects invalid
values and binds it into the publication identity. The offline publisher suite
passed 21 tests, including default-off, image definition and identity
regressions. Fresh exact-head CI/security, image provenance and live hosted
verification remain required.

**2026-12-03 current increment — In Progress:** reviewer receipt confirmation
uses the exact Graph resource-side assignment, not a lagging user index;
the demo reconciler now uses the same exact-receipt boundary, with 63 source
and 63 generated identity tests passed. Reviewer first sign-in/MFA was
confirmed by the owner, not independently verified. Application-authorized
hosted grants and durable receipts
are connected locally without new Toolbox/OAuth-delegation/Azure-RBAC requirements.
Migration `0012` passed four focused generated PostgreSQL checks; it grants
no privileges. Generated backend ran 541 tests with two skips (the unselected
hosted-source check subsequently passed); 148 hosted SDK tests passed locally
and in the offline non-root image. Final exact-head gates, immutable registry
images and live acceptance remain open. See the [change history](issues-fixes-changes.md).

The two user-only API tool role definitions have since been added and verified
on the existing application and service principal under scoped authorization.
Four generic synthetic demo accounts and their exact approved API assignments
are now verified using a private journal and resource-side read-back. The
previous prefixed accounts were soft-deleted under explicit authorization.
An explicit
automated creation mode discarded initial passwords; administrative reset,
user MFA and fresh sign-ins remain open.

**2026-12-03 follow-up:** reviewer Graph failures now expose fixed,
privacy-safe remediation categories rather than implying every rejection is
an access failure. Source and standalone generated identity subsets each
passed 55 tests. Generation/build-context artifact exclusions also passed
regressions; the root suite passed 126 tests with two adapter-not-selected
skips. Owner sign-in/MFA, supported hosted delegation, connected tool
execution and exact-candidate release evidence remain open. Private
tenant-bound operational evidence stays outside Git; see the
[change history](issues-fixes-changes.md).

**Status as of 2026-12-02 21:44 CST:** fresh generated-project local suites,
isolated stacks and deterministic scenarios passed; three independently
reviewed Studio defects were fixed locally. Hosted integration, independent
authority, current-candidate CI/security and live proof remain incomplete.

Test Tools loading now preserves selected summary intent, sanitized v1
validation responses can be followed by a validated v1 replay, and confirmed
heartbeat-only streams retain their cursor version. The UI discloses v1
projection limits; the fallback does not prove the server's maximum version.
After five focused checks failed before the fixes, the generated profile
passed 72 selected tests. Fresh default/profile frontend suites passed
218/248, with build/CSP, 10 isolated browser checks each and local frontend
container builds. See the [change history](issues-fixes-changes.md).

The earlier generated default/profile backend suites passed 189/528 tests
with one profile real-provider skip. Both Compose stacks passed health,
unauthenticated denial, CSP and non-root checks, and offline infrastructure
checks passed. The
profile's nine deterministic scenarios passed while model quality, browser
evidence and provenance remained unverified in readiness. Hosted SDK tests
passed 143 after correcting read-only test state and working-directory
configuration; a pinned local secret scan found zero findings. These results
do not establish exact-head GitHub gates, registry provenance or live
behavior. See the [change history](issues-fixes-changes.md) for warnings and
the initial failed test attempts.

The summary-bearing case shape conflicted with the resolution commit guard.
Validated intent is now retained through deterministic resolution and
recovery without changing the proposal or its digest. Four focused generated
tests passed on disposable PostgreSQL, including both approval-mode fixtures
and a checkpoint-recovery fixture. A reproduced content-filter failure could
incorrectly advance the local graph; intermediate and final model responses now
fail closed on errors or incomplete execution, with no proposal or effect in
the graph regression. The final generated profile passed 127 graph, stage, MCP,
binding and event tests against disposable PostgreSQL, plus Ruff lint and
format. Root ran 125 tests with two adapter-not-selected skips. These results
do not prove hosted authority or live tool execution.

The existing-resource runbook now distinguishes profile migrations
`0010`/`0011` from `0007`–`0009`. A new read-only `inspect-tooling` action
checks their known state and rejects drift or an orphaned demo trigger
function; 22 generated-profile migration and
demo-data tests passed on disposable PostgreSQL. `0010` commits before its
separate runtime-role validation. Confirm authorization for these revisions
and synthetic seeding before any cloud write; live schema and privileges are
unverified. See [hosting](azure-foundry/hosting.md#phase-2-one-existing-resource-rollout-and-verification).

The owner selected `assigned_reviewer` for the current synthetic POC. Keep
requester and reviewer distinct and the protected self-decision flag off.
Microsoft's [session-isolation guidance](https://learn.microsoft.com/azure/foundry/agents/how-to/isolate-sessions-per-user)
requires the application to fence delegated users sharing a session; the
user-identity header does not confer downstream tool authorization. Verify
the case/session and reviewer mapping rather than assuming platform isolation.
The dedicated reviewer and first sign-in/MFA are pending; the owner-attested
personal-tenant isolation is not independent verification. Earlier source
and generated reviewer/identity runs each ran 53 tests with one PowerShell
skip. With portable PowerShell, source identity tests passed 53/53, but the
generated suite failed 1/53: a copied test references repository-only
`configure-entra.ps1`, intentionally absent from standalone output. The
unchanged bootstrap assertion moved to `tests/test_azure_entra_bootstrap.py`;
source and freshly generated identity tests then each passed 52/52 with
PowerShell available and no generated skip. Ruff lint/format passed on the two
affected test files. The complete generated profile scripts suite passed
68/68 with PowerShell and the approved HTTPS proxy via
`OFFLINE_TEST_PACKAGE_INDEX`. Its earlier unconfigured direct-PyPI attempt
failed TLS during offline image setup; that failure remains recorded. Actual
Graph write access and account creation remain unverified.
The owner's authorized handoff returned HTTP 400 on user creation. Its journal
recorded rejection and no assignment attempt; a subsequent read-only check
found the reviewer absent. The original request ID/body was lost, and a
candidate audit record is not conclusively linked. Diagnose and reconcile
before regenerating/revalidating the handoff; do not rerun the old handoff.
In-memory review probes also found future request-ID retention and
journal-save diagnostic gaps. Record these as non-blocking follow-up, preserve
the private journal, and reconcile before any authorized retry. See the
[change history](issues-fixes-changes.md).

The optional Order/Payment summary selector supplies bounded model input in the
opt-in local graph. No selection skips model and tool calls. Hosted execution
remains blocked pending independent user and run verification. The existing
API-to-Foundry call uses managed identity, not a delegated human token.
Foundry's documented custom-MCP user delegation requires a preview
`AgentBlueprint` endpoint and downstream scope, or separate interactive OAuth
consent. Neither has been proven for our invocation, case/run binding and
recovery. Persisted AgentServer client headers cannot safely carry bearer
proof; MCP remains default-deny. A read-only Foundry agent configuration
inspection reported endpoint authorization scheme type `Entra` and a
blueprint reference present. These do not prove `AgentBlueprint` endpoint
authorization, delegated credentials, consent, RBAC, per-run identity or
safe recovery. The separate documented OAuth path is not implemented or
verified.

The hosted stage now imports without the API-only FastMCP server dependency;
the generated hosted archive contains its portable data types. An earlier
local non-root, network-isolated hosted image imported the stage; 143 hosted
SDK tests and 40 generated MCP/stage tests passed separately. The stage is
still not wired to verified hosted authority or a live model.

Local integration now supplies an optional host-supplied per-run context seam,
rejects a different successful summary as fulfillment of the requested one,
and offloads MCP authentication from the event loop. Before the latest guard,
a generated graph, stage, MCP and binding suite passed 69 tests against
disposable PostgreSQL. The actual hosted resolver and correlated server
evidence after a lost response remain unverified.

Source search found `ToolStage` and `BoundMCPTransport` constructors only in
synthetic tests. The production hosted graph has no wired stage,
authenticated per-run resolver or MCP client factory. The local seam and
passing tests do not constitute a connected hosted demo.

Fresh generated-profile checks passed 27 seed/binding tests against disposable
PostgreSQL and 72 event-compatibility tests plus frontend build/CSP. The seed
preserves existing synthetic records and history. A future rejected Graph
creation can retain a validated request ID in its private journal, but the
original request ID and body remain unavailable and the existing handoff is
still pinned to the older script. After the run-binding change and before the
test move, the isolated root suite ran 124 tests with two expected
adapter-not-selected skips and the focused hosted publisher suite passed 20.
After the move, root ran 125 tests with the same two skips; the PowerShell
check passed without a PowerShell skip.

A deliberately crossed custom-wiring probe demonstrated a same-human,
same-case run mismatch, not cross-user or cross-case access. The local fix
requires `ReadRequest.run_id` and compares it to the independently resolved
MCP binding before case/DB reads. A generated profile passed 70 graph, stage,
MCP and binding tests against disposable PostgreSQL plus Ruff. This is a
consistency guard, not proof of authenticated human/run authority. No durable
server execution receipt exists; keep MCP unmounted or deny-all until
independent authority and safe recovery are verified.

The new generated hosted context's fully offline build failed because its
dependency-install layer was not cached for network-none and the approved
proxy could not resolve with networking disabled. A normal build subsequently
passed using the approved HTTPS proxy argument and cached dependency layer.
Its network-isolated, non-root host/import smoke passed, including required
`run_id` and missing-ID rejection. The exporter logged a failed DNS retry
under deliberate isolation, so remote telemetry is unproven. The first current
hosted SDK run failed while trying to write under read-only `/app`; the rerun
passed 143/143 with `--network none`, read-only root and writable `/tmp`
working directory. The local image is not registry provenance.

Microsoft's documented OAuth alternative requires per-user sign-in and, for
the current Azure-RBAC managed-identity caller, an explicit
`UserIdentityImpersonation/action` permission. The inspected direct
agent-scoped role lacks that explicit action; group/management-group grants,
effective access and consent remain unverified. The application must enforce its own user/session mapping;
the platform does not fence delegated users sharing a session. Microsoft's
foreground token-forwarding example prohibits persisting token-bearing
headers and is not a drop-in for this background/recovery flow.

**In Progress — partial local evidence, not complete or deployed.**
Acceptance and architecture are specified in the
[profile design](../profiles/order-resolution/overlay/docs/order-resolution.md#permissioned-read-tool-increment)
and [specification](order-resolution-specification-proposal.md#permissioned-read-tool-increment-maf-profile).
Source is uncommitted on baseline `8166f213`. Final integration and live
behavior remain **unverified**; exact-head CI/security have not run.
Read-only configuration inspection did not deploy the candidate, invoke a
live model, change permissions or write cloud state.
On an earlier working-tree snapshot, root/publisher tests passed 123 (2 skips)/20,
generated default/profile backend passed 189/480 (profile: 2 skips), hosted
SDK passed 142, frontend passed 192/222 (profile serial rerun after one
parallel timeout), both UI builds/CSP and backend Ruff checks passed, and
isolated history/Studio browser tests passed 2 per generated app. A
working-tree secret scan found zero leaks with the pre-existing local
validation directory excluded. Profile scripts ran 63 tests with one
offline-isolation build error caused by Docker TLS to the official package
wheel host; this is a **failed**, not passed, check. These results do not
verify exact-head CI, the security gate or hosted identity.
Additional regression-track checks passed: targeted backend 115, frontend
196, type-check and profile-configured Ruff; schema/privilege checks 3 and
MCP-enabled startup plus legacy recovery 2. An earlier full root run passed
124 with 2 skips when `TMPDIR=/tmp`; the preceding seven errors were caused
by setting temporary destinations inside the repository, which is prohibited
by the instantiator safeguard.
A bounded local security review found no vulnerabilities in the reviewed
changes, but did not complete the API security class or three tool/MCP test
modules; at that point no external advisory scan or exact-head security gate
had run.
Subsequently, 83 generated-profile security, MCP and binding tests passed
without skips against disposable PostgreSQL after restoring locked dependencies
offline. The first generated rerun had four import errors from using the root
environment without `fastmcp`; see the
[change log](issues-fixes-changes.md) for scope and remaining boundaries.
A fresh default generation then passed all 189 backend tests and Ruff checks
against disposable PostgreSQL after the stale CORS exposed-header test
expectation was corrected; the first full run failed that one test.
Fresh generated default/profile frontend suites passed 196/226 tests, builds
and CSP checks. The profile initially failed three tests during concurrent
testing and passed on a single-worker rerun; its failure cause is unverified.
Node engine and large-chunk warnings remain recorded in the change log.
A fresh profile backend ran 507 tests with one real-provider skip, while nine
canonical deterministic scenarios passed and the diagnostic readiness result
remained unverified with release blocked. PostgreSQL connection warnings remain
unexplained. Fresh default/profile browser suites each passed one Studio and
eight history/event fixture tests after correcting stale negotiation mocks; the
first browser run's failures are recorded in the change log.
A fresh profile Compose stack also passed migrations, loopback health `204`,
unauthenticated case denial `401`, CSP, non-root and checkpoint mode checks;
its disposable containers and volumes were removed.
Fresh default verification passed 52 tests without skips; its diagnostic
readiness remained unverified, with approval/recovery passed locally and
explanation/hint unverified.
The local source/generated dependency scan reported one high Zod advisory in
two lockfile copies and no critical or unclassified findings. Its actual
application impact remains unverified; disposition and follow-up are in the
[change log](issues-fixes-changes.md). This is not exact-head security.
The owner confirmed high and medium findings may be handled later for this
synthetic POC; critical/unclassified findings, security-critical checks and
missing, stale or failed required evidence retain their hard stops. Track the
Zod advisory and verify the exact-head gate; production rules are unchanged.
The four-case disposable local proof used fixture model responses, identities
and policy with real loopback MCP transport and PostgreSQL; it did not use a
live model or Entra. It is not integrated-candidate evidence.

The owner-approved proxy built a generated hosted image without cache after
locking `httpx2`/`httpcore2` to `2.16.2` and three other proxy-available
transitive versions. Hash and TLS checks and the patched `certifi` pin remain
in force. `pip check`, non-root offline server construction with a mock
application, and 142 hosted SDK tests passed; the tests used a writable
temporary working directory. A focused OSV query found no matches for the
five changed versions. This is local evidence for the uncommitted candidate,
not full security, exact-head CI or live-hosted verification.
The profile offline image also built without cache through the approved proxy
using the unchanged Dockerfile and stock base. Approved and rejected
network-isolated synthetic runs and `pip check` passed; the generated profile
script suite ran 66 tests with one PowerShell-unavailable skip. The offline
base image's inherited pip has public advisories. Local Dockerfiles now
hash-pin `pip==26.2`; a fresh rebuild regenerated default and profile projects
outside the checkout and built/smoke-checked all five base/profile API,
offline and hosted images. All reported `pip==26.2` and clean `pip check`;
evidence is under `/tmp/pr62-final-build-aKp3ty` with source archive SHA-256
`71b917e2528ddbf0579b82365e30b4f407888d2d581e83000cfc955d068efa29`.
These local build outputs are not registry digests or independent provenance.
The inherited pip still performs the bootstrap and remains in lower layers;
full image-security evidence is unverified.

- [x] Locally reject crossed same-human/same-case run requests before case/DB
  reads using the required run ID and independently resolved binding; 70
  generated-profile tests and Ruff passed. This does not establish authority.
- [ ] Wire the hosted stage and MCP client factory only with independently
  authenticated human/case/run authority; verify durable server execution
  receipts and safe lost-response recovery before enabling hosted reads.
- [x] Move the unchanged repository-only bootstrap assertion to the root
  suite; source and regenerated identity checks each passed 52/52 with
  PowerShell available, root ran 125 with two unrelated skips, and Ruff
  passed. The earlier generated 1/53 failure remains recorded.
- [x] Run the complete generated standalone scripts suite with PowerShell and
  the approved HTTPS proxy via `OFFLINE_TEST_PACKAGE_INDEX`: 68/68 passed.
  Its earlier unconfigured direct-PyPI attempt failed TLS during offline image
  setup and remains recorded; this is not exact-head CI.
- [ ] Demonstrate the four-actor permission matrix, default-deny middleware
  and independent MCP authorization, including zero dispatch on denial and
  tenant/case isolation.
- [ ] Preserve deterministic rules, approval and legacy checkpoint/replay
  behavior; verify correlated, sanitized actual events and timeline replay.
- [ ] Verify explicit synthetic migrations/seeds, repeatable identity-as-code,
  and independent generated default/profile builds and packaged assets.
- [ ] Run the local regression, security and exact-head CI checks; record
  failures and evidence for the actual candidate, not an earlier revision.
- [ ] Confirm recorded authorizations for the exact target and operations;
  obtain any additional scoped authorization needed for cloud identity,
  consent, migrations/seeds and synthetic live tests before those operations.
  Then verify fresh sign-ins, live model calls and trace evidence separately.

Partial generated backend, hosted and frontend test runs passed, as did
fixture-identity HTTP MCP/PostgreSQL checks; the
[evidence summary](../profiles/order-resolution/overlay/docs/order-resolution.md#evidence-and-acceptance)
records counts, warnings, skips and boundaries. An earlier Chromium history
v3-version assertion failure was fixed; latest isolated fixture history and
studio tests passed for both generated candidates; separate origin-security
(3) and profile signed-out (1) browser tests passed. Default Compose smoke
passed and tore down. The generated profile canonical contract/adapter suite
passed 9 tests against disposable PostgreSQL without skips, not live model or
hosted-tool evidence. Exact-head readiness evidence has not been produced
because the worktree is uncommitted. A local candidate snapshot and freshly
generated profile secret scan returned zero findings, with the exclusion and
boundaries documented in the linked evidence summary; it is not the GitHub
security gate or a final-candidate attestation. Offline hosted image build
failed due to package proxy availability and Docker TLS failures; startup was not run for
those failed builds. A separate private Dockerfile/wheelhouse proof passed
offline build and non-root startup, but does not verify the unchanged Dockerfile
or exact-head image; see the linked evidence summary. Those failures preceded
the owner-approved downgrade; hashes must remain enforced. A separate diagnostic build of the unchanged
Dockerfile via an alternate public package mirror passed locked-dependency
and non-root offline smoke, but that mirror is not approved provenance. The
later proxy build used the generated CI context; the default-index build remains
unverified locally. Hosted authority is blocked by missing verified
human-to-Foundry case/run delegation; the local bounded intent is not wired
into hosted execution. Dependency Review previously returned 403, but the
published baseline security gate passed on attempt 3 after the owner updated
the target repository's settings. This does not establish final-candidate
success.

A bounded local FoundryToolbox/middleware experiment observed 1/1 dispatch and
terminal execution for an allowed zero-argument call, 0/0 for denial, and 0/0
for a nested profile request rejected before dispatch. It used fixtures and
loopback MCP, not Foundry service, authentication or API-side binding; it
suggests possible adapter feasibility, not architecture approval or an
authorized solution. The hosted and input blockers remain.

Intake readiness CI and the rerun security gate succeeded at PR #62 baseline
`8166f213` after an earlier Dependency Review 403. Neither result establishes
CI or security status for this increment. Next: assess the inherited pip
advisories, investigate backend warnings, resolve hosted and input-contract
blockers, rerun affected checks and capture exact-head CI/security evidence;
do not infer authorization for cloud operations.

## PR #62: shared approval MVP and security gate

**Status: In Progress.** The implementation is integrated locally. The profile
keeps `assigned_reviewer` as the default and allows `app_users` only as an
isolated synthetic-development opt-in. The server binds mode and policy version
to each new case; existing strict and legacy cases retain their original
semantics. An admitted `Workflow.User` with delegated read/write/approve
scopes may submit and decide shared cases, including their own. Login or
tenant membership alone does not grant access. The legacy protected
self-decision flag remains off.

- **Acceptance, locally verified:** focused backend, hosted-agent and Studio
  tests cover server-side admission and case-bound authorization; strict and
  legacy preservation; authenticated proposal-bound decisions; history/event
  boundaries; idempotent synthetic effects; and fail-closed callback/replay.
  Compose smoke checks also passed for both generated candidates. These checks
  do not prove live Entra/Foundry behavior, cross-user Azure evidence or
  mixed-revision safety.
- **Security gate, implemented on the draft PR:** a workflow defines exact-head
  CodeQL coverage for supported Python, JS/TS and Actions, critical-only PR
  dependency review, OSV scanning of candidate lockfiles, Gitleaks source
  scanning, application security CI evidence and a named fail-closed gate.
  GitHub Dependabot alerts are disabled, so OSV covers candidate-level active
  dependency exposure instead of treating missing alert inventory as empty.
  Block critical or unclassified findings, verified
  secrets, failed security-critical checks and missing/stale/failed required
  evidence; track lower findings with owner, disposition and follow-up for
  this MVP. Production rules do not change; no model-review verdict exists.
  No green exact-head security-gate result or merge enforcement is verified
  yet. See
  [security details](azure-foundry/application-security.md#github-and-application-security-gate).
- **Latest exact-head results: CI passed; security gate blocked.** The first
  run [46755237201](https://github.com/ppenumatsa1/agent-blueprints/actions/runs/46755237201)
  for `ab4194c` found critical hosted-agent `certifi` advisory
  `GHSA-6q48-6c7w-9gw2` and exposed shared PostgreSQL state between generated
  candidates. Commit `1738b43` pins `certifi==2026.10.23` and isolates the
  profile database; readiness CI then passed [8/8 jobs](https://github.com/ppenumatsa1/agent-blueprints/actions/runs/46758990985).
  Its security run [46758990965](https://github.com/ppenumatsa1/agent-blueprints/actions/runs/46758990965)
  produced OSV reports with no critical or unclassified vulnerabilities, but
  the evaluator rejected valid `requirements*.txt` entries and omitted empty
  vulnerability arrays. Commit `9ec78ce` fixes that parser. The last fully
  verified exact-head candidate before this documentation-only closeout update,
  `010f801`, passed readiness CI
  [8/8 jobs](https://github.com/ppenumatsa1/agent-blueprints/actions/runs/46766213150).
  Its security run
  [46766213193](https://github.com/ppenumatsa1/agent-blueprints/actions/runs/46766213193)
  passed OSV, CodeQL, Gitleaks and application-evidence jobs, but Dependency
  Review returned HTTP 403 and the fail-closed gate failed. Dependency-graph
  availability remains unverified. No finding was waived, no threshold was
  reduced, and no Azure change was made.
- **Evidence:** local root contracts passed **121 tests (2 skipped)**;
  default/profile backend suites passed **188 / 424 tests (1 skipped)**;
  default/profile frontend suites passed **188 / 218 tests**; hosted SDK
  tests passed **140**; isolated browser suites passed **11 / 8**; publisher
  and infrastructure suites passed **20 / 9**. The generated Compose checks
  passed for both candidates. The deterministic evidence runner passed all
  nine scenarios, while the independent readiness report correctly remains
  `unverified` (validator exit 1). The previous exact-head CI for `5e5d53e4` passed
  [8/8 jobs](https://github.com/ppenumatsa1/agent-blueprints/actions/runs/46687482716).
  At intake CodeQL default setup and Dependabot alerts/updates were disabled,
  secret scanning and push protection enabled, and no rulesets were visible.
  These settings are not scan verdicts or proof of enforcement. Exact-head
  readiness passed at `010f801`, but the security gate has not passed because
  Dependency Review remains unavailable. This documentation-only update
  requires fresh exact-head checks. Branch enforcement,
  rollout and live shared-mode evidence remain unverified.
- **Next (2026-12-02):** first check exact-head workflow results for the latest
  pushed documentation commit. Then verify/enable Dependency Graph using a
  connected browser from Copilot CLI running natively on Windows, or the
  repository administrator UI. Rerun the exact-head gate and verify every
  required job and merge enforcement. If it passes, keep PR draft while
  rechecking the separate reviewer/MFA and operational prerequisites in the
  [closeout runbook](azure-foundry/hosting.md#pr-62-resumable-distinct-identity-closeout);
  only then reassess the scoped existing-resource rollout. If the 403 persists,
  retain the fail-closed gate and make no Azure changes. Prove revision
  compatibility or quiesce/drain old sessions and queued effects before shared
  submissions; account for in-flight work on rollback.

The following distinct-identity closeout is a historical baseline, not the
selected shared-mode execution sequence.

## PR #62: distinct-identity development POC parity

**Status: In Progress.** Acceptance: execute real MAF triage → policy →
resolution → HITL, persist authorized commit-ordered workflow events with
replay, retain native telemetry and URL privacy, and validate synthetic POC
scenarios using separate authenticated requester and reviewer identities.

- Graph, durable replay, and Studio integration passed local checks. The
  previous exact head `42bd538` passed
  [8/8 CI checks on attempt 2](https://github.com/ppenumatsa1/agent-blueprints/actions/runs/46669295926)
  after a browser dependency-download timeout; this update requires its own
  exact-head CI and live evidence remains pending.
- The user explicitly permits abandoning old development checkpoints. Local
  compatibility tests show the new graph rejects an old checkpoint without
  applying an effect; preserving or draining those disposable sessions is not
  a rollout prerequisite. Authorization and idempotency remain mandatory;
  actual Foundry behavior is unverified.
- Hosted failure completion is reconciled only from an authorized, case-bound
  acknowledged Responses operation with the matching completed failure output.
  Local API tests passed 52/52 with an SDK-shaped response fixture.
  `execution_complete` describes observed execution, not terminal checkpoint
  durability; a separate pinned-SDK fault test reproduced a completed response
  with a stale checkpoint. Live retrieval remains unverified.
- The final clean generated profile ran 404 backend tests with one optional
  real-provider skip and no failures, plus 132 passing hosted SDK tests. The
  earlier clean-backend run failed on an unavailable hosted-test dependency;
  the test boundary was corrected, not skipped. Local Psycopg connection
  ResourceWarnings remain.
- The general-purpose synthetic `ORS-001` through `ORS-009` adapter and
  deterministic business/technical evaluation passed locally. This is not
  evidence of live distinct-identity approval, hosted recovery or release
  readiness; the independent readiness result remains unverified.
- On 2026-12-01, a freshly generated profile from `1bdc245` again passed all
  nine canonical scenarios against disposable PostgreSQL with synthetic
  identities, and eight isolated Chromium checks passed with fixtures. The
  browser run emitted Node engine and bundle-size warnings. These separate
  local checks do not prove a combined live browser-to-Foundry path.
- Default/profile frontends passed 183/202 tests, builds, CSP and 33 isolated
  browser checks. Two profile tests initially timed out under concurrent load;
  the isolated rerun passed. Node emitted engine warnings and Vite reported
  large chunks. Local Compose passed using the provided package feeds after
  the public PyPI endpoint failed its TLS handshake.
- Self-decision stays disabled. A generic development reviewer is being
  prepared through an opt-in Graph desired-state reconciler; it assigns only
  the existing API approver role. The latest 29 offline reviewer regressions
  passed in both the source overlay and an independently generated profile;
  they cover the owner-attested exception and prior
  [review fixes](issues-fixes-changes.md#pr-62---reviewer-safety-and-two-phase-closeout).
  The default blueprint does not contain the provisioner. No reviewer has
  been created or assigned. The owner attested that this personal,
  single-operator tenant and API are isolated nonproduction; the attestation
  is not independent verification. Shared tenants and two-person workflows
  retain independent review.
- The requester and reviewer can exercise `ORS-002` and `ORS-003`. A requester
  self-decision denial is narrower than the canonical two-outsider `ORS-009`
  oracle. `ORS-005` remains blocked until an actual hosted interruption and
  continuation are proven.
- A prior synthetic trace's five 404 dependencies correlated with four
  state-store lookups and one task-store lookup. Safe operation labels have
  focused local coverage; SDK privacy #66, Azure Policy #65, browser tracing,
  and Foundry portal presentation remain unverified.
- Read-only preflight matched the owner-attested tenant, API, requester and
  absent reviewer, and inspected the approver role, existing permission
  indicators and member defaults. Effective Graph writes remain unverified.
  PostgreSQL accepted the guest administrator's full UPN; `0007` and
  `0008` are needed, and table ownership and the existing runtime role/default
  privileges were inspected. No migration was applied. The model security
  review returned no verdict; the user deferred the new GitHub and
  application security gate to the next iteration. It is not passed, and
  existing critical and security-critical checks remain required. The
  [two-phase runbook](azure-foundry/hosting.md#pr-62-resumable-distinct-identity-closeout)
  records the MFA handoff, scoped rollout and forward-only rollback. Existing
  broad deployment scripts are not safe for unattended existing-resource
  rollout; a scoped app rollout adapter remains pending. A bounded profile
  migration helper has local PostgreSQL coverage but is not live-verified.
  A 2026-12-01 read-only check found the database server `Ready`.
- Historical next action: the trusted-terminal reviewer handoff and MFA apply
  only if strict-mode live evidence is separately pursued. The selected
  shared-mode milestone does not require that reviewer.

### Backlog: GitHub and application security gate

**Historical status: Planned; now in progress before the selected MVP rollout.**
Acceptance: implement and verify the
[security gate](azure-foundry/application-security.md#github-and-application-security-gate)
with exact-candidate code scanning, supported dependency and secret checks,
application security tests and human finding triage. No AI-model assessment is
required. Evidence: a 2026-12-01 read-only GitHub check reported CodeQL
default setup not configured, vulnerability alerts and Dependabot security
updates disabled, and secret scanning and push protection enabled. These are
settings, not scan results. The current gate and next action are above.

The following sections record earlier snapshots and do not supersede this
current status.

## Software Factory playbook (`AGENTS.md`), Wave 1 POC cycle, Wave 2 triage, and trace/UI polish

**Status: In Progress — playbook implemented, Wave 1 local + live Azure POC
cycle completed, Wave 2 fixes and trace-readability / visual-only Studio polish
verified locally; exact-head CI and authorized Azure POC re-deployment next.** Acceptance: add a concise root `AGENTS.md`
aligned with `.github/copilot-instructions.md`, complete local full-stack
verification, run an explicitly authorized existing-resource Azure POC cycle
(`azure-poc-deploy`), triage observed defects without weakening security
safeguards, improve trace readability and Studio visual clarity without adding
UI features, and prove fixes with regression tests, exact-head CI, and live
re-verification.

Wave 1 live Azure POC evidence (existing resources only, `8efb33127f9bbabeb9718fb2b0e7b026c9085b5c`,
zero secret/identity/ingress drift, `ORDER_RESOLUTION_POC_SELF_DECISION=false`):
`ORS-001`, `ORS-004` (post-completion replay), `ORS-006`, `ORS-007`, and
`ORS-008` (all 3 variants) passed against live PostgreSQL, Foundry hosted
agent, and Container Apps with Studio v2, managed-identity SSE, Isolated Test
Tools, signed-out Playwright smoke, and a connected App Insights trace (0
duplicate spans, 0 unresolved internal hops). Two concrete defects were triaged
for Wave 2: (1) missing stages 4–6 observation flush under AgentServer
`resilient_background=True` (`completeness="incomplete"`, `6/12` events), and
(2) missing `proxy_ssl_verify_depth 4;` in `scripts/azure/deploy.ps1`.

Wave 2 + trace/UI polish evidence (local, pending exact-head CI and authorized
Azure re-run):
- Fixed background-task observation finalization via `stage_completion_observer`
  and detached-task `InvocationObservations` handling (preserving native
  MAF/AgentServer spans with zero extra spans) and persisted
  `proxy_ssl_verify_depth 4;` in `scripts/azure/deploy.ps1`.
- Added safe matched FastAPI route-template span naming (`http.route` +
  `span.update_name(f"{method} {route_path}")`) on API server spans while
  keeping fallback `"http.request"` for unmatched routes, added static
  allowlisted `blueprint.callback.operation` / `http.route` labeling on
  origin-only hosted callback spans (verified with
  `azure-monitor-opentelemetry-exporter==1.0.0b59`), and upgraded
  `profiles/order-resolution/verification/queries/workflow-transaction.kql` to
  surface API routes, callback ops, workflow stages, and failures without
  sampling away rows.
- Applied CSS-first visual-only polish to Workflow Studio (light/dark WCAG AA,
  zero new features/controls, CSP inline script preserved).
- Verified locally in isolated disposable environments (cleaned up after run):
  default backend `187/187`, Order Resolution backend `341` (`2` skips),
  hosted-agent `119/119`, root contract/instantiation `118` (`2` expected
  optional adapter skips), default frontend `121/121` + build/CSP + Playwright
  `studio-shell` `1/1`, Order Resolution frontend `131/131` + build/CSP +
  Playwright `studio-responsive` `13/13` (axe `0` violations) + `studio-shell`
  `1/1`, and Ruff lint/format clean.

Wave 1 local full-stack evidence (instantiated outside the repository against
disposable PostgreSQL/Compose stacks, ephemeral in-memory test credentials,
isolated Playwright contexts, and deterministic evaluations; all temporary
workspaces, containers, and test images removed cleanly after verification):
- **Root contracts & publisher (isolated `requirements-dev.txt`):** `117` root
  contract/readiness tests passed (`2` expected optional adapter skips) and
  `19` hosted publisher tests passed.
- **Supply chain, lint & format:** `verify_framework_supply_chain.py` passed
  (`agent-framework-core==1.26.0`), locked `uv sync` passed, and Ruff
  lint/format passed on both variants (`64` default files, `112` Order
  Resolution files).
- **PostgreSQL 17 backend, Hosted SDK & contracts:** default backend
  `187/187` passed; Order Resolution backend `340` passed (`1` intentional
  real-provider skip); Hosted Agent SDK loopback suite `114/114` passed;
  canonical Order Resolution contract suite `9/9` passed (`0` skips).
- **Deterministic native MAF eval & independent readiness validator:** `9/9`
  scenarios passed (`local_factory_status=passed`, `TECHNICAL-EXECUTION=passed`,
  `BUSINESS-OUTCOME=passed`), while release/model/browser/provenance checks
  honestly remained `unverified` (`release_status=blocked`,
  `gate_status=unverified`) locally without live Azure credentials.
- **Frontends, CSP & isolated Playwright E2E:** default frontend unit
  `121/121` (clean solo; 1 timeout under 4-way parallel CPU load), build, CSP,
  and Playwright `10/10` passed; Order Resolution frontend unit `131/131`,
  build, CSP, and Playwright `20/20` (including `13` responsive/axe checks
  across light/dark themes at 390/960/1440px) passed.
- **Disposable Compose stacks & offline hosted container:** generated default
  and Order Resolution Compose stacks passed config bind-mount checks,
  migrations, synthetic workflow smoke, `/healthz` (`204`), unauthenticated
  `/api/...` denial (`401`), CSP headers, non-root execution (`uid=10001`),
  and `0700` checkpoint permissions; generated hosted container passed
  `--network none` offline `ResponsesHostServer`/`prewarm` smoke
  (`uid=10001`).
- **Local coverage boundaries (honestly unverified locally):** generated
  `infra/tests` and `infra/validate.py` could not run locally because Bicep
  `0.49.2+` is not installed on the workstation (covered by exact-head CI
  `infra-validation`); local browser fixtures, Compose smoke, and hosted SDK
  loopback remain separate seams rather than a live Azure Foundry round-trip.

Next: run exact-head CI (`Readiness validation`) for the Wave 2 PR `#62` update,
then promote the CI-verified candidate to the existing Azure POC resources
(`azure-poc-deploy`) to verify live `ORS-001` (`12/12` events,
`completeness="complete"`), web proxy TLS, DB effects, and App Insights traces.
Keep PR #62 draft, `ORDER_RESOLUTION_POC_SELF_DECISION=false` (distinct
requester/reviewer Entra test accounts tracked separately for `ORS-002`/`003`/`005`),
the deployment plan **Approved / Not Validated**, and issues #65 and #66 unresolved.

## Reference-aligned Studio and stage capture in PR #62

**Status: Implemented; local verification passed; candidate CI is tracked on the PR.
Not deployed.** Acceptance: visible Workflow History, structured Start Workflow,
isolated Test Tools, real step timeline, authoritative Latest Output and
caller-authorized HITL; no Order Resolution RAG Evidence, Run Metadata or
protocol-debug panels. The reference is design evidence at
`maf-monorepo@45430753c5f3e75716ea3822d2b2b52fbb4f1c34`, not copied runtime code.

Implemented versioned, authorized Studio projections and a separate append-only
observation migration. Existing stage spans produce paired events; frozen
event-only batches retry without repeating effects. Capture completeness is
independent of business success. Retry storage is bounded process memory, not
restart-durable. Managed-identity async activity reads preserve TLS, bounded
admission/deadlines and per-tick authorization; SSE is a refresh signal, not
pushed stage data. Full timestamp precision and single-owner legacy fallback
are regression-tested.

Evidence: the isolated repository suite ran 117 tests with two existing optional
skips; hosted observation regressions passed, including real native MAF spans
and validation against the backend batch model. The fresh generated full hosted
SDK suite passed 114 tests with the documented hosted-first module path.
Fresh generated frontends passed
121 default and 131 profile unit tests, both builds/CSP checks, and 7 default
plus 20 profile Playwright checks (including 13 responsive/axe checks).
These are local fixture checks, not Azure or authenticated live UI evidence.
The default PostgreSQL backend suite passed 187 tests; the freshly generated
profile suite ran 341 with one intentional real-provider skip. The profile run
emitted psycopg unclosed-connection `ResourceWarning`s during tests; their
origin is not established by this run. Exact-head checks are tracked on
[PR #62](https://github.com/ppenumatsa1/agent-blueprints/pull/62).
Test Tools reports rules-only results: eight covered fixtures and three
not-covered integration cases are not Azure scenario passes.

Next: require exact-head CI and obtain separate rollout
authorization before migration/image publication or live verification.
Keep PR draft, self-approval disabled, the plan **Approved / Not Validated**,
nine Policy findings in #65 and SDK privacy in #66 unresolved. The existing
POC remains deployed with partial validation; this candidate changes neither.

## Historical approved telemetry and Workflow Studio follow-up in PR #62

**Status: Development POC deployed; validation partial.** Acceptance: reduce
successful fast polling and SDK noise while retaining errors, slow requests,
metrics, privacy-safe correlation, and connected API/Foundry/MAF/database
spans. Independently verify the reference studio's responsive
history, workflow/timeline, and approvals/evidence panels without unnecessary
framework upgrades or weaker authorization.

Evidence: baseline PR commit `f2bab49eb10141af175844be4b7b48f2a1730b5c` passed 8/8 in
[run 46055707335](https://github.com/ppenumatsa1/agent-blueprints/actions/runs/46055707335).
The baseline API and web were healthy on immutable images with protected
settings, identities and secrets preserved and self-approval disabled.
Version 13 was promoted but its callback base returned 404; corrected version
14 was fixed at 100% before the subsequent version-15 rollout. A fresh
version-14 ORS-001 completed with one claim, effect
and terminal event, and Application Insights linked API, Foundry, hosted and
MAF spans. Five callback URLs were sanitized, but 90 other hosted dependencies
contained query strings: overall URL privacy failed. Five HTTPX logs also
contained synthetic callback identifiers. Local controls protect tested Azure
Core spans, selected SDK and HTTPX logs, and tested HTTPX transport-exception
spans; optional HTTP header capture is disabled. Hosted tests passed 97,
publisher tests passed 19, and the isolated repository suite ran 116 with
two optional skips. Arbitrary parent exception spans remain outside the
tested privacy boundary. Disabling urllib instrumentation also removes
explicit urllib spans and duration metrics; HTTPX duration metrics in `http`
and `http/dup` modes may contain hostnames. A separate local bootstrap probe
still exported synthetic baggage through AgentServer logs and native spans.
Even without inbound baggage, a synthetic request through the Responses host
exported SDK-created response and conversation identifiers. A local handler
prototype still leaked a synthetic checkpoint identifier and exception
details; start-only span redaction misses later MAF writes. The SDK privacy
timebox expired with the gap unresolved. The user deferred the existing
[issue #66](https://github.com/ppenumatsa1/agent-blueprints/issues/66) for
the synthetic-only POC; keep it unresolved, not passed, and use that issue
for follow-up. Critical and security-critical checks still apply.

Candidate `b295634a049df2b410e24ef5e0cf8c36d96aa6cc` passed 8/8 in
[run 46309589933](https://github.com/ppenumatsa1/agent-blueprints/actions/runs/46309589933)
and was deployed as hosted version 15 at 100%. An earlier ORS-001 completed with
one claim, one effect and one terminal event. Compared with version 14,
checked query-bearing dependency URLs fell from 90 to zero and HTTPX request
messages from five to zero, while dependency counts remained 119 in each.
Fourteen log messages in each trace still matched a query-bearing URL pattern.
In a read-only non-tab comparison, the older v14 and v15 traces each had five
dependencies sharing a parent with storage-warning logs within one second;
they were marked successful in v14 and failed in v15. One-to-one correspondence
and meaning remain unverified. Each trace had one HTTP request with an
unobserved parent. Both windows had metric buckets but no trace-bound
metrics; preservation, full correlation and meaningful noise reduction
remain unverified. Hosted baggage arrival, error-path privacy, and resumed
trace correlation remain unverified.

The fresh post-rollout ORS-001 trace linked API → Foundry → hosted agent →
MAF; one API request had an unmatched upstream parent. Five of 119
dependencies failed with `404`. The checked dependency URL fields had no
query, UUID, or callback-path markers (v14 had 90 query markers). No failed
request or exception rows were observed, but 14 logs still matched a
query-bearing URL pattern. Privacy across all fields, metric preservation,
full parentage, and Foundry portal visibility remain unverified.

Verified v15 synthetic outcomes: ORS-001 completed with an authoritative
USD $7.90 partial-refund proposal, one claim, one effect, one terminal event,
and zero decisions. ORS-004 remains unverified: the first response was
already terminal, so pre-completion replay was not observed or attempted.
ORS-006/007 returned the expected missing/conflicting policy failures and
all three invalid ORS-008 variants failed explicitly as expected, each with
zero claims, effects, and decisions and one terminal event. See the
[v15 scenario evidence](azure-foundry/hosting.md#pr-62-v15-synthetic-scenario-evidence).

The Workflow Studio status and layout changes are deployed to the development
POC web app from `fd99bc7`, which passed
[exact-head CI 8/8](https://github.com/ppenumatsa1/agent-blueprints/actions/runs/46317965048).
The new web revision is ready and serves 100% of traffic. Isolated signed-out
Playwright smoke passed 1/1 and unauthenticated `GET /api/cases` returned `401`.
Authenticated UI and distinct-reviewer checks remain unverified. The API
revision and hosted v15 were unchanged; see the
[web rollout evidence](azure-foundry/hosting.md#pr-62-workflow-studio-web-rollout).

Next: investigate remaining telemetry gaps via authorized non-tab sources
independently of browser checks, obtain the ORS-004 pre-completion replay
evidence, and verify authenticated UI. Local Playwright remains isolated;
authorized synthetic live checks may also use the dedicated Edge test-profile
exception in the [deployment skill](../.github/skills/azure-poc-deploy/SKILL.md#live-browser-authentication),
reported separately from an isolated Playwright pass.
Missing distinct requester/reviewer authentication blocks only the affected
approval/rejection checks.
Keep PR #62 draft, preserve the case-bound approval policy, keep all nine
[policy findings](https://github.com/ppenumatsa1/agent-blueprints/issues/65)
unresolved, and the broader plan **Approved / Not Validated**.

## Development POC execution priority

**Signed-in identity: local candidate, not deployed.** Acceptance: display the
selected account in the Studio header, update it when the account changes,
and hide it while signed out without changing authorization. Evidence: focused
local frontend tests and an isolated mobile Playwright fixture; neither proves
live behavior. Next: verify the candidate with exact-head CI and separately
authorized live testing.

**Status: Completed for repository guidance.** Acceptance: prioritize the
smallest authorized synthetic end-to-end cycle on the current CI-validated
candidate, defer non-blocking refinements, and report unknowns without
weakening explicit safeguards. Evidence: `.github/copilot-instructions.md`
and draft [PR #62](https://github.com/ppenumatsa1/agent-blueprints/pull/62).
Next: apply the guidance to the pending Azure POC cycle; no live result is
implied by the guidance.

## Single-identity synthetic POC in PR #62

**Status: In Progress; Azure activation and acceptance remain blocked.**
Acceptance requires default-off behavior, the exact Entra operator and
application database/MI, an owner-issued grant for the exact pending hosted
proposal and outcome, an atomic protected audit, and no non-synthetic effect.
A disposable PostgreSQL fixture exercised approval/rejection, replay, revoked
trust from privilege drift, binding/payload tampering, expiry, and atomic
rollback using fixture Entra role labels. See the [operator
runbook](../profiles/order-resolution/overlay/backend/poc/README.md).
Next: review the candidate and verify the actual Azure application-database
principal mapping, role ownership, immutable deployed revisions and scope
before enabling the option. Neither production authorization nor firewall
rules are changed. Do not count unexecuted or multi-principal scenarios as
passed. The dedicated security review failed before producing a verdict and
must be repeated by an authorized reviewer before activation. A historical
API binary can act on a persisted self-approval without the new effect check;
binary rollback requires verified quiescence of all POC cases, grants,
effects, and sessions, not merely a clean journal.

## Explicit partial live acceptance in PR #62

**Status: Completed locally; deployed execution remains unverified.**
Acceptance: `create_results(case_ids=[...])` runs only explicitly selected
canonical cases, records every omitted case as `status: not_run`, and rejects
empty, unknown, duplicate, or unsupported selections before constructing a
live client. Default all-nine selection still fails closed on ORS-005.
Same-identity POC mode cannot select the distinct-actor ORS-009 oracle.
Evidence: three isolated generated-backend regressions passed on the change
based on `28b7da3541d4d24e2d7b5e6e76873d937c7c1349`. A later generated API
reproduction returned HTTP 422 for the old POC reviewer placeholder. Six focused
generated-backend tests subsequently passed with a stable reserved UUID,
collision refusal, and a mocked five-case driver that never grants or decides;
the complete 33-test acceptance module and Ruff checks also passed. An initial
format check failed before formatting was corrected. No live case was submitted.
Next: verify the integrated POC driver and record actual selected-case outcomes
without declaring omitted cases or the full matrix passed.

## Live acceptance oracle corrections in PR #62

**Status: In Progress; local checks passed, exact-head CI and Azure execution
pending.** ORS-004 must observe the same request identity while the case is
still nonterminal and compare the replayed terminal business outcome with the
original; a fast completion is `unverified`, not a pass. ORS-008 must observe
the actual invalid-evidence failure, no proposal, decision, action or recorded
approval request, and exactly one terminal event for every variant. Missing
or inconsistent evidence fails closed.

The previous driver reproduced false positives for these conditions in
focused generated-project tests. The corrected independent generation passed
38 acceptance tests and three PostgreSQL-backed tests, including local and
hosted approval-event accounting and all invalid-evidence variants. The
isolated root suite ran 114 tests with two existing skips. An initial format
check failed; the repository-specific formatter and lint checks then passed.
These results do not prove live Foundry execution, complete session visibility
or deployed provenance. Next: verify exact-head CI and the scoped deployment
and recovery prerequisites before collecting real selected-case evidence.

## Opt-in hosted image publication for PR #62

**Status: In Progress; local image path only.** Acceptance: independently
generated Order Resolution projects can stage the existing hosted source,
build a non-root `linux/amd64` image, and publish an explicit SHA-256 image
reference only while the endpoint has one recorded, fixed 100% prior-version
route. The existing remote source-build path remains the default. Ambiguous
creates cannot be replayed and trigger a route recheck; reconciliation also
rechecks the route on inconclusive reads. A version GET must report the
requested version and image.
Route reads are not atomic with creation and require coordinated single-writer
deployment. Neither an image reference nor an API observation proves source
provenance or the image actually executing in a hosted session.

Local evidence on base `28b7da3541d4d24e2d7b5e6e76873d937c7c1349`:
17 publisher tests, eight generated-project tests, 67 hosted tests inside the
image, and 114 isolated root tests with two existing skips passed. The pinned
SDK serialized the digest reference. A network-isolated synthetic-app probe
returned `200` from `/readiness` on port 8088. The first build against default
PyPI failed on a TLS handshake; a separate credentialless HTTPS mirror build
passed. The first image lacked a writable non-root home and failed server
construction; the corrected image passed construction. A healthz-only probe
timed out because `/healthz` returned `404`. The synthetic readiness probe
mocked prewarm and observability; a separate real-composition probe without
network or credentials logged authentication and telemetry initialization
failures, so it is not evidence of live identity or telemetry.
The credential-free CI workflow now runs the publisher regressions and builds
the generated hosted image; its network-isolated composition check mocks
prewarm and observability. This CI change has not run on an integrated head.

Next: integrate and independently review this change on the existing draft
[#62](https://github.com/ppenumatsa1/agent-blueprints/pull/62), verify its
exact-head CI, then use an authorized single-writer rollout and inspect the
registry, route, candidate configuration, identity and actual sessions. The
deployment orchestrator still defaults to remote source builds; no Azure
deployment, independent provenance, live acceptance or production readiness
is claimed. Existing failure-injection and release gates are unchanged.
Route restoration alone is not a verified binary rollback; see the POC
rollback constraints above.

## Windows asynchronous PostgreSQL startup in PR #62

**Status: In Progress; local acceptance passed, exact-head CI pending.**
Acceptance: the ordinary generated backend discovery command must exercise
the real asynchronous PostgreSQL security checks on Windows without a
process-wide policy override, skipped checks, or changed authorization.
At `1d36ebf0e920705c188344e7c15e9ca138706186`, the original three cases were
reproduced with two Psycopg Proactor `InterfaceError`s and one stream 503
assertion. Those failed runs remain evidence.

Windows tests now select native Selector loops through Python/AnyIO's scoped
`loop_factory` options; the process-wide policy is asserted unchanged.
Windows Uvicorn development/debug startup uses its supported
`--loop asyncio:SelectorEventLoop` option. Other platforms retain their
defaults; incompatible existing/embedded Proactor loops are not replaced.
Four focused checks passed, including real loopback Uvicorn HTTP activity
delivery and unauthorized-reader denial. The ordinary
`python -m unittest discover -s tests -v` passed 176 generated base tests
and 273 profile tests with one existing real-provider skip. Psycopg connection
ResourceWarnings remain disclosed. The isolated root suite ran 114 tests with
two existing adapter-selection skips; generated backend lint/format passed.
Selector socket/subprocess limitations
remain Windows development constraints, not proven production capacity.

Next: bind this candidate to exact-head CI on the existing draft
[#62](https://github.com/ppenumatsa1/agent-blueprints/pull/62).
Deployment provenance, firewall-preserving migrations and hosted recovery
gates remain unchanged and blocked.

## Hosted failure visibility and acceptance corrections in PR #62

**Status: In Progress; current-head CI and Azure validation remain pending.**
Acceptance: persist an immediate failed hosted start/resume and its case
failure/audit atomically without inventing a business outcome or checkpoint;
do not overwrite an existing failure, replay the failed operation, or authorize
a new decision against a recorded failed response. Delayed callbacks retain
the failure until a matching hosted completion. The UI hides decisions while
any case failure is displayed. The acceptance adapter waits for the actual
hosted handle and terminal state; passed failure scenarios require a successful
hosted-start claim correlation. Existing failures survive hosted callbacks
both before and after a failed operation is journaled; failed nonterminal
cases keep refreshing without exposing approval. Polling has a cancellable
60-second overall timeout, including reads. The protected acceptance endpoint
returns the server-generated request ID recorded on the original acknowledged
start claim; a replay or legacy claim without that ID cannot satisfy coverage.
A claim is not proof of outbound dispatch: independent telemetry and the
provenance gate remain mandatory. The full live nine-case producer stops
before submitting cases because ORS-005 native continuation is not
independently verified.

Local evidence on the follow-up candidate based on
`174eca3d9a6b02f5fe4d42f3e2ae4a360639d5c8`:
three generated API/MAF/PostgreSQL and Agent A loopback happy paths; all nine
canonical synthetic scenarios; 42 focused regression tests; generated base
backend 175 tests and profile backend 272 tests with one real-provider skip,
both under Windows Selector policy; hosted-agent 67 tests; generated base and
profile frontend 62 and 67 tests, builds and CSP; and Chromium local, history,
and production-studio checks of 1, 5 and 1 tests for each generated frontend.
Three real Docker isolation tests passed using the previously verified package
mirror, including approval, rejection, and capability-denial probes.
An additional loopback HTTPS probe observed a stalled response body time out
and the client socket close; this is not cloud-network evidence.
The isolated repository suite passed 114 tests with two adapter-selection
skips. These use synthetic identities, disposable local PostgreSQL, and a
loopback Responses fixture, not a deployment or live authenticated browser.

Earlier candidate runs failed: the original five regression checks had four
failures and one error; a pre-existing failure was cleared by a delayed
callback; scenario commands used the wrong directory or omitted the required
test database; fresh frontend and hosted environments lacked dependencies;
two frontend suites and the profile production-studio test had assertion
failures; a new negative-test assertion and Ruff formatting check also failed.
The fresh Docker isolation attempt using the default PyPI index failed before
running tests because the package download hit a TLS handshake failure; the
mirror-backed result above is a separate run.
An extra root-level Ruff invocation did not apply the generated project's
path-relative adapter ignores; the CI-style generated-directory lint and
format checks pass. An initial shorter HTTPS timeout probe did not establish
that its server handler was reached and is inconclusive. Corrected runs are
reported separately above. The previous
default-Windows-Proactor backend run remains recorded as failed; the scoped
startup correction above does not relabel it. The real-provider test remains
skipped. Historical
[CI run 45487881616](https://github.com/ppenumatsa1/agent-blueprints/actions/runs/45487881616)
passed all eight jobs for `8c2a8c909b27b23802b4ee71450e82a5ebfcd2e7`, not
this candidate; [run 45496167774](https://github.com/ppenumatsa1/agent-blueprints/actions/runs/45496167774)
passed at `174eca3d9a6b02f5fe4d42f3e2ae4a360639d5c8`, before these changes.

Next: review exact-head CI and establish an independently administered
builder/policy and fresh deployment observer before any Azure rollout. Verify
a firewall-preserving application path for migration
`0004_order_resolution_hosted_response_outcomes.sql` and
`0005_order_resolution_hosted_start_claim.sql`. Native hosted recovery,
later background failures, HTTP 429 replay safety and live identity remain
unverified; correlation metadata is not independent telemetry.

## Deployment-provenance preflight above PR #61

**Status: In Progress; deployment provenance remains blocked.** The
[copied advisory preflight](../blueprints/maf/workflow/docs/build-attestations.md)
requires an independently administered external policy and verifies three
exact OCI attestations through GitHub CLI. It matches the source and signer
identities and commits, numeric repository IDs, GitHub-hosted runner, standard
SLSA predicate, invocation, and exact subject name/digest in the same verified
result. It rejects malformed, mismatched and ambiguous evidence. A genuine
public GitHub-signed OCI attestation passed locally with `gh` 2.103.3; changing
the independently pinned repository ID failed. This was not a target image.
Synthetic unit tests cover the three-subject control flow and adversarial
mutations, not cryptographic verification.

The policy path alone does not establish independent administration. The
current local-context ACA builds and Foundry ZIP `remote_build` lack a trusted
source-to-built-image binding; no independent observer binds a live
revision/route/identity to these subjects. The preflight does not authenticate
the policy or verifier, inspect Azure, or authorize release. The existing
pre-OIDC failure-injection hard stop is unchanged. Next: independently
administer the trust policy and producer, establish exact checkout/input/output
binding and fresh independently controlled deployment observation, and verify
target isolation before any separately authorized rollout. Do not infer this
from synthetic tests or the public fixture.

## Hosted interruption evidence

**Status: Blocked.** A database read and clearing local flags cannot prove
native hosted continuation. The interruption scenario now blocks before any
adapter call; the live adapter refuses interruption and reconciliation and
keeps unresolved markers. Focused synthetic checks cover the refusal, not live
Foundry recovery. Next: verify native continuation and durable outcome evidence
independently before enabling the scenario. See
[cloud readiness](azure-foundry/readiness.md).

## Live acceptance credential boundary

**Status: In Progress.** Acceptance: require an independently configured HTTPS
origin before reading authentication; prevent bearer redirects and restrict
browser storage injection to that origin without weakening live assertions.
The model endpoint has a separate authorized HTTPS origin and redirect block.
The hosted Responses client and frontend API/stream fetches reject redirects;
ambiguous hosted creates remain unknown. Synthetic checks do not attest a
deployed endpoint, trusted factory, proxy, or real credential handling.
Synthetic checks cover the source and independently generated Order Resolution
profile; no live Entra or Azure call is evidence. Existing local browser suites
remain intact. Exact-head CI and a trusted configured origin remain unverified.
Next: review exact-head CI and independently authorize the live origin.
See [cloud readiness](azure-foundry/readiness.md) for configuration and limits.

## Hosted approval UI repair in PR #62

**Status: In Progress.** Based on `19e1837e2cb4d0781aa34ec7e345c5fed30b7a03`.
The generated Order Resolution API returns the selected host's decision channel
only alongside a pending handle; the UI binds that value instead of assuming
the local channel. The studio refreshes incomplete cases with authorized
reads, retries timed-out and transient refreshes, discards stale results, and
clears the case on authorization failure or sign-out. Source frontend: 59
tests; independently generated profile: 64 tests, build, CSP and three
Chromium origin checks. The isolated repository suite passed 114 tests with
two adapter-selection skips. A generated profile passed local automatic and
human-approval API/MAF/PostgreSQL happy paths and an Agent A loopback
composition with synthetic identities and a Foundry fixture. These are not a
deployed hosted agent or live identity evidence.

A default-Windows-Proactor run of the full generated backend suite failed
three of 251 tests: two Psycopg async errors and a stream 503 instead of 200;
one real-provider test was skipped. This remains a failed check, not a pass.
A separate Windows Selector-policy run completed 251 tests with the same
real-provider skip. All nine canonical scenario cases and their nine contract
test methods passed separately using the generated local API/MAF/PostgreSQL
adapter. No real-provider or deployed hosted-agent evidence is implied.

The generated profile's signed-out Chromium check initially failed at
`1591e20293bbfad351f54243f74fb471203bc274` because it inherited the base
title expectation. The profile now supplies its own title expectation; the
updated generated profile and unchanged base each passed that browser check
locally. CI is configured to exercise both independently generated frontends.
Next: verify exact-head CI and separately establish authorized live approval,
rejection, restart and recovery after provenance and isolation prerequisites.
No Azure resource or production-readiness validation is claimed.

## Acceptance harness contract repairs in PR #62

**Status: In Progress.** Starting revision: `19e1837e2cb4d0781aa34ec7e345c5fed30b7a03`.
The generated profile factory accepts the runner's target metadata and uses its
failure-auth setting. Hosted interruption remains blocked and does not use the
hosted-root setting. Failure evidence checks HTTP correlation
coverage by case, not by comparing HTTP request IDs to approval handles. The
live browser selectors match both the base and Order Resolution labels and read
the case ID from the form. Focused source runner tests and independently
generated backend and UI tests pass; the generated frontend build succeeds.
These are local fixture checks, not Azure evidence.

The recovery-evidence and token-safety fixes are integrated in the
[draft](https://github.com/ppenumatsa1/agent-blueprints/pull/62). Next: review
exact-head checks. Native interruption, reconciliation, deployment, actual
identities and live browser behavior remain unverified; the existing
failure-injection provenance hard stop remains in place.

## Fixed offline synthetic manual tests above PR #61

**Status: In Progress (local implementation and checks completed; draft/CI
review pending).** Verified parent:
`a78854c5fff4d4f518e9fea729d0bba0123ce2bb`.

| Acceptance criterion | Evidence and limitations |
| --- | --- |
| Shipped native execution, not a callback or fabricated result | `scripts/run_synthetic_manual_test.py` in the blueprint builds a dedicated image and runs the canonical MAF approval graph. Both native suspension/response decisions are checked against exactly one in-memory synthetic record. No application factory, business action, model, database or checkpoint is loaded. |
| Enforced boundary and negative checks | Actual Docker inspection gates start on network none, read-only root, UID/GID 65534, capability drop, no-new-privileges, no user mounts/devices/ports/credential environment and bounded resources. In-container denied external/metadata TCP and filesystem writes, capability/privilege/seccomp checks pass. Six actual altered container configurations are rejected before start. Eight unit tests cover capability/resource mutations, allowlisted context, symlinks, remote endpoints, credential exclusion and failure/timeout cleanup. |
| Independent instantiation | Three real-Docker tests pass in source, independent base and independent Order Resolution projects (nine executions total), and both generated CLIs pass approval/rejection. Generated images are built exclusively from their copied allowlists; no original-repository mounts or runtime imports. CI additionally makes the source checkout unavailable for generated checks. The profile's business workflow is intentionally not tested. |
| Regression evidence | Isolated repository suite: 114 tests, two inherited adapter-selection skips; new scripts pass Ruff 0.14.13 lint/format and `git diff --check`. Linux Docker 29.9.3 was used locally through Windows named-pipe transport. Default package-download TLS failed locally; a public HTTPS package mirror passed with unchanged lock hashes and TLS checks. Exact-head CI is pending, not inferred from local results. |
| Preserved controls and limits | Production authorization/separation of duties and disabled browser callbacks are unchanged. Fixed operator-only synthetic execution is implemented, **not** UI dispatch, a same-identity exception, atomic exception audit, domain-specific testing, durable recovery, Azure isolation or production readiness. The host/daemon/source/dependencies remain trusted; container escape resistance against arbitrary hostile code and immutable build provenance are not claimed. |

Next action: review the stacked draft and exact-head CI. Keep all drafts
unmerged; any browser integration or approval exception requires a separate
verified boundary. See the [operator guide](../blueprints/maf/workflow/docs/offline-synthetic-tests.md).

## Polling fallback containment above PR #60

**Status: In Progress.** Parent head:
`99b4303a209c983ca7d306fd6d23473476e85ff6`. Local PostgreSQL tests reproduce
shared-pool starvation without read admission and exercise bounded synchronous
GET admission, repeated stalls, fail-closed 503s, cancellation of a waiter,
real worker completion, business submission and rejection. The generated Order
Resolution path is also exercised. The limit is per store and at most four.
At the supported minimum pool size of two, one read is admitted for
compatibility; one stalled read can leave too few connections for the standard
business workflow. A local reproduction showed a submission timeout while a
simulated stall held a pool connection. At sizes of three or more, the limit
leaves two pool slots outside polling, but they are not reserved against other
traffic. Configure at least three for that limited protection.

On local PostgreSQL 17.12, the minimum-size correction passes six focused
source tests, six in an independently generated base project, and nine in an
independently generated Order Resolution project; both generated Ruff checks
pass. These include healthy minimum-size reads, the single-slot boundary and
release, and size-four business continuity. On the preceding head, full source
and independent base suites passed 168 each, and the independent profile
passed 235 with one real-provider opt-in skip, using the Windows selector
event loop; instantiation tests passed 8/8. Default Windows Proactor runs
failed in all three suites (each two Psycopg async errors and one stream
assertion failure); the selector reruns do not erase those failures. This does
not terminate stalled threads, guarantee business availability under other
traffic, or prove custom adapters, managed identity or network black-hole
recovery. Exact-head CI is pending.

Next action: review the draft and its exact-head CI; separately address bounded
I/O, authentication stalls, network recovery and production capacity.

## Remediation above PR #54

**Status: In Progress.** This work starts at PR #54 head
`11b4bb04c92626fddc3a50b135a8a6d0e379d52a`. Independent validation and
exact-head CI are required before drawing conclusions. Broad public
PostgreSQL firewall access remains a **HIGH production blocker**, tracked in
[#56](https://github.com/ppenumatsa1/agent-blueprints/issues/56). Firewall
changes are not authorized; deployment is conditional on exact-head tests
and verified safe target, isolation, permissions, and provenance.

| Acceptance criterion | Evidence and limitations |
| --- | --- |
| Same-identity development approval | **Blocked.** Same-user approval remains denied, including at the effect boundary. The synthetic adapter uses configured PostgreSQL; the runtime cannot verify isolation of storage, credentials, permissions, or network access. A flag or adapter declaration cannot establish that isolation. Independently verified isolation, trusted deployment provenance, and an atomic exception audit are prerequisites. |
| Manual test safety | The studio does not execute application-supplied manual-test callbacks, even in development. This is an interim control, not an isolated synthetic execution capability. Trusted profile code itself is not sandboxed; an audited fixed test path and its execution boundary require separate design and verification. |
| Stream availability | **Mitigated, not production verified.** SSE uses at most four cancellable async operations/32 streams per process, async bounded HTTPS key reads, and separate read-only PostgreSQL connections with five-second connection/statement/lock deadlines. It no longer submits synchronous work to an SSE executor or borrows the API pool. Tests cover actual locked-read cancellation/connection cleanup, HTTP cleanup, capacity recovery, token expiry and policy revocation. Custom components, managed-identity database credentials, and Order Resolution fall back to authorized polling. Library DNS resolver shutdown and TLS/network-black-hole recovery remain unverified. Polling is synchronous; its admission containment and remaining limits are recorded above. I/O deadlines remain **blocked**. The UI does not indicate polling mode. |
| Rollout and live acceptance | The manual workflow verifies exact successful CI/deployment run heads and a configured deployment-workflow path, checks the active-revision artifact, and defaults destructive injection off. Failure injection has a deliberate pre-OIDC hard stop because source-to-image/hosted deployment provenance is not independently attested; its Azure login and adapter steps are unreachable. The dedicated synthetic environment, scoped identity/RBAC, and reviewed adapter remain unverified. No in-repository workflow currently produces the deployment artifact; the producer path is unset. Firewall rules are unchanged; parent preflight still reports isolation and delegated consent unverified. No rollout or live acceptance is claimed. |
| Local checks | Successor 2026-11-24: isolated repository 105 tests/two adapter-selection skips; complete source and independent base backend discovery 162 each/no skips; independent profile backend 228/one real-provider opt-in skip; generated Agent A 63/no skips. Disposable PostgreSQL and explicit generated Agent A selection were used. Generated base verification 52/no skips; profile canonical contract 9/no skips. Source/base/profile frontend 54/54/56 plus builds/CSP; source and generated base offline browser suites 1 local + 5 history/optional/protocol/activity + 1 production studio each. No live calls. Builds retain >500 kB chunk warnings and backend fixtures emit non-fatal open synchronous-connection ResourceWarnings. |
| Follow-on verification | Successor is based on verified `766d8e46c13447deb10a9a1903e12af296163818`. Generated-profile formatting uses locked Ruff 0.14.13 with the generated 100-column configuration. Source/base CI now use full discovery and generated browser CI uses all three offline suites. Exact-head CI is tracked on the successor draft PR; [historical run 45309564583](https://github.com/ppenumatsa1/agent-blueprints/actions/runs/45309564583) at `b7004af4316a419f7b5afd0048a388e9c2af9705` remains failed, not reclassified. The hosted failure runner validates HTTP status, hosted metadata, and exact synthetic-nonproduction target identity for the App Insights consumer; no live telemetry or failure injection is verified. |
| E2E behavior and manual execution | Protected `e2e/local.spec.ts` and `e2e/live.spec.ts` are unchanged. Optional-adapters Chromium coverage exercises evidence display, projection-failure isolation, ordinary approval, and non-execution of legacy callbacks. It does not complete isolated synthetic execution; that capability remains **not implemented**. |
| Other review gaps | Lost-ack tests use a supplied remote ID; an operational source and verification of that ID remain unproven. Acceptance fault controls default off and require operator authorization and revision binding, but have no enforced non-production environment boundary. |
| Independent review correction | The initial read-only review found repeated JWKS fetching on every heartbeat. A five-minute per-application identity cache, single in-flight fetch, 30-second unknown-key/failure refresh throttle, and pre-I/O malformed-header rejection replace that behavior. Expired keys are not a failure fallback. Regression coverage exercises cache reuse, rotation, expiry, failure backoff, concurrent fetch rejection, and cancellation recovery. The independent read-only follow-up found no actionable issue in that correction and retained the disclosed reliability limitations. |

Next action: inspect independent review and exact-head successor CI, retain
both drafts, and separately establish bounded polling/network recovery and
verified isolation before considering any same-identity exception. Retain
production separation of duties, issue #56, and the production-readiness block.

## UX stack Layer 5: read-only protocol context

**Status: In Progress.** Stacked on PR #53 head
`3bdf2646095383583445e0cea04d34d0658c694f`.

| Acceptance criterion | Evidence and limitations |
| --- | --- |
| Explicit, limited context | Each installed adapter requires a click for a selected authorized case. Only a validated status enum is provided; a consumer may transmit it on a later agent run. No workflow client, IDs, payload, prompt, output, or tool contents are provided. |
| Protocol boundary | AG-UI `Context` input and CopilotKit v2 context hook integration points only; no agent run, events, tools, mutations, or protocol-conformance claim. Trusted adapter code is not sandboxed; cleanup cannot be enforced. |
| Failure isolation and accessibility | Focused synthetic unit/axe, failure, and browser checks pass; adapters cannot be sandboxed and cleanup can fail. |
| Independence and evidence | Default dependencies contain no optional protocol packages. A separate local check type-checks and exercises AG-UI core 1.0.4's schema and CopilotKit React core 2.0.0-rc.53's actual hook against a synthetic consumer; no real provider or remote service is verified. Clean generated base/profile and exact-head CI remain pending; preserved local/live E2E specs must remain unchanged. |

Next action: complete validation and open a stacked draft, without merging or
deploying. The inherited profile telemetry fixture mismatch remains disclosed.

## UX stack Layer 4: optional studio adapters

**Status: In Progress.** Stacked on PR #52 head
`f16a4f504f3a80f98819a8750058cabf6778559d`; draft and exact-head CI pending.

| Acceptance criterion | Evidence and limits |
| --- | --- |
| Safe evidence | An optional typed profile projection displays text only for an already selected authorized case. The application must explicitly allowlist safe values; the UI neither fetches evidence nor verifies the projection's privacy. |
| Synthetic manual tests | Superseded by the remediation above: callback execution is disabled in all environments because the browser cannot enforce isolation from real effects. |
| Isolation | Missing, disabled, throwing, or failed adapters leave the base workflow usable; focused adapter and accessibility tests cover these boundaries. |
| Standalone and browser | Browser and independently generated build/test checks are pending. Existing protected local/live specs remain unchanged. |

Next action: finish generated-project and exact-head CI verification; do not
merge or deploy. The inherited profile telemetry fixture mismatch remains
unmodified and broader profile backend success is not claimed.

## UX stack Layer 3: live activity

**Status: In Progress.** This work is rebased on PR #51 head
`14a709e0f682db3776e92ed9cdc194369fecaf47`; the stacked draft and its
exact-head CI remain pending.

| Acceptance criterion | Evidence and limits |
| --- | --- |
| Privacy and authorization | Stream ticks revalidate the token and case policy; only a fixed refresh and heartbeat are emitted. Security tests cover unauthenticated, denied, revoked and invalid-cursor requests. |
| Late commits and replay | PostgreSQL 17 late-commit test shows a fresh authorized snapshot includes an older late commit. Browser reconciliation replaces snapshots and does not infer a commit watermark; concurrent inserts may need another scan. |
| Lifecycle and failure | Case/account cleanup aborts requests and stops waiting for token acquisition. Streams end after 30 seconds; refresh plus 20 seconds of sustained connection resets the failure budget. Three short or failed attempts lead to reauthorized polling. Scans start at most every 15 seconds and cap at 50 pages/60 seconds; overflow is explicitly shown in the UI. |
| Local and generated verification | Rebased focused UI tests (33), build, both history/browser specs, and six stream-security tests pass. Before rebase, fresh independent base/profile UI suites passed 38/40 tests, builds and browser specs; their CI-selected PostgreSQL backend suites passed 128/177 tests (one profile opt-in skip). Isolated repository suite passed 105 tests with two documented skips; full exact-parent revalidation remains pending. |

Inherited Layer 2 profile telemetry fixture mismatch remains disclosed and
unchanged. No cloud changes or later adapters are included. **Next action:**
open the stacked draft, finish generated and exact-head checks, and keep merge
disabled. The stream deadline cannot cancel a stalled synchronous database or
identity worker, which can retain a pooled connection until it returns; see
the bounded remediation and polling limitation above.

## UX stack Layer 1 acceptance

**Status: implemented locally; stacked draft PR and exact-head CI pending.**
This layer is frontend-only and depends on the frozen PR #49 snapshot
`57794230845939471c00fc2e7994815492bc9ada`.

| Acceptance criterion | Scoped evidence |
| --- | --- |
| Generic generation-time profile boundary | `WorkflowStudioProfile` owns title, description, labels, disabled capability flags, payload projection/rendering, and optional decision binding; the default profile contains no order/refund/shipment/customer vocabulary |
| Reusable workflow studio components | `StudioShell`, `RequestComposer`, `CaseSummaryPanel`, `ApprovalPanel`, and `CaseMetadataPanel` adapt the existing `WorkflowCase`/`WorkflowClient` without changing protected endpoints or auth semantics |
| Security and recovery preservation | Focused tests cover signed-out behavior, submit/open, approve/reject, reviewer UUID validation, idempotency reuse after failure, scoped client behavior, recovery/failure visibility, account isolation, and axe checks |
| Later layers remain disabled | History, live activity, evidence, manual tests, AG-UI, and CopilotKit render only as `Not enabled`; no later-layer runtime was added |
| Generated independence and browser boundary | Focused instantiation verifies copied profile/component/test/browser files and rejects source references to `agent-blueprints` or `maf-monorepo`; a new production-build Chromium spec passes while PR #49's existing local/live specs remain byte-unchanged |
| Local validation | Base frontend 12 tests pass; fresh profiled generation 14 tests pass; base/generated production builds, base CSP, preserved local Chromium, new production-build Chromium, focused instantiation, and the required 105-test repository suite with two documented adapter-selection skips pass without Azure credentials |

**Next action:** open the Layer 1 draft PR against
`ppenumatsa1-integrate-azure-foundry-fleet`, require exact-head CI, and keep
history/activity/evidence/manual-test/AG-UI/CopilotKit work in future stacked
layers. No backend/cloud change or production readiness is claimed.

## UX stack Layer 2 acceptance

**Status: implemented; draft PR #51 is open above Layer 1 PR #50, and the
authorization/pagination correction is locally verified. Exact-head CI is
green for the bounded-scan revision.** This is a separate draft stacked above
Layer 1 PR #50 (`ppenumatsa1-ux-layer-1-studio-shell`), not a merge or
deployment.

| Acceptance criterion | Local evidence |
| --- | --- |
| PostgreSQL-backed case history | Existing `wf_cases`; fixed SQL tenant plus owner/reviewer predicates and status filtering select keyset candidates. The configured `AccessPolicy.authorize_read` is applied before public pagination; at most 1,000 candidates are checked over 10 batches of at most 100 per request. If more candidates remain before the authorized page is complete, the API returns a generic 503 with no partial items or cursor, never silently dropping permitted records. The stricter-policy regression verifies denied owner/reviewer rows, cursor position, deny-all metadata, and 1,000-candidate exhaustion. Six focused PostgreSQL history/security tests and all 136 backend tests pass. |
| Durable activity | Committed `wf_audit` only, fixed safe event mapping, unknown events excluded; no payload, actor, request/checkpoint ID, prompt, model output, or tool content. Event mapping/privacy coverage passes; native MAF continuation remains separate. |
| Contract safety | Versioned API response schemas, bounded page size/cursors, and frontend runtime validation. Existing single-case and decision APIs remain compatible. |
| Reusable studio UI | Generic profile-driven sidebar and timeline support status filter, refresh, keyset paging, loading/empty/error states, and stale-response suppression. Each new request generation resets `loadingMore`; deferred-load tests cover history-filter changes and activity-case switches, including the re-enabled load-more control. Frontend unit tests include axe checks. |
| Independent generation | Base and Order Resolution outputs previously passed verification suites (52 and 61 tests), frontend suites (19 and 21 tests), builds, and separate history/studio browser specs. The generated Order Resolution hosted-agent suite passed 63 tests. Its PostgreSQL backend suite ran 190 tests with two explicit skips and one unrelated pre-existing failure in `test_live_client_uses_response_correlation_id_for_telemetry_pair` (telemetry includes an extra `http_status` field). These local results predate the current correction; exact-head CI run [45294440225](https://github.com/ppenumatsa1/agent-blueprints/actions/runs/45294440225) passed all seven jobs at `bfcbe1e6ee31945942c45422799374ddb026aeb1`, including generated validation. PR #49 `local.spec.ts` and `live.spec.ts` remain byte-for-byte unchanged against the parent. |
| Verification | Current source: six focused PostgreSQL/API-security tests and all 136 backend tests pass; frontend 21 tests, production build, CSP check, and history/studio browser specs pass. Repository `python -m unittest discover -s tests -v` passes 105 tests in an isolated environment with `requirements-dev.txt` (two documented adapter-selection skips). Vite reports the existing >500 kB chunk warning. Exact-head CI run [45294440225](https://github.com/ppenumatsa1/agent-blueprints/actions/runs/45294440225) passed all seven jobs on `bfcbe1e6ee31945942c45422799374ddb026aeb1`. |

No evidence, manual-test, streaming, AG-UI, CopilotKit, or optional adapter
work is included. No Azure resource or firewall change is authorized or
claimed. **Next action:** obtain human review of PR #51; disclose the inherited
local Order Resolution telemetry test failure. Do not merge or enable
auto-merge.

PR #17 merged into `main` at
`0c1297cc8e93c62f69d61d0eb3bdabf3c27c683d`, with parents
`de1cbe4cc3a93f2473a6f8f5f9e063d1ae278fa3` and final #17 head
`1a3e7c75f2ff5ffa8ef055e474a7ea5fb6d2a397`. The merge tree
`f4623d919f75ec4f6d5bf2d9f4e365a1bdcaa124` matches the PR #17 head tree.
Exact-main run
[45027884271](https://github.com/ppenumatsa1/agent-blueprints/actions/runs/45027884271)
passed all six jobs for that historical baseline. PRs #36, #37 and #40 are
merged into current `main` at
`49932ee0cd61ee653a5f86be0f43873cec197ff9`; that exact main revision is the
base for the #39 evaluation follow-on. Green CI is not blueprint completion,
release readiness, or Azure deployment approval.

## Local Azure/Foundry integration acceptance

**Status: Completed for local integration; Azure API/web runtime and database
connectivity verified; hosted business execution and production unverified.**
The integration starts at exact main
`886b628fdea02f9089c385b4ed0fc46d90f375e8`. Accepted sources are
A `708a4185abe149526c606477de02cd57c5d90a9c` (#45),
C `722fc4e32937df4bd94678ec12380cac2a7c84df` (#48; runtime TLS fix
`509fb0b20c80fa8e436de4ac782f618c47f38bd3`),
B `b09877c219d3b9ec813614d879f5e1897729b254` (#47), and
D `9336176459cf38c367c8956849ceac32ffa98cbc` (#46).
Their exact-head owner CI is green. Runtime integration revision
`920a339777e23be85c34402afb7fb4322ca26e02` supplies the following
local evidence. Later owner follow-ups record TLS/provenance evidence and
enforce image-owned CA configuration in the generated-image guard; application
runtime bytes are unchanged.

| Acceptance criterion | Scoped local evidence |
| --- | --- |
| Native MAF and separate hosted/business persistence | Source backend 124 pass; fresh generated backend 169 pass, one explicit real-provider opt-in skip; hosted 41 and publisher 9 pass |
| Authenticated human prebinding, terminal replay, one effect, null hosted checkpoint columns | Isolated PostgreSQL 17 authority/composed-wire suite 13 pass; terminal retries do not redispatch Responses |
| Exact business contract and generated independence | Generated verification 61 pass without skips, including both actual adapters and all ORS-001..009; root 87 pass with two disclosed adapter-not-selected skips |
| Canonical protected API image and system trust | Backend-only production image/import/composition guard passes; normal hosted `app.main` Docker command/lifespan reaches health `204` and protected `401`; actual PostgreSQL TLS confirmed; wrong hostname and untrusted CA rejected |
| Local stack, frontend, infrastructure, and evidence boundaries | Compose API/web/PostgreSQL healthy; source/generated UI 9/10 pass, builds/CSP pass, Chromium render passes; infrastructure 17 plus base 9 pass and Bicep compilation/lint pass; generated Ruff 87 files pass; evidence keeps cloud/production unverified and release blocked |

Builds use supported credentialless HTTPS `PYTHON_PACKAGE_INDEX` and
`NPM_REGISTRY` overrides without disabling TLS, hashes, or lockfile integrity.
Synthetic certificate trust is confined to disposable test containers;
deployment must not override image-owned `SSL_CERT_FILE`. Existing test
connection ResourceWarnings and the Vite chunk-size warning remain disclosed,
not waived production checks. Harness import-path/database setup failures were
corrected before the final complete suites passed; no tests were removed.

**Next action:** draft PR #49 now includes the generated startup correction at
`2ef516107b47f57ea266021b2651ca13b235bd3e` and the frontend upstream-TLS SNI
correction at `9d5a66315f223cb424b70a20679cd6d950f47ffb`. ACR runs `ch5` and
`cha` produced immutable API and web digests. The sole active revisions
`aborsfoundpv2n45-api--final-2ef5161` and
`aborsfoundpv2n45-web--final-9d5a663` are healthy. Live checks returned API
`/healthz` `204`, unauthenticated `/api/cases` `401`, web root `200`, and
proxied web `/healthz` `204`; API startup logs record successful
managed-identity `database.connect`. The final API binds the active hosted
identity and `Hosted.Workflow.Invoke`, while prohibited local runtime settings
remain absent. No business action was invoked. Preserve this exact revision,
image, endpoint, configuration, and log evidence; then complete only the
separately authorized hosted/browser/evaluation checks. Remove the temporary
broad E2E firewall rule after E2E and replace it with actual API outbound
addresses plus the operator address only if still needed. Production
authorization remains unverified. The original architecture HTML remains
unchanged.

The later observability rollout exposed an independent generated-image
packaging blocker before any replacement was created: the API bridge copied
`bridge.py` and `client.py`, but `client.py` now imports the app-owned
`credentials.py` module. The generator now owns an explicit typed three-file
manifest and validates it against the complete transitive relative-import
graph, rejecting both missing and unrelated sibling modules. Focused generator
and infrastructure contracts pass 17 tests, the independently generated
PostgreSQL 17 selection passes 164 tests, and the normal backend-only image
build imports `bridge`, `client`, and `credentials` from one image package
before composing `ResponsesWorkflowHost`. This is source/package evidence, not
new cloud acceptance. Deployment may resume only from a green exact-head run
and in a separately authorized immutable rollout that replaces the failed
revision.

## Hosted durability correction checkpoint

**Status: local correction passed; deployment remains blocked.** The hosted
pending transition and native decision-handle binding now commit atomically
with the hosted binding and audit event. The replay path verifies or repairs
the exact handle/channel under the same row locks, so a binding failure cannot
strand a pending proposal. The Responses client also obtains authorization
before claiming a fresh durable operation: token failure sends no POST and
leaves no claim, while ambiguity after a possible send remains fail-closed.

Evidence passed locally: two focused PostgreSQL regressions, 63 source hosted
tests, 166 independently generated PostgreSQL/backend tests with one explicit
provider-opt-in skip, 63 generated hosted tests, nine canonical ORS contract
tests without skips, 105 repository contract/readiness tests with two
documented adapter-selection skips, and generated/source Ruff checks. No cloud,
workflow, database, RBAC, firewall, or network state changed. Require green
exact-head CI before any separately authorized immutable deployment.

## Immutable deployment and signal checkpoint

**Status: Azure runtime deployment and the bounded version-9 signal comparison
passed; production release remains blocked.** Exact source
`a302e939810283bce47867b8fa088374f3d204ad` passed all seven PR #49 jobs in
[run 45275635199](https://github.com/ppenumatsa1/agent-blueprints/actions/runs/45275635199).
The separately authorized rollout published active hosted
`order-resolution:9` and API revision
`aborsfoundpv2n45-api--a302e939`. The API image is pinned to
`sha256:6991536d9cf23efd9bdf1b21a94d1c9bddaa245a151d4b709a13235905eebf79`;
the unchanged web revision `aborsfoundpv2n45-web--0000002` remains pinned to
`sha256:f8a43d68c38707a61ab60b673401427d0c7266d1ebb3dde04a602c07bf3a9ce7`.
Deployment verification passed 32/32 checks: API health `204`, protected
unauthenticated request `401`, web root `200`, web health `204`, and API-UAMI
PostgreSQL login with `sslmode=verify-full`, TLS 1.3, and system trust.

The bounded comparison invoked exactly two synthetic cases. The automatic case
completed with one PostgreSQL synthetic effect and zero real or external
effects. The second case remains durably pending HITL with no decision, claim,
effect, terminal event, approval, rejection, or resume. Version-9 evidence
passed 16/16 checks: spans changed from 276 to 243, API spans from 74 to 26,
hosted spans from 202 to 217, pooled-borrow `database.connect` spans from 52
to zero, MSI token spans from 54 to 52, and Foundry data-plane dependencies
remained 128. Physical database-open visibility remained, stable privacy-safe
workflow stages were present, and exporter failures, optional A365 startup
exceptions, raw-content rows, and payload markers were all zero.

**Unresolved next actions:** obtain a distinct delegated reviewer and execute
the authorized HITL resume/link proof without weakening reviewer separation.
PostgreSQL firewall hardening is deferred. Retained read-only evidence shows
the broad `temporary-e2e-public-remove-after-e2e` rule plus five narrow
Container Apps rules, while the environment advertises 407 possible outbound
addresses. The repository supports a temporary exact-IP operator rule in
`scripts/azure/migrate.ps1`, but no replacement API and operator path has been
validated with the broad rule absent. No firewall or network change was made.
PR #49 remains draft, open, and unmerged.

## Azure/Foundry Workstream C

**Status: In Progress.** The cloud application increment adds an SDK-free
hosted-workflow port, explicit `local` versus `hosted` composition, API-UAMI
caller tokens, Azure PostgreSQL managed-identity/password configuration,
verified TLS requirements, bounded connections, explicit runtime/migration
identity separation, and restart reconciliation for ambiguous hosted outcomes.
The API UAMI is the sole PostgreSQL runtime principal. The hosted identity
calls the protected `/api/internal/hosted/v1` boundary with the fixed
`Hosted.Workflow.Invoke` app role and receives no database configuration.
Durable case/conversation/channel binding, case-bound idempotency, exact
Agent A operation-journal conversion, and business-only hosted
pending/decision/effect/completion state leave local checkpoint columns null.

Acceptance evidence is local only: 117 source-backend tests, 117 tests in a
fresh generated generic backend, 159 tests in a fresh generated Order
Resolution backend, the ORS-001..009 adapter contract (9/9), 68 root tests
with two expected unselected-adapter skips, and source/generated frontend
suites with 9/9 or 10/10 tests plus build/CSP passed. A PostgreSQL 17 and
loopback HTTP test composes Agent A's live `HttpHostedBusinessStore` and
`ResponsesClient` with C's exact journal types, covers restart/duplicate
no-replay with changing opaque platform call IDs, revocation and changed-intent
negatives, post-terminal approved/rejected command replay through Agent A's
acknowledged journal without a second Responses dispatch, and one
decision/effect with null checkpoint fields.
Fresh generated Compose built through approved package proxies, ran explicit
migrations, became healthy, and returned root `200`, health `204`, and
protected API `401`. The canonical backend image also exports
`SSL_CERT_FILE=/etc/ssl/certs/ca-certificates.crt` so bundled libpq/OpenSSL
discovers the same readable system bundle selected by
`PGSSLROOTCERT=system`; `verify-full` remains mandatory. An isolated
PostgreSQL 17 image proof passed normal `app.main` startup and reported TLS in
`pg_stat_ssl`; a trusted certificate for the wrong hostname and an untrusted
CA both failed certificate verification. The
[application security contract](azure-foundry/application-security.md)
records the identity matrix, Agent A interface, Agent B outputs, OBO decision,
and recovery behavior. Draft PR [#48](https://github.com/ppenumatsa1/agent-blueprints/pull/48)
contains the Workstream C implementation. Next action: obtain draft-PR review
and exact-head CI,
then run the listed live-only checks after integration and authorized
deployment. No Azure resource or live RBAC/configuration was changed here.

The TCP-readiness correction from [#38](https://github.com/ppenumatsa1/agent-blueprints/issues/38)
and current MAF-native patterns are in merged #37. PR #39 is being reconciled
directly onto current `main` without replaying #37. Its new exact-head
validation is required; earlier stacked-branch CI does not validate this
baseline.

## Azure/Foundry Workstream B

**Status: In Progress - ready for independent validation, not deployed.**

Starting from exact main
`886b628fdea02f9089c385b4ed0fc46d90f375e8`, Workstream B adds the
[historical deployment plan](https://github.com/ppenumatsa1/agent-blueprints/blob/cb2bb16d2ea40af339a3865b417a1ac4a3048345/.azure/deployment-plan.md),
infrastructure-only azd
descriptor, modular public-network Bicep, Azure CLI deployment orchestration,
infrastructure contract
tests, and the [operator evidence](azure-foundry/infrastructure.md). East US 2
is selected without a split-region design for `gpt-4.1-mini`
`2025-04-14` on `GlobalStandard` capacity 10. Read-only evidence found enough
model quota/capacity and dependent-service quota. Azure CLI mode validates the
authorized active context and reports the unrelated azd mismatch without
blocking; explicit azd mode still fails closed.

Acceptance evidence: Bicep build/lint and 17 infrastructure contracts pass; the
root suite passes 68 tests with two expected adapter-selection skips; all new
PowerShell/Python files parse. No Azure resource, RBAC assignment, database
principal, migration, deployment, rollback, or teardown was executed.
Deployment generates an independent Order Resolution project, requires the
Agent A/C hosted and managed-identity interfaces, patches only the generated
nginx upstream to the exact API FQDN, and prohibits the source blueprint,
synthetic application selector, local workflow host, and file checkpoints.
The protected API state boundary and API-only PostgreSQL access are established
before publication. The pending hosted identity receives only a dedicated API
application role before the same journaled version is required active; hosted
code receives no direct database access. Agent Consumer assignment additionally
uses only the official exact agent scope derived from validated project output
and the fixed publisher agent name; wider or another-agent scopes fail closed.
The hosted app role authenticates service identity only; API-owned exact
human principal/case authority bound to the server-selected conversation and
channel must exist before Responses dispatch and cannot be inferred from the
hosted token. Foundry user/session/call values are opaque platform correlation,
not human authority; no caller-selected session or actor metadata is sent.
Exact final A `708a4185` plus final C `722fc4e3` (all-six CI run
`45087843018`) generation produced
byte-identical owned files, built/imported the canonical no-dev backend, and
passed nonconnecting wire composition. The integration coordinator
independently reports default Docker CMD/app lifespan passed against isolated
PostgreSQL 17 with inherited image CA setting, verified TLS, health `204`, and
protected `401`; hostname and trust negatives failed closed. B did not rerun
that suite. The exact generated web target also passed unchanged `npm ci`,
production Vite build, and CSP verification through the credentialless HTTPS
npm proxy. C's TLS code parent `509fb0b2` owns the canonical image
`SSL_CERT_FILE`; B deploy contracts
prohibit overriding the image default. Canonical packaging evidence is
complete.

**Next action:** independently validate the exact PR revision, supply the
deployment-specific hosted endpoint/agent-name/administrator/journal values,
review Azure CLI provider what-if, and approve resource
inventory, cost, identity, and public-network controls before deployment.

## Reconciled engineering backlog

The foundation and the integrated review do not establish blueprint
completion or deployment readiness. The issues below retain their own
acceptance criteria, dependencies and required independent evidence.
Deferred work remains deferred; critical security checks are not waived.
The [issue and fix journal](../blueprints/maf/workflow/docs/design/issues-changes-fixes.md#2026-11-22---issue-and-fix-status)
records the current review snapshot, scoped evidence, and next actions. Its
open PR references do not imply those changes have merged into this branch.

| Area | Open tracking issues | Next action |
| --- | --- | --- |
| Hosted identity, execution and recovery | [Caller binding #22](https://github.com/ppenumatsa1/agent-blueprints/issues/22), [host and checkpoints #19](https://github.com/ppenumatsa1/agent-blueprints/issues/19), [lost-response recovery #20](https://github.com/ppenumatsa1/agent-blueprints/issues/20), [external effects #32](https://github.com/ppenumatsa1/agent-blueprints/issues/32) | Implement and independently verify the security and durability boundaries. |
| MAF adopter extension patterns | [Reusable model, agent, prompt, tool and executor patterns #35](https://github.com/ppenumatsa1/agent-blueprints/issues/35) | Specify typed framework-native extension contracts and prove each in an independent synthetic generated application. |
| Independent readiness | [Trust and contract approval #21](https://github.com/ppenumatsa1/agent-blueprints/issues/21), [evaluations and browser hints #25](https://github.com/ppenumatsa1/agent-blueprints/issues/25) | Obtain authorized trust and produce actual evidence; retain unverified outcomes. |
| Azure and operations | [Infrastructure #18](https://github.com/ppenumatsa1/agent-blueprints/issues/18), [managed PostgreSQL #24](https://github.com/ppenumatsa1/agent-blueprints/issues/24), [telemetry #26](https://github.com/ppenumatsa1/agent-blueprints/issues/26), [live identity and accessibility #27](https://github.com/ppenumatsa1/agent-blueprints/issues/27), [deployment #28](https://github.com/ppenumatsa1/agent-blueprints/issues/28) | Close offline prerequisites, validate access and obtain approval of the concrete deployment plan before live validation. |
| Developer experience and demonstration | [Cross-platform tooling #23](https://github.com/ppenumatsa1/agent-blueprints/issues/23), [measured local demo #29](https://github.com/ppenumatsa1/agent-blueprints/issues/29) | Verify supported environments and record a representative end-to-end run. |
| P1 reference application and later work | [Permanent standalone reference #30](https://github.com/ppenumatsa1/agent-blueprints/issues/30) is P1 and still requires separate repository authorization; [ACA runtime #31](https://github.com/ppenumatsa1/agent-blueprints/issues/31), [Specification Studio #33](https://github.com/ppenumatsa1/agent-blueprints/issues/33), and [later blueprints #34](https://github.com/ppenumatsa1/agent-blueprints/issues/34) remain separately scoped. | Track the P1 deliverable without creating a repository absent authorization; preserve out-of-phase boundaries for the remaining items. |

The #17 row-level acceptance evidence below remains more detailed. In
particular, #28's offline prerequisites are distinct from authorized live
deployment; deployment is expected to produce evidence for hosted/cloud
issues and need not wait for all live verification to close.

| Requirement or capability | Phase | Status | Acceptance criteria | Evidence or PR | Next action |
| --- | --- | --- | --- | --- | --- |
| Three-repository architecture and boundaries | 0 | Completed | Document Specification Studio, Agent Blueprints, and App/API Blueprints and their handoff. | [Overview](software-factory-overview.md); [PR #1](https://github.com/ppenumatsa1/agent-blueprints/pull/1) | Update architecture when decisions change. |
| Reference analysis, catalog, and engineering standards | 0 | Completed | Document reference evidence, framework-native blueprints, and engineering boundaries without claiming unverified deployments. | [Analysis](reference-repository-analysis.md); [catalog](blueprint-catalog.md); [standards](engineering-standards.md); [PR #1](https://github.com/ppenumatsa1/agent-blueprints/pull/1) | Reassess compatibility as blueprints are implemented. |
| Repository licensing | 0 | Completed | Select and include a license for the public repository. | [MIT License](../LICENSE); [PR #1](https://github.com/ppenumatsa1/agent-blueprints/pull/1) | Retain third-party notices when code is reused. |
| Supplied interactive architecture source | 0 | Completed | Include the original HTML without fabricating a replacement; retain its source bytes and identify it as a historical baseline. | [Original HTML](software-factory.html); [PR #2](https://github.com/ppenumatsa1/agent-blueprints/pull/2) | Preserve the supplied source. |
| Prototype and production readiness contracts | 0 | Completed | Schemas and fixtures preserve per-requirement results, protect critical gates, disclose prototype limitations, and represent reviewed production risk acceptance. | [Policy](readiness-contract.md); [PR #2](https://github.com/ppenumatsa1/agent-blueprints/pull/2) | Independently review scenario contract and trust setup. |
| Living tracker and Phase 1 plan | 0 | Completed | Track status, acceptance criteria, evidence, and next actions; keep work packages independently verifiable. | [Plan](implementation-plan.md); [PR #2](https://github.com/ppenumatsa1/agent-blueprints/pull/2) | Update with each meaningful PR. |
| Cross-framework Order Resolution specification | 0 | Completed | Define a versioned framework-neutral scenario set for triage, policy retrieval, deterministic resolution, authorized human decisions, idempotency, restart recovery, and evaluations while requiring native framework checkpoints and separate application persistence. | [Proposal](order-resolution-specification-proposal.md); merged PR [#40](https://github.com/ppenumatsa1/agent-blueprints/pull/40) is included in current `main`. | Obtain a human readiness decision on the specification, then map it independently to each future framework blueprint with implementation-specific evidence. |
| Executable Order Resolution acceptance contract | 0 | Completed | Encode exactly `order-resolution-spec/0.1.0` and `ORS-001` through `ORS-009`; preserve decimal USD round-half-up refunds, approval/action/outcome rules, explicit evidence failures, and separate business versus technical assertions without adding a runtime. | [Fixture](../scenarios/order-resolution/README.md), [root contract tests](../tests/test_order_resolution_contract.py), and merged [PR #42](https://github.com/ppenumatsa1/agent-blueprints/pull/42). | Framework mappings must preserve its normalized outcomes while adding implementation-specific evidence. |
| Generated MAF Order Resolution application | 1 | In Progress | Preserve default generation; add one explicit independently owned profile using FastAPI, React, PostgreSQL, Compose, native MAF workflow/checkpoints, deterministic proposals, authorized decisions, fail-closed policy evidence, durable synthetic effects, native evaluation, and no source runtime dependency. | Merged [PR #44](https://github.com/ppenumatsa1/agent-blueprints/pull/44) supplies the application and merged [PR #41](https://github.com/ppenumatsa1/agent-blueprints/pull/41) supplies durability/effect safety. Draft [PR #43](https://github.com/ppenumatsa1/agent-blueprints/pull/43) integrates evaluation/readiness. A fresh external generation passed 147 backend tests, 10 frontend tests plus build/CSP, `ORS-001` through `ORS-009` with no skips, native deterministic technical/business evaluations, an unverified independent readiness report, source-independence checks, and Compose root `200`/health `204`/protected API `401`. Native MAF retains checkpoint ownership. | Obtain exact-head six-job CI and independent review. Keep real downstream guarantees unverified/#32-blocked; real model quality, browser evidence, trusted provenance, deployment, and production readiness remain incomplete. |
| MAF modularity foundation and supply-chain guard | 1 | In Progress | Separate sibling backend/frontend contexts and API/lifecycle responsibilities, use canonical imports without compatibility shims, preserve native recovery, reject the compromised `agent-framework` umbrella distribution, verify the approved core wheel against the canonical `uv.lock`, and ensure generated-verifier failures and skips fail CI. | PR #11 merged to `main` as `587e6cc1abc23a67845c8193d486cc65c8b52854`; PR #17 and the approved-wheel guard are included in `main`. The then-current exact-main run [45027884271](https://github.com/ppenumatsa1/agent-blueprints/actions/runs/45027884271) passed all six jobs, including source/generated locked installs and rejection tests. Current #37 integration evidence is tracked separately below. | Preserve the canonical lock and hash verification; keep runtime and hosted claims scoped to evidence. |
| Versioned database migrations | 1 | In Progress | Preserve fresh-database creation and safely adopt only an exactly recognized legacy baseline; never stamp unrecognized or later-owned schemas. | Integrated `SPEC-12`, `backend/migrations/baseline.sql`, migration-aware startup and runtime least privilege passed in #17 `maf-core` and `maf-independent` jobs on `b633539` / run 44955776238. Historical PR #16 run and PostgreSQL 16 tests are separate; managed restore/version operations tracked in [#24](https://github.com/ppenumatsa1/agent-blueprints/issues/24). | Verify against the selected managed PostgreSQL target and backup/restore operations; do not infer Azure support from local tests. |
| Generated-project documentation | 1 | In Progress | Copy adopter/operator guides and all eight design documents; map requirements to implementation/tests, maintain the evidence journal, distinguish current/planned capability, and verify links/copy inclusion. | Exact-main run [45027884271](https://github.com/ppenumatsa1/agent-blueprints/actions/runs/45027884271) passed the generated documentation and link checks after #17 merged. | Keep copied documentation synchronized and preserve the no-readiness boundary. |
| Cross-platform developer experience | 1 | In Progress | Maintain uv-based portable lock, Ruff/format, locked source/generated installs/builds, and usable editor tasks without shared runtime dependencies. | Run [44955776238](https://github.com/ppenumatsa1/agent-blueprints/actions/runs/44955776238) passed locked source/generated jobs on `b633539`. Headless generated debugpy/DAP was owner-reported; macOS, Restricted Mode and interactive UI remain unverified. Track [#23](https://github.com/ppenumatsa1/agent-blueprints/issues/23). | Verify remaining platform/debugger evidence against a named revision; any tree/base change requires exact-head CI. |
| Privacy-safe observability | 1 | In Progress | Use one supported global provider per runtime, enable native MAF instrumentation only with sensitive/message capture disabled, and verify connected hosted traces rather than row presence. | PR #49 version 5 on `acf2911b76b470d5b7254d97ba2b6934f5444ddb` passed the bounded start-trace gate. Trace `9ff606620c4a4d728da127c531ffef40` has one privacy-safe hook-created `invoke_agent` root, 101 hosted spans, 37 API spans, 193 hosted logs, 136 resolved parent edges, exact conversation/case/version/deployment/Foundry bindings, and zero exporter errors, AppExceptions, raw-content fields, synthetic payload leaks or pending effects. The two unmatched parents are the expected external caller and explicitly marked non-exported AgentServer platform contexts. The verifier now queries dependency roots and validates the two-component distributed forest; focused tooling tests pass. Resume/link proof is still blocked by the distinct reviewer credential. | Obtain the assigned reviewer credential and verify the resume trace plus explicit durable link; retain the start proof and do not infer model/token spans on deterministic execution. |
| Reusable MAF extension patterns (#35) | 1 | In Progress | Demonstrate independently needed application config and authorization around direct MAF `Agent`, `@tool`, `Executor` and `WorkflowBuilder`; retain explicitly versioned prompts and an independent generated fixture. | Merged PR #37 removes redundant `ModelClientFactory`, `AgentDefinition`, `build_chat_agent`, and `ToolRegistry`; direct MAF composition, `ModelSelection`, `PromptAsset`, and request-scoped `ToolAuthorization` remain. Current merged state includes #36's external-effect boundary and #40's Order Resolution proposal. Exact combined-head evidence is recorded in merged PRs and current-main Actions. Arbitrary trusted callbacks remain unsandboxed; absolute non-bypass is unverified. Consequential effects remain restricted by #32. | Keep #35 and hosted capabilities in progress/unverified. |
| MAF evaluation extension (#25) | 1 | In Progress | Define app-owned datasets, rubrics, deterministic checks and thresholds; map native MAF results strictly to selected-contract readiness checks; preserve failed/unverified semantics and source/generated independence without making unsupported quality claims. | Merged PR #39 supplies the mapper without an evaluator framework. Draft [PR #43](https://github.com/ppenumatsa1/agent-blueprints/pull/43) uses native MAF `Evaluator`, `LocalEvaluator`, `@evaluator`, and `evaluate_agent()` in the generated Order Resolution profile. Local deterministic business and technical results pass; the independent validator remains unverified without trusted attestation. | Obtain exact-head CI and human review. Keep #25 open until actual model and browser evaluation evidence and independent provenance exist. |
| Foundry-first infrastructure staging | 1 | In Progress | Stage restrictive Bicep/azd paths without provisioning resources or claiming live connectivity. | Exact #17 run [44960731511](https://github.com/ppenumatsa1/agent-blueprints/actions/runs/44960731511) passed `maf-infrastructure` and generated infrastructure checks on `8b3c357`. Network, identity, cost and Azure behavior remain unverified. | Preserve no-provisioning boundary; infrastructure checks do not establish deployment or live connectivity. |
| Locked developer tooling dependency integration | 1 | In Progress | Keep one canonical uv lock, install source/generated environments reproducibly, lint/format and build independent generated projects. | Integrated lock includes dependencies from #13 and #14; exact #17 `maf-core`/`maf-independent` jobs passed at `b633539` in run 44955776238. Workstream #13 remains independently reviewable; no PR is superseded by aggregate evidence. | Compare feature delta/tree when sequencing merges; see [#23](https://github.com/ppenumatsa1/agent-blueprints/issues/23); rerun exact-head CI for later changes. |
| Cross-cutting implementation quality | 1 | In Progress | Before approval, remove shims/forwarders/obsolete paths, duplicate code, unused dependencies and stale config; preserve behavior and update dependent tests, Dockerfiles, CI, docs and generator. | [Acceptance gates](implementation-plan.md#cross-cutting-pr-acceptance-gates); [canonical structure](../blueprints/maf/workflow/docs/design/projectstructure.md); [engineering journal](../blueprints/maf/workflow/docs/design/issues-changes-fixes.md). | Review remaining cleanup and rerun focused regressions plus exact-revision CI for any resulting tree change. |
| Versioned business database baseline | 1 | In Progress | Explicit schema-owner migration, per-revision drift checks, restricted runtime startup, data preservation, future upgrades and recovery/rollback limits. | [PR #16](https://github.com/ppenumatsa1/agent-blueprints/pull/16), [run 44940559106](https://github.com/ppenumatsa1/agent-blueprints/actions/runs/44940559106) passed five jobs for `eb898f6`. Combined source/generated backends passed 68 tests each locally on PG 16.15 and 17.12 at `af3955a`; exact #17 `maf-core` and `maf-independent` checks also passed at `b633539` / run 44955776238. Earlier failures and unverified outcomes remain in the [journal](../blueprints/maf/workflow/docs/design/issues-changes-fixes.md). | Live restore and hosted identities remain unverified. |
| Combined engineering integration | 1 | In Progress | Run source/generated security, durability, migrations, telemetry, independent acceptance, Compose, UI, and offline IaC together; preserve exact contracts and failed/unverified outcomes. | PR #17 merged into `main` at `0c1297c`; exact-main run [45027884271](https://github.com/ppenumatsa1/agent-blueprints/actions/runs/45027884271) passed all six jobs for that historical baseline. The current #37 integration commit `245cbe2` passed all six jobs in exact-head run [45040560075](https://github.com/ppenumatsa1/agent-blueprints/actions/runs/45040560075), with GitHub merge-ref/tree verification recorded in the #35 row. | Human review; green CI is not readiness or Azure deployment approval. |
| Synthetic business scenario and approved contract (P1-01) | 1 | In Progress | Approve a non-destructive scenario and exact contract digest, with explicit criticality and profile gates. | [Scenario and golden cases](../scenarios/order-adjustment/README.md); [test-only API adapter](../blueprints/maf/workflow/backend/tests/order_adjustment_adapter.py); independent authorized exact-contract review tracked in [#21](https://github.com/ppenumatsa1/agent-blueprints/issues/21). | Obtain and independently administer approval of the exact contract bytes. |
| Normalized evidence and decision inputs (P1-02) | 1 | In Progress | Map test results, artifacts, baseline contracts, and human decisions to explicit IDs and scope. | [Synthetic runner](../blueprints/maf/workflow/backend/tests/evidence_runner.py); [input and trust schemas](../contracts/); [validator tests](../tests/test_readiness.py); independent result provenance in [#21](https://github.com/ppenumatsa1/agent-blueprints/issues/21). | Independently administer and protect result attestation and human decisions. |
| Executable readiness validator (P1-03) | 1 | In Progress | Verify traceability, evidence bytes and freshness, criticality, decisions, and profile gates; reject invalid evidence as proof of passing. | [Validator](../readiness/validator.py); [acceptance tests](../tests/test_readiness.py) | Verify trusted provenance, human authority, and repository protection. |
| Readiness CLI and machine-readable report (P1-04) | 1 | Completed | Consume approved inputs, preserve outcomes and disclosures, emit a report, and use profile-appropriate exit codes. | [CLI](../readiness/__main__.py); [tests](../tests/test_readiness.py); unsigned synthetic results produce an unverified report. | Independently administer trust and result provenance. |
| Local development stack (P1-05) | 1 | In Progress | Start React, FastAPI, PostgreSQL, and Docker Compose; automated tests need no Azure credentials, while interactive sign-in uses existing Entra configuration. | [Blueprint](../blueprints/maf/workflow/README.md); source/generated Compose checks passed in exact-head run 44955776238 (UI 200, health 204, protected API 401, private checkpoint volume). | Verify interactive Entra and accessibility under [#27](https://github.com/ppenumatsa1/agent-blueprints/issues/27). |
| PostgreSQL startup readiness | 1 | In Progress | Gate source/generated CI and Compose startup on final loopback TCP readiness, with bounded failure; never treat the temporary initialization socket as service readiness. | [#38](https://github.com/ppenumatsa1/agent-blueprints/issues/38) records socket-ready/TCP-unready observations on disposable PostgreSQL 16.15 and 17, an initial failed `createdb`, and a TCP-gated 72/72 source/generated retry on historical head `8b3c357`. The correction merged in [#17](https://github.com/ppenumatsa1/agent-blueprints/pull/17) as `0c1297c`; exact-head [run 45027444227](https://github.com/ppenumatsa1/agent-blueprints/actions/runs/45027444227) passed six jobs, including source and generated Compose checks. #58's historical head `9f9e16f` passed seven jobs in [run 45412773532](https://github.com/ppenumatsa1/agent-blueprints/actions/runs/45412773532); its same-tree head `787766c` passed seven in [run 45418532803](https://github.com/ppenumatsa1/agent-blueprints/actions/runs/45418532803). #59 head `88de9e4` passed seven in [run 45419227019](https://github.com/ppenumatsa1/agent-blueprints/actions/runs/45419227019). Earlier #60 head `7398ad9` passed seven in [run 45444899975](https://github.com/ppenumatsa1/agent-blueprints/actions/runs/45444899975); later heads require their own CI. | Review current-head CI and merge this documentation reconciliation before considering #38 closure. Local/CI evidence does not establish Azure managed PostgreSQL readiness. |
| Independent blueprint instantiation | 1 | In Progress | Generate a self-contained project that builds, runs and tests without this repository; keep its synthetic readiness report distinct from trusted evidence. | [Generator](../scripts/instantiate_maf.py); `maf-independent` passed at exact #17 head `b633539` in run 44955776238. Synthetic report remains unverified (approval/recovery passed; explanation/hint unverified; unsigned validator exit 1). Independent trust/provenance tracked in [#21](https://github.com/ppenumatsa1/agent-blueprints/issues/21). | Continue independent trust administration; schema validation is not a release gate. |
| Business state, approvals, and idempotency (P1-06) | 1 | In Progress | Persist isolated business and approval state and prevent duplicate or unauthorized database actions across both specified crash windows. | [Core tests](../blueprints/maf/workflow/backend/tests/test_core.py), including both worker-kill windows; exact #17 `maf-core` and `maf-independent` jobs passed at `b633539` in run 44955776238. External effects remain outside this guarantee. | Preserve tested local guarantees; do not claim universal exactly-once behavior. |
| Consequential external side-effect authorization and idempotency (P0) | 1 | Blocked | Before consequential remote effects, require service-specific authorization, verified downstream idempotency and authoritative reconciliation; otherwise fail closed and use manual resolution rather than retrying an ambiguous effect. An outbox only persists intent; it cannot deduplicate an external effect after a lost acknowledgment. | The opt-in local pattern and separate durable synthetic downstream are exercised by `backend/tests/test_external_effect.py`; it passes a shared five-second budget, treats timeout as unknown, and reconciles before retry. Its `case:{id}:action` key covers one immutable action per case; future proposal-version/action/target identity follows merged #40. See [architecture](../blueprints/maf/workflow/docs/architecture.md). This is not evidence for a real service or a Python sandbox. Track [#32](https://github.com/ppenumatsa1/agent-blueprints/issues/32), #20 and #22. | Independently verify real adapter enforcement of deadlines, authorization, retention and reconciliation before consequential effects; keep #32 open. |
| Authenticated FastAPI service (P1-07) | 1 | In Progress | Validate Entra tokens, scopes, roles, and record access; support optional delegated OBO and explicit errors. | [API security tests](../blueprints/maf/workflow/backend/tests/test_security.py); exact #17 `maf-core` and `maf-independent` jobs passed at `b633539` / run 44955776238. Synthetic principals do not establish live Entra/OBO; track [#27](https://github.com/ppenumatsa1/agent-blueprints/issues/27). | Verify live Entra/OBO with separately authorized configuration; rerun exact-head CI for later tree/base changes. |
| Accessible React client (P1-08) | 1 | In Progress | Use MSAL and show submission, status, approval, rejection, and error states without service secrets. | Source/generated frontend tests, build and CSP passed in #17 run 44955776238 on `b633539`; live sign-in and accessibility assessment remain outstanding under [#27](https://github.com/ppenumatsa1/agent-blueprints/issues/27). | Verify interactive sign-in, accessibility, and the generated application. |
| Framework-native durable MAF workflow (P1-09) | 1 | In Progress | Use native local file checkpoints for isolated pause, resume, rejection, and recovery; keep hosted storage separate. | [Local host](../blueprints/maf/workflow/backend/app/workflows/host.py); exact #17 `maf-core` and `maf-independent` jobs passed at `b633539` / run 44955776238. Hosted MAF/checkpoints [#19](https://github.com/ppenumatsa1/agent-blueprints/issues/19), caller binding [#22](https://github.com/ppenumatsa1/agent-blueprints/issues/22), lost response [#20](https://github.com/ppenumatsa1/agent-blueprints/issues/20). | Keep hosted recovery deferred until these security-critical contracts are implemented and independently verified; deferral is not a waiver. |
| Tests, evaluations, and GitHub Actions (P1-10) | 1 | In Progress | Produce real local/CI artifacts and profile-correct readiness results, including negative cases. | Exact-tree CI [44955776238](https://github.com/ppenumatsa1/agent-blueprints/actions/runs/44955776238) passed at `b633539`; generated verifier passed 44 tests with no skips or expected failures. Producer observed approval/recovery passed, explanation/hint unverified; unsigned validator exit 1. Track evaluations/hints [#25](https://github.com/ppenumatsa1/agent-blueprints/issues/25) and trust [#21](https://github.com/ppenumatsa1/agent-blueprints/issues/21). | Add agent evaluation and browser evidence; maintain independently controlled attestations. |
| Privacy-safe observability (P1-11) | 1 | In Progress | Correlate request and workflow signals with allowlisted attributes, privacy canaries, one supported provider, native spans with raw capture off, and failure-isolated export. | The historical `3aa389f` leak/fix evidence remains in the [journal](../blueprints/maf/workflow/docs/design/issues-changes-fixes.md#pr-14---native-global-instrumentation-privacy-failure). PR #49 now has a passed version-5 start trace: one marked app-owned root, 101 hosted and 37 API spans, Foundry visibility, exact revision/version/conversation/case metadata, zero correlated exceptions/exporter failures/content capture, and zero effects while pending. The verifier classifies only the external caller and AgentServer platform contexts as expected boundaries. Resume/link proof remains blocked rather than weakened. | Require the distinct reviewer credential and one correlated start-resume pair before closing [#26](https://github.com/ppenumatsa1/agent-blueprints/issues/26). |
| Local prototype demonstration (P1-15) | 1 | Planned | Demonstrate the complete synthetic workflow and readiness report; record actual elapsed time and limitations. | [Phase 1 plan](implementation-plan.md#phase-1-maf-workflow-golden-path); 2–3 hour objective not measured. Track [#29](https://github.com/ppenumatsa1/agent-blueprints/issues/29). | Run and document a representative synthetic demo; this issue does not authorize cloud deployment. |
| Foundry Hosted Agents compatibility (P1-12) | 1 | Blocked | Record framework, protocol, identity, per-user session isolation, checkpoint, credential-lifecycle, and approval/resume compatibility evidence; local checks are not a hosted deployment. | [Hosted pattern and lost-response investigation](../blueprints/maf/workflow/docs/design/issues-changes-fixes.md#2026-11-21---hosted-caller-binding-and-lost-responses) and [delegated session isolation clarification](../blueprints/maf/workflow/docs/design/issues-changes-fixes.md#2026-11-21---delegated-session-isolation-and-debugger-evidence). The platform does not fence delegated users sharing a session; a trusted app must authorize each principal's session, map authenticated callers to distinct sessions and reject unchecked client IDs. Platform-generated `x-agent-user-id` is a different header from the opaque app-supplied `x-ms-user-identity` scoping value derived from the validated principal; do not assume their values match. Equivalence and binding to that principal are unsupported and unverified, and the scoping value is not authorization. No bridge or mapping tests, host integration, hosted secret delivery/rotation, or host-managed checkpoint integration is implemented/live verified. Local one-shot AgentServer task IDs reran fresh after terminal completion and are not persistent deduplication; hosted semantics remain unknown. Exact wheel source exposes `response_id` in the request-aware factory before checkpoint preparation/parsing/run claim, but safe caller-bound claims, per-continuation reservations, pending-reply/action ordering, idempotent side effects, and same-response recovery remain unproven. PostgreSQL CAS is only a candidate, not a fix. The scoping value is not a credential and end-user bearer/OBO tokens must not be persisted. Lost `response.id` recovery remains unresolved. | Implement and test caller-to-session authorization before hosted use; validate any task/CAS recovery scheme, then coordinate package/API compatibility, workload networking, credential lifecycle and app lifecycle; establish unambiguous lost-response reconciliation before safely retrying ambiguous creates. |
| ACA fallback compatibility (P1-13) | 1 | Planned | Verify a separately selected container recovery strategy without assuming Foundry checkpoint ownership. | [Phase 1 plan](implementation-plan.md#phase-1-maf-workflow-golden-path) | Prepare fallback only if selected. |
| Azure deployment preparation (P1-14) | 1 | In Progress | Independently copied Bicep/azd compiles and tests without Azure credentials; default configuration avoids public unauthenticated API exposure, documents scoped roles and explicit network gaps, and requires separate approval before provisioning. | Exact #17 run 44955776238 passed `maf-infrastructure` and generated infrastructure checks on `b633539`; read-only Azure subscription/resource-group listing previously returned HTTP 200, but no resource was changed and service connectivity/write access remain unverified. Staged graph is not wired or deployed. Track IaC wiring [#18](https://github.com/ppenumatsa1/agent-blueprints/issues/18), managed DB operations [#24](https://github.com/ppenumatsa1/agent-blueprints/issues/24), and separately authorized deployment [#28](https://github.com/ppenumatsa1/agent-blueprints/issues/28). | Finish offline prerequisites and obtain explicit authorization. Live deployment should produce hosted/cloud evidence and need not wait for all live-verification issues to close. |
| Specification Studio interoperability | 6 | Blocked | Validate the versioned handoff with an actual producer or a reviewed lossless adapter. | [Handoff contract](readiness-contract.md#specification-studio-handoff); issue [#33](https://github.com/ppenumatsa1/agent-blueprints/issues/33). | Obtain a real producer artifact when available; this remains outside Phase 1 and does not authorize implementation. |
| Permanent standalone reference application (P1) | 1 | Blocked pending authorization | Deliver a synthetic, independently owned application with no source-repository runtime dependency and documented extension/operational boundaries. | Required P1 deliverable tracked in [#30](https://github.com/ppenumatsa1/agent-blueprints/issues/30); no permanent repository has been authorized or created. | Obtain separate explicit repository authorization, then verify clean clone/build/run/test and independent contracts. |
| App/API Blueprints roadmap | Later | Planned | Establish separately authorized API/web-app paths and repositories. | Roadmap [#34](https://github.com/ppenumatsa1/agent-blueprints/issues/34); [Repository boundaries](software-factory-overview.md#repository-boundaries). | Keep out of phase and obtain separate authorization before implementation. |

### Azure/Foundry Workstream A

| Acceptance criterion | Status | Evidence | Next action |
| --- | --- | --- | --- |
| Generate an independently owned native MAF Responses host without a custom orchestrator/checkpointer | Implemented; locally verified 2026-11-22 | [Hosting report](azure-foundry/hosting.md); 41 generated hosted tests, 16 publisher/generator tests, and generated Ruff check/format passed. The explicit API bridge uses only `/conversations` and `/responses`, omits caller-supplied `agent_session_id`, and prebinds authenticated human authority to the server-selected conversation before dispatch. Exact C `2a04d5be3013e782a7c1222b2a16a7047cbb15cd` passed normal API composition and all six PR checks. | Keep live hosting, managed identity, RBAC, network, and checkpoint behavior unverified until separately authorized deployment. |
| Preserve application-owned PostgreSQL business state and local filesystem checkpoint behavior | Implemented; locally verified 2026-11-22 | Eight generated workflow tests, 39 focused generated backend tests on PostgreSQL 17, and ORS-001..009 passed. Exact C `2a04d5be3013e782a7c1222b2a16a7047cbb15cd` proved one decision/action, null checkpoint fields, and no hosted PostgreSQL connectivity through the protected API. | Keep direct hosted-to-PostgreSQL removed and preserve authenticated application prebinding before hosted start/resume. |
| Reject unauthorized/cross-channel resume and avoid ambiguous POST replay | Implemented; locally verified 2026-11-22 | Generated tests cover platform-session conflict rejection, conversation/channel refusal, API-workload versus human identity separation, missing pre-established owner/reviewer binding refusal, Responses pending/malformed acknowledgments, managed-identity internal API authorization, exact schemas, stable idempotency and ambiguous-write no replay. Exact C `2a04d5be3013e782a7c1222b2a16a7047cbb15cd` adds terminal exact-intent bridge replay with zero new Responses dispatch plus conflicting-intent and unauthorized-actor refusal. | Verify deployed identities and authoritative reconciliation behavior before any live invocation. |
| Pin current public SDK/source-publish compatibility without private patches | Implemented; locally verified 2026-11-22 | [Compatibility matrix](azure-foundry/hosting.md), SDK-drift tests, deterministic source archive test, two-phase identity/readiness no-replay test, and 68-test repository contract run (2 documented adapter skips) | Recheck pins at deployment time; do not publish on failed drift tests. |

## Issue-linked open backlog

The following links attach concrete acceptance work to the matching rows
above; none marks Phase 1 or deployment complete.

| Checklist capability | Tracked work |
| --- | --- |
| P1-01–03: contract approval, evidence provenance, independent trust | [#21](https://github.com/ppenumatsa1/agent-blueprints/issues/21) |
| P0: consequential external effects require explicit authorization and idempotency | [#32](https://github.com/ppenumatsa1/agent-blueprints/issues/32) |
| P1-07–08: live Entra/OBO, interactive authentication and accessibility | [#27](https://github.com/ppenumatsa1/agent-blueprints/issues/27) |
| P1-09/P1-12: hosted MAF packaging and host-managed checkpoints | [#19](https://github.com/ppenumatsa1/agent-blueprints/issues/19); caller/session authority [#22](https://github.com/ppenumatsa1/agent-blueprints/issues/22); lost-response and side-effect recovery [#20](https://github.com/ppenumatsa1/agent-blueprints/issues/20) |
| P1-10: real agent evaluation and browser-hint evidence | [#25](https://github.com/ppenumatsa1/agent-blueprints/issues/25); independent attestation [#21](https://github.com/ppenumatsa1/agent-blueprints/issues/21) |
| P1-11: verified cloud telemetry and trace propagation | [#26](https://github.com/ppenumatsa1/agent-blueprints/issues/26) |
| Developer tooling: cross-platform and interactive debugger verification | [#23](https://github.com/ppenumatsa1/agent-blueprints/issues/23) |
| P1-13: explicitly selected ACA workflow alternative | [#31](https://github.com/ppenumatsa1/agent-blueprints/issues/31) |
| P1-14: staged IaC wiring, managed database operations, deployment | [#18](https://github.com/ppenumatsa1/agent-blueprints/issues/18), [#24](https://github.com/ppenumatsa1/agent-blueprints/issues/24), [#28](https://github.com/ppenumatsa1/agent-blueprints/issues/28) |
| P1: reusable model, agent, prompt, tool and executor extension patterns | [#35](https://github.com/ppenumatsa1/agent-blueprints/issues/35); typed contracts and generated synthetic fixture are under review on the stacked workstream branch; actual provider calls and hosted semantics remain unverified. |
| P1-15: measured local synthetic demonstration | [#29](https://github.com/ppenumatsa1/agent-blueprints/issues/29) |
| Phase 0 Specification Studio handoff | [#33](https://github.com/ppenumatsa1/agent-blueprints/issues/33); separate producer contract in [readiness-contract.md](readiness-contract.md#specification-studio-handoff) |
| P1 permanent standalone reference application | [#30](https://github.com/ppenumatsa1/agent-blueprints/issues/30); separate explicit repository authorization is required |
| Later App/API blueprint roadmap | [#34](https://github.com/ppenumatsa1/agent-blueprints/issues/34); out of phase and requires separate authorization |

## Azure/Foundry Workstream D

| Capability | Status | Acceptance criteria | Evidence | Next action |
| --- | --- | --- | --- | --- |
| Privacy-safe end-to-end correlation | Version-9 automatic and pending traces passed; resume separately blocked | Correlate API, Foundry, native MAF workflow, and deterministic business stages with request/case/trace/conversation/agent/deployment identifiers; require model/token spans only when the real path invokes a model; exclude content and secrets. | Exact source `a302e939...`, hosted `order-resolution:9`, and API revision `a302e939` passed the 16/16 signal comparison. The two traces contain 243 spans: 26 API and 217 hosted. Pooled-borrow `database.connect` is zero, physical database visibility remains, Foundry dependencies remain 128, and exporter failures, optional startup exceptions, raw content, and payload markers are zero. Internal edges resolve with only the two expected platform boundaries. | Preserve the automatic and pending proofs; obtain the distinct reviewer credential and verify resume plus the explicit durable trace link without weakening authorization. |
| Real-provider evaluation and browser E2E | Implemented locally; externally blocked live | Run real-provider evaluation only when explicitly configured, never synthesize provider success, and run actual local/live Chromium automation with revision-bound evidence. | The live runner enforces distinct delegated owner and reviewer object IDs. Only the owner/operator identity is currently available; no provider or authenticated dual-user Chromium pass is claimed. | Supply a second delegated Entra user with `workflow.read workflow.approve` and `Workflow.Approver`, consented for the API, plus an authenticated browser state. |
| Hosted failure injection and ORS | Authorized exception-OFF POC matrix passed; remaining cases blocked | Observe ORS-001–009 and all bounded synthetic failure/recovery cases without hidden retry or duplicate effects; preserve unknown outcomes until authoritative reconciliation. | On candidate `3cfdbd9`, hosted version 11 and final API revision suffix `pr62-3cfdbd9-v11` passed ORS-001 and ORS-004 with one claim, one effect, and one terminal event. ORS-004 reused request identity and returned the original outcome without duplicate terminal emission. ORS-006, ORS-007, and all three ORS-008 variants failed explicitly with their required codes, zero effects, and one terminal event each. The earlier version-10 ambiguous case remains unchanged. | Preserve this development evidence; execute ORS-002, ORS-003, ORS-005, ORS-009, approval/rejection, and decision/restart windows only when their distinct-reviewer and continuation prerequisites are available. |
| Immediate failed hosted Responses create | Implemented; locally verified | Preserve the returned ID and surface known failure on first call and same-key replay without another POST. | Hosted client/bridge regressions and generated [PostgreSQL restart regression](../profiles/order-resolution/overlay/backend/tests/test_order_resolution_api.py) with fake Responses transport. | Apply the profile migration before deployment. Later background failures, HTTP 429 replay safety, and authoritative reconciliation remain unverified. |
| Independent release readiness | Blocked for production | Preserve immutable implementation/Azure runtime evidence as `passed`, `failed`, `blocked`, or `unverified`; bind cloud evidence to exact source/deployment revisions; keep the release manifest diagnostic and non-authorizing. | Candidate `3cfdbd9` passed exact-head CI 8/8 in run `45980935647` and was deployed previously. The selected ORS matrix passed on that historical revision; the current nine Azure Policy audit findings and broader readiness matrix remain unresolved. | Keep PR #62 draft, verify the current candidate and obtain reviewer-dependent evidence; retain **Approved / Not Validated** until the full required validation and scoped risk acceptance exist. |
