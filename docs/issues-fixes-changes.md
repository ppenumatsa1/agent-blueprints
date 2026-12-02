# Issues, Fixes, and Changes

This log records significant implementation and deployment corrections together
with their evidence and remaining validation gaps. An entry does not change a
plan or release status unless the corresponding validation is complete.

## PR #62 - Shared approval MVP and security gate decision

- On 2026-12-01 the owner selected a server-selected, per-case-bound
  `assigned_reviewer` default and opt-in `app_users` policy for isolated
  synthetic development. Admitted `Workflow.User` principals with the
  required delegated read/write/approve scopes may decide shared cases,
  including their own. Existing strict and legacy cases retain their policy;
  the legacy protected self-decision flag remains off. No reviewer setup is
  needed for the selected shared milestone.
- The new GitHub and application security gate is required before that
  milestone, superseding the earlier deferral below. Block critical findings,
  verified secrets, failed security-critical checks and missing/stale/failed
  required evidence; track lower findings with owner and follow-up. Production
  rules do not change. The earlier HTTP 422 produced no model-review verdict.
- Local validation completed: root contracts passed 121 tests with 2 optional
  skips; generated default/profile backend tests passed 188/424 (one profile
  skip); frontend tests passed 188/218; hosted SDK tests passed 140; isolated
  browser suites passed 11/8; publisher and infrastructure tests passed 20/9.
  Both generated Compose candidates passed migration, startup, health/auth,
  CSP, non-root and checkpoint-permission checks. Nine deterministic scenarios
  passed, but the independent unsigned readiness report remains `unverified`
  with validator exit 1.
- Intake settings reported CodeQL default setup not configured, Dependabot
  alerts/updates disabled and secret scanning/push protection enabled; no
  rulesets were visible. This does not establish scanning coverage, results
  or merge enforcement. The prior CI at `5e5d53e4` applies only to that
  committed head. The remediation is committed at `9ec78ce`; readiness CI
  passed 8/8, but the security gate remains blocked by Dependency Review.
  Branch enforcement and Azure results remain unverified.
- The first exact-head scan, run
  [46755237201](https://github.com/ppenumatsa1/agent-blueprints/actions/runs/46755237201)
  for `ab4194c`, reported one critical hosted-agent dependency advisory:
  `certifi==2026.7.22`, `GHSA-6q48-6c7w-9gw2`. The source and requirement pins
  now use `certifi==2026.10.23`, newer than the advisory's fixed release.
  The CodeQL SARIF evaluator was corrected to include extension-defined rules
  and gained a regression test. A generated hosted image passed offline
  startup as non-root with the pinned version and `pip check`.
- That same run's `maf-independent` failure was traced to the default and
  Order Resolution candidates sharing a test database: the profile migration
  left revision `0002`, which the default migration graph cannot locate. CI
  now creates and uses a separate profile database; root contracts passed
  121 tests with two optional skips after this change. Readiness CI passed
  8/8 at both `1738b43` and `9ec78ce`.
- Dependency Review returned HTTP 403. A repository API enablement request
  did not yield a dependency-graph status on subsequent reads, so availability
  remains unverified; the gate threshold was not weakened. No Azure rollout
  occurred.
- Readiness CI passed all 8 jobs at `1738b43`. The corresponding security run
  had no critical or unclassified OSV findings in its head/merge reports, but
  the evaluator rejected OSV's `unknown` source type for recognized
  `requirements*.txt` files and omitted `vulnerabilities` arrays. The parser
  now accepts those cases only for expected requirements files and validates
  both downloaded reports locally. Commit `9ec78ce` passed readiness CI 8/8;
  its security run passed OSV, CodeQL, Gitleaks and application-evidence jobs,
  but failed Dependency Review with HTTP 403. The repository API has not
  confirmed dependency-graph status. Browser diagnostics found no Linux
  browser in WSL, and installing one requires sudo; no setting change has
  been verified. A Windows browser requires Copilot CLI running natively on
  Windows.
- **Closeout (2026-12-01):** PR #62 remains draft. At closeout, its exact head
  was `010f801`; this documentation-only update requires fresh exact-head
  workflow checks after it is pushed.
  Readiness CI passed 8/8
  ([run 46766213150](https://github.com/ppenumatsa1/agent-blueprints/actions/runs/46766213150)).
  The security run
  ([46766213193](https://github.com/ppenumatsa1/agent-blueprints/actions/runs/46766213193))
  passed OSV, CodeQL, Gitleaks and application-evidence jobs, but Dependency
  Review returned HTTP 403, so the fail-closed gate is blocked. The critical
  `certifi` advisory is fixed; no critical or unclassified OSV findings were
  reported at this head. No browser connection or dependency-graph setting
  change was available/verified, and no Azure changes were made.
- **Next steps for 2026-12-02:** first check readiness and security workflow
  results for the latest pushed documentation commit; do not rely on evidence
  for a previous SHA. Then use a connected browser from Copilot CLI running
  natively on Windows, or the repository administrator UI, to verify/enable
  Dependency Graph. Rerun the exact-head gate and record SHA, run IDs, findings
  and merge-enforcement evidence. Keep PR #62 draft. If the gate passes,
  reassess the scoped existing-resource rollout only after separate
  reviewer/MFA and operational prerequisites; if the 403 persists, keep the
  gate fail-closed and make no Azure changes. Prove mixed-revision safety or
  quiesce and drain old sessions and queued effects before shared submissions.

The sections immediately below describe the previous distinct-identity plan
and security-gate deferral, retained as historical evidence.

## PR #62 - Owner-attested personal synthetic POC

- The owner confirmed this is a personal, single-operator nonproduction tenant
  and directed that the tenant and development API be recorded as
  **owner-attested** isolated nonproduction. This is an assertion, not
  independent verification. The narrow exception covers only this synthetic
  Order Resolution POC; shared or production tenants and workflows requiring
  two different people retain independent review. Production provisioning is
  outside the development reconciler.
- The reconciler labels this exception without changing its distinct-account,
  existing approver-role, permission, password, MFA or no-replay boundaries.
  A read-only tenant, API, reviewer and existing-permissions check is still
  required before any write. The owner may operate both separate accounts;
  that does not constitute independent human oversight.
- A read-only Graph check found the current requester is an enabled guest.
  The prior reconciler accepted only member requesters. The owner-attested
  personal POC path now also accepts an enabled guest requester, while still
  requiring a distinct cloud-only member reviewer; live sign-in and
  authorization remain unverified.
- Source and independently generated reviewer suites each passed 29 tests;
  Ruff passed. The pinned isolated root suite passed 118 tests with two
  optional skips. The read-only preflight matched the tenant, API, requester,
  absent reviewer and approver role, and inspected existing permission
  indicators and member defaults. The private target binding is
  owner-attested; successful Graph writes remain unverified.
- The guest administrator's full PostgreSQL UPN succeeded in read-only
  inspection. Migrations `0007`/`0008` are needed; table ownership and existing
  runtime role/default privileges were inspected. No migration or reviewer
  creation was performed. The user already authorized the scoped live actions.

Next: use the trusted-terminal reviewer handoff, pause for first sign-in and
MFA, and verify exact-head CI before the scoped rollout.

## PR #62 - Deferred GitHub and application security gate

- The user selected GitHub Advanced Security capabilities plus application
  security tests and human finding triage as the future
  [security gate](azure-foundry/application-security.md#github-and-application-security-gate);
  an AI-model assessment is not required. The earlier model-review attempt
  was blocked and returned no verdict, not a clean result.
- The new gate is backlog for the iteration after the synthetic development
  POC cycle; it is not implemented or passed. Existing critical and
  security-critical checks, distinct-actor authorization, self-decision
  denial, idempotency, privacy controls and explicit live authorization remain
  in force. The narrow owner-attested personal POC exception above supersedes
  the earlier independent-review prerequisite only for that case; production
  readiness is not implied.
- A read-only GitHub check on 2026-12-01 reported CodeQL default setup not
  configured, vulnerability alerts and Dependabot security updates disabled,
  and secret scanning and push protection enabled. No GitHub settings changed.
- A freshly generated profile from `1bdc245` passed all nine canonical
  scenarios against disposable local PostgreSQL with synthetic identities;
  eight isolated Chromium checks also passed with fixtures. The browser run
  emitted Node engine and bundle-size warnings. Neither run proves live
  reviewer authentication, Foundry recovery or trace correlation.
- A read-only check found the existing PostgreSQL server `Ready`; the previous
  database authentication failure was not retried and remains unresolved.
  Prior POC snapshots show template-only app updates preserved identities,
  configuration and recorded secrets for those updates; the current rollout
  path still needs its own review and checks.

Next: prepare the scoped, authorized end-to-end cycle; implement and verify
the security gate in the next iteration with exact-candidate evidence.

## PR #62 - Reviewer safety and two-phase closeout

- An independent correctness review found four reviewer-reconciliation issues.
  Assignment reads now request Graph's eventual-consistency header and count
  on every page, rejecting missing or inconsistent counts; replication delay
  still requires independent inspection. Password entry aborts if terminal
  echo cannot be disabled. A definite Graph HTTP 400 user-creation rejection
  is recorded separately from an unknown outcome, allowing an explicit later
  retry. A previously confirmed, subsequently removed role can be restored
  only after independent verification and an explicit flag; pending ambiguous
  writes cannot be overridden. Existing reviewer passwords are never reset.
- The [two-phase runbook](azure-foundry/hosting.md#pr-62-resumable-distinct-identity-closeout)
  separates reviewed Entra provisioning and the user-driven MFA pause from
  an explicitly authorized existing-resource rollout. It documents forward-only
  migration and incomplete image-only rollback boundaries. The session
  checkpoint can track the handoff. A scoped profile migration action inspects
  the baseline and applies only missing `0007`/`0008` transactionally, with
  runtime privilege checks and no firewall or grant changes. Local disposable
  PostgreSQL tests cover selective application, reruns, drift and rollback on
  missing access; live execution remains unverified. The broad existing
  deployment/migration scripts remain unsafe as unattended existing-resource
  adapters.
- Read-only checks matched the prior tenant/subscription and observed the API
  approver role, disabled self-approval, active fixed Foundry route, apps,
  registry and some ARM actions. PostgreSQL authentication failed for the
  current identity; `0007`/`0008` and schema-owner/runtime access remain
  unverified. Nonproduction isolation, reviewer selection, full data-plane
  permissions were pending at that preflight. The later decision above
  supersedes the model-review prerequisite without claiming a verdict. No live
  resources or identity assignments were changed.
- Local evidence: 26 reviewer tests passed in the generated profile; eight
  scoped-migration regressions and the existing start-claim migration test
  passed against disposable PostgreSQL 17. The generated API/event suites
  passed 89 tests with one optional skip; generated backend Ruff checks passed.
  The isolated pinned root contract suite passed 118 tests with two optional
  skips, and the publisher suite passed 20. The generated script suite first
  failed to build its offline test image because public PyPI's TLS handshake
  failed; with the user-provided package proxy it passed all 42 tests. The
  default generated project excludes the reviewer provisioner.

Next: collect one scoped live decision and verify exact-head CI. Do not treat the
correctness review as a security verdict or the conditional offline reviewer
preview as a tenant diff.

## PR #62 - Generic development reviewer (in progress)

- The user selected separate requester/reviewer identities and a reusable
  generic development reviewer. Self-decision remains disabled.
- Existing ARM Bicep does not create Entra users. Microsoft Graph Bicep
  documents users as existing-only and does not support Graph what-if.
  Graph Terraform's ordinary user request body is not write-only; placing an
  initial password there would persist it in state. The opt-in desired-state
  Graph reconciler uses existing Azure CLI authentication and Python instead.
- The reviewer specification is disabled by default, targets only the
  existing API's `Workflow.Approver` role and does not change the app
  registration. The private journal records only hashes and operation status;
  the initial password is entered interactively and sent only in memory.
  Twenty-two offline tests passed in the source overlay and an independently
  generated profile, including an isolated Python run outside the checkout.
  They cover safe reruns, ambiguous writes, role and tenant guards, and
  secret-free state. The default generated blueprint excludes the provisioner.
  Independent review and exact-head CI are pending; no live Entra or Azure
  changes have been made.

Next: independently review the local reconciler and verify the actual
nonproduction tenant, Graph permissions and MFA policy. Live provisioning
requires separate authorization.

## PR #62 - Earlier single-user POC graph, replay, and telemetry

The self-decision variant below is retained as historical local work and is
not selected for the current distinct-identity POC.

- Integration review reproduced early failure completion and a near-limit
  invalid-input case stranded before execution. Local fixes preserve native
  recovery and validate the eventual failure payload before persistence.
  An intermediate hosted test failed while terminal-checkpoint proof was
  unavailable; the unchanged integration assertion now passes after
  case-bound completed-response reconciliation. The PostgreSQL API class
  passed 52/52 and SDK/client tests passed 23/23. A pinned-SDK fault test
  showed that response completion does not prove a terminal checkpoint was
  saved; live retrieval and recovery remain unverified.
- A later clean, locked generated-backend run had one error in 404 tests:
  the graph integration test imported the hosted SDK before CI installs it.
  The optional real-provider test was also skipped. The backend test now uses
  an SDK-shaped response fixture, while the actual pinned-SDK fault test
  remains in the separately installed hosted suite. A fresh clean generated
  run executed 404 tests with one optional real-provider skip and no failures;
  the hosted suite passed 132 tests. The failed run remains recorded. Psycopg
  emitted local connection ResourceWarnings; exact-head CI remains pending.
- The general-purpose synthetic nine-case adapter and deterministic
  business/technical evaluation passed locally. Model, browser and provenance
  evidence remain unverified, and the independent release result is blocked;
  these results do not prove live distinct-identity approval or recovery.
- Generated default/profile frontends passed 183/202 unit tests, builds, CSP
  and 33 isolated browser checks. Two profile tests initially timed out during
  concurrent suites; a solo rerun passed without changing timeouts. Node
  warned that the local 22.19 runtime is below a dependency's engine range,
  and Vite warned about large chunks. The first local Compose build failed a
  public PyPI TLS handshake; retrying with the user-provided package feeds
  passed health, authentication, CSP and non-root checks.
- Added an explicit `isolated-development` scope guard around the existing
  default-off self-decision flag. The journaled hosted publisher preserves the
  opt-in in its publication identity; the database-owner grant, expiry,
  authenticated roles, audit and synthetic-effect protections remain.
- Added POC-only result labels and a canonical-evaluation guard. POC `ORS-009`
  verifies an ungranted same-user decision is denied and audited without
  changing the pending case or effects. POC `ORS-005` is reported blocked,
  not passed, until an actual hosted recovery is observed.
- A bounded prior synthetic trace correlated four 404 dependency spans with
  state-store lookup warnings and one with a task-store lookup warning. The
  pinned SDK handles some missing lookups; their spans remain failures.
  Allowlisted state/task operation labels retain origin-only URLs, status and
  parentage in focused local tests. The native portal may still display generic
  HTTP names because the exporter derives them from the sanitized URL.
- Local evidence so far: 54 acceptance/configuration/evaluation tests and 20
  journaled publisher tests passed; the new telemetry label/bootstrap tests
  passed. Graph, replay, AG-UI, browser tracing, full local checks, exact-head
  CI, live deployment and live scenario evidence remain in progress or
  unverified. Policy #65 and SDK privacy #66 remain open.
- A new publisher regression initially failed in the credential-free CI
  environment because it imported the optional Azure SDK. The offline test
  now uses a model stub: all 20 publisher tests pass with only
  `requirements-dev.txt`, and the actual installed SDK model separately
  preserved the POC flag, scope and image.
- The user explicitly authorized abandoning old development checkpoints.
  Local compatibility tests show the new graph rejects an old checkpoint
  without an effect; preserving or draining disposable sessions is not a
  rollout prerequisite. Authentication, authorization and idempotency remain
  required, and live Foundry behavior is unverified.

The earlier proposed self-mode activation was not reviewed or deployed. The
current request selects the distinct-identity flow and stops before live
Entra or Azure changes; the scope marker alone does not establish isolation.

## PR #62 - Trace readability (matched routes & callback labels) and Workflow Studio visual polish

Follow-up hardening addressing Application Insights / Foundry trace readability
and visual-only polish of Workflow Studio (zero new UI features, routes, or
controls; preserving all native MAF/AgentServer instrumentation and security
boundaries):

- **API server span route-template naming (`blueprints/maf/workflow/backend/app/infrastructure/telemetry.py`, `app/api/middleware.py`):**
  - After `call_next` completes, when FastAPI resolves a matched route template
    (`route.path` on `request.scope["route"]`), record `http.route` and call
    `span.update_name(f"{method} {route_path}")` on the server span while
    keeping metric/log `operation="http.request"` and fallback span name
    `"http.request"` for unmatched routes (preventing raw path/UUID/query
    cardinality leaks on 404 probes).
  - Verified against `azure-monitor-opentelemetry-exporter==1.0.0b59` that
    `SpanKind.SERVER` HTTP spans export both `RequestData.name` and
    `envelope.tags["ai.operation.name"]` as `f"{method} {route_path}"`.
- **Hosted callback allowlisted labeling (`profiles/order-resolution/hosted-agent/src/order_resolution_hosted/observability.py`):**
  - Extended `OriginOnlyHttpSpanProcessor` to match outgoing API callback URLs
    against a static allowlist of 10 case-bound `/api/internal/hosted/v1/...`
    templates, setting `http.route` and `blueprint.callback.operation` (e.g.
    `hosted.bindings.start`, `hosted.finish`, `hosted.events.append`) and
    renaming the OTel span while keeping `http.url`/`url.full` strictly
    origin-only (`https://<host>/`).
  - Verified against `azure-monitor-opentelemetry-exporter==1.0.0b59` that
    client HTTPX spans still keep `RemoteDependencyData.data` strictly
    origin-only and strip standard `http.*` attributes, while exporting
    `blueprint.callback.operation` into `RemoteDependencyData.properties` for
    unambiguous KQL and Foundry trace inspection without leaking case IDs.
- **Diagnostic KQL upgrade (`profiles/order-resolution/verification/queries/workflow-transaction.kql`):**
  - Surfaces route-templated API `requests`, `blueprint.callback.operation` on
    hosted callback dependencies, workflow stage and native MAF/AgentServer
    spans, and failed/retried/slow dependencies without sampling away rows.
- **Visual-only Workflow Studio polish (`blueprints/maf/workflow/frontend/src/styles.css` and presentation-only class hooks in `latest-output.tsx`, `history-sidebar.tsx`, `test-tools.tsx`):**
  - Refined typography, elevation hierarchy, balanced 3-column desktop layout,
    2-column responsive structured form fieldsets, semantic status/connection
    pills, left-accented stage timeline cards, clearer proposal vs
    verified-applied separation in Latest Output, and collapsible Test Tools
    styling across light and dark themes.
  - Preserved all ARIA semantics, CSP inline theme script hash, and existing
    profile defaults.
- **Local verification (isolated disposable environments, cleaned up after run):**
  - Default backend full suite against disposable PostgreSQL 17: `187/187` OK;
    Order Resolution backend full suite: `341` OK (`2` skips).
  - Hosted-agent full suite: `119/119` OK (incl. `test_httpx_privacy.py`
    exporter verification); root contract suite: `118` OK (`2` expected
    optional adapter skips, incl. `test_app_insights_correlation.py` `9/9`).
  - Default frontend: `121/121` Vitest, build, CSP, Playwright `studio-shell`
    `1/1`; Order Resolution frontend: `131/131` Vitest, build, CSP, Playwright
    `studio-responsive` `13/13` (light + dark at `390px`/`960px`/`1440px`,
    axe-core `0` violations, zero horizontal overflow) and `studio-shell` `1/1`.
  - Ruff lint and format clean across default backend (`64` files), Order
    Resolution backend (`112` files), and edited hosted/root test files.
  - Next: push to draft PR `#62`, verify exact-head CI `8/8`, and execute the
    authorized existing-resource Azure POC deployment (`azure-poc-deploy`)
    followed by live `ORS-001`, DB, App Insights KQL, and signed-out Playwright
    verification.

## PR #62 - Wave 2 triage fixes: background observation flush and nginx TLS depth

Follow-up fixes for the two concrete defects surfaced by the authorized Wave 1
Azure development POC cycle on `8efb33127f9bbabeb9718fb2b0e7b026c9085b5c`
(existing-resource deployment; zero secret/identity/ingress drift; `ORS-001`,
`ORS-004` post-completion replay, `ORS-006`, `ORS-007`, and `ORS-008` all 3
variants executed live with Studio v2, managed-identity SSE, Isolated Test
Tools, PostgreSQL effects, signed-out Playwright smoke, and connected App
Insights trace showing 0 duplicate spans and 0 unresolved internal hops):

- **Fixed hosted observation flush for stages 4–6 under `resilient_background=True`:**
  - *Root cause:* In `azure-ai-agentserver-responses==2.4.0`, `POST /responses`
    with `background=True` ends the HTTP foreground `create_response` span (and
    fires `InvokeAgentSpanHook.on_span_end`) as soon as `created`/`in_progress`
    are yielded, before the forked background task completes `authorize_start`
    and `workflow.run`. As a result, Batch 1 (`authorization`, `policy`,
    `proposal`, `recording`) flushed during `authorize_start`, while Batch 2
    (`approval`, `effect`, `persistence`, `complete`) was never flushed, leaving
    live `ORS-001` step timelines `incomplete` (`6/12` events).
  - *Fix:* Added `stage_completion_observer` in
    `profiles/order-resolution/overlay/backend/app/order_resolution/observability.py`
    invoked in `workflow_stage_span`'s `finally:` block (preserving native
    MAF/AgentServer spans with zero extra spans and no private SDK hooks); made
    `InvocationObservations` task-detached-aware with idempotent `finish()`,
    safe cross-context `ContextVar` cleanup, `owns_hook_completion()` /
    `hook_status()`, and `on_delivery_failed` retry enqueueing in
    `profiles/order-resolution/hosted-agent/src/order_resolution_hosted/observations.py`
    and `observability.py`; and added `finish_invocation(exc)` on exception
    paths in `authorize_start` and `authorize_resume` in `application.py`.
- **Persisted nginx TLS verification depth in `scripts/azure/deploy.ps1`:**
  - Added `proxy_ssl_verify_depth 4;` alongside `proxy_ssl_verify on;` so the
    generated web Container App proxy verifies the 4-level upstream Container
    Apps TLS certificate chain without manual build-time patching.
- **Regression tests and local verification:**
  - Added 4 background-mode regression tests in
    `profiles/order-resolution/hosted-agent/tests/test_observations.py`
    covering early `on_span_end` before `authorize_start`, mid-flight
    `on_span_end` after `authorize_start`, failed `authorize_start`, and
    detached Batch 2 delivery failure enqueueing retry on `InvokeAgentSpanHook`.
  - Extended `tests/test_instantiation.py::test_azure_web_proxy_verifies_tls_and_keeps_stream_unbuffered`
    to require `proxy_ssl_verify_depth 4;`.
  - Verified locally in an isolated environment: `118/118` hosted-agent tests,
    `117/117` root contract/instantiation tests (`2` expected optional adapter
    skips), and Ruff lint/format clean on all touched files.
- **Unchanged governance boundaries and open items:**
  - Preserved `ORDER_RESOLUTION_POC_SELF_DECISION=false` per
    `.github/skills/azure-poc-deploy/SKILL.md` and `poc/README.md`; distinct
    authenticated requester/reviewer Entra test accounts remain required for
    live `ORS-002`/`ORS-003`/`ORS-005` and authenticated HITL Playwright checks.
  - `ORS-004` nonterminal replay, `ORS-009` crash/recovery, live Foundry portal
    UI visibility, Azure Policy `#65`, and SDK privacy `#66` remain open/unverified
    and tracked separately.
  - Next: run exact-head CI, promote the CI-verified candidate to the existing
    Azure POC resources, and re-verify live `ORS-001` (`12/12` events,
    `completeness="complete"`), web proxy TLS, DB effects, and App Insights traces.

## PR #62 - Root `AGENTS.md` playbook and Wave 1 local verification triage

Added root [`AGENTS.md`](../AGENTS.md) and linked it from
[`README.md`](../README.md) to document the end-to-end Software Factory
contributor flow (spec intake, full local-stack testing, validation/security
review, separately authorized POC deployment/observation, and automation-ready
reuse of existing CI and readiness contracts), emphasizing out-of-the-box
MAF/Foundry primitives and telemetry.

Wave 1 local full-stack evidence and structured triage (instantiated outside
checkout from `950161e83774cdfb839610c99e8515e2f781b4f6`; all temporary
workspaces, containers, and images cleaned up after verification):
- **Validation & Contracts (`passed` locally; Bicep `unverified` locally):**
  isolated `requirements-dev.txt` venv passed `117` root contract/readiness
  tests (`2` expected optional adapter skips) and `19` hosted publisher tests;
  20/20 relative links in `AGENTS.md` resolved; supply-chain verification
  (`agent-framework-core==1.26.0`), locked `uv sync`, and Ruff lint/format
  passed (`64` default files, `112` Order Resolution files); canonical
  contracts `9/9` (`0` skips); deterministic native MAF eval `9/9` scenarios
  passed with `local_factory_status=passed` and expected local
  `release_status=blocked` / `gate_status=unverified`. Generated `infra/tests`
  and `infra/validate.py` were not executable on the local workstation
  (missing Bicep `0.49.2+`; covered by exact-head CI `infra-validation`).
- **Functionality & Local Stacks (`passed` with explicit local seams):**
  default backend `187/187` and Order Resolution backend `340` passed (`1`
  intentional real-provider skip) against disposable PostgreSQL 17; Hosted
  Agent SDK loopback `114/114` passed; default and Order Resolution Compose
  stacks passed migrations, synthetic workflow smoke, `/healthz` (`204`),
  unauthenticated `/api/...` denial (`401`), CSP, non-root `uid=10001`, and
  `0700` checkpoint directory checks; generated hosted container passed
  `--network none` offline `ResponsesHostServer`/`prewarm` smoke. Local
  Compose smoke, isolated browser fixtures, and hosted SDK loopback remain
  separate verification boundaries and do not substitute for live Azure
  Foundry execution.
- **UI & Accessibility (`passed`):** default frontend unit `121/121` (clean
  solo), build, CSP, and isolated Playwright `10/10` passed; Order Resolution
  frontend unit `131/131`, build, CSP, and isolated Playwright `20/20` (incl.
  `13` responsive/axe checks across light/dark at 390/960/1440px) passed.
- **Telemetry (`passed` locally / `unverified` live):** hosted SDK/HTTPX
  propagation, stage observation, and offline AgentServer telemetry checks
  passed locally; live Application Insights parentage, Foundry trace
  visibility, and SDK privacy issue `#66` remain unverified/open pending
  separately authorized Azure deployment.
- **Security (`passed` locally / policy `#65` & privacy `#66` open):**
  unauthenticated `401` denial, CSP enforcement, non-root container UIDs,
  `0700` checkpoint mode, and no bind mounts in generated Compose verified
  locally; Azure Policy `#65` and SDK privacy `#66` remain unresolved.
- **Non-blocking observations recorded for later triage (not fixed before
  first authorized E2E cycle):**
  1. `maf-order-resolution/backend` test run emitted `109` psycopg unclosed
     connection `ResourceWarning`s (pre-existing; origin unestablished).
  2. `maf-default/frontend` `protocol-adapters.test.tsx > does not activate
     absent or disabled integrations` hit a 5s Vitest timeout once under
     4-way parallel CPU contention (`npm ci` + `vitest` + `uv sync`), then
     passed `121/121` cleanly solo (`9.86s`).
  3. Frontend Vite production builds emit an existing `>500 kB` bundle size
     warning (`~557 kB` default, `~565 kB` Order Resolution), and Node
     `v22.19.0` emits an `npm` `EBADENGINE` notice for `jsdom@31.0.1` /
     `w3c-xmlserializer@6.0.0`.
  4. Container builds behind TLS-intercepting local networks require
     configuring the already-supported `PYTHON_PACKAGE_INDEX` and
     `NPM_REGISTRY` build args locally without committing internal feed URLs.
- **Azure POC E2E & deferred parity work (`blocked` / deferred):** cloud
  deployment and live verification remain blocked pending separate Azure
  authorization; deferred MAF graph and durable event replay slices were not
  started prior to the first observed cycle. Keep PR #62 draft, self-approval
  disabled, **Approved / Not Validated**, and issues #65/#66 unresolved.

## PR #62 - Reference Studio and real stage observations

Implemented the source-grounded reference delta without copying the reference
runtime or replacing our structured workflow. The requested six Studio surfaces
now use authorized versioned projections; Order Resolution omits RAG, metadata
and protocol-debug panels. Isolated Test Tools exposes expected/observed
proposal-rule checks and explicitly uncovered integration cases.

Added separate observation storage/migration and bounded event-only capture from
the existing six spans. Review corrections require exact receipts, restore
contexts on exceptions, distinguish business failure from capture loss, isolate
old-event retry transactions, preserve microsecond ordering and avoid duplicate
legacy SSE ownership. Async profile/managed-identity reads retain existing
authorization, TLS, cancellation and admission limits. Retries remain
process-memory-only; the semantic query does not remove raw SDK traffic.

Evidence: isolated root discovery ran 117 tests with two existing optional
skips; focused producer, PostgreSQL, streaming and UI regressions passed.
Fresh generated full hosted SDK discovery passed 114 tests using the documented
hosted-first module path; placing the minimal API bridge first shadows the
full package and is not a product-code failure.
After restoring isolated native PostgreSQL, default backend discovery passed
187 tests and generated profile discovery ran 341 tests with one intentional
real-provider skip. The profile run emitted psycopg unclosed-connection
`ResourceWarning`s; their origin has not been determined.
Fresh generated frontend checks passed 121 default and 131 profile unit tests,
both builds/CSP, and 7 default plus 20 profile Playwright checks, including 13
responsive/axe checks. The existing large-chunk warning is retained; no live
UI verification was performed. Exact-head CI is tracked on
[PR #62](https://github.com/ppenumatsa1/agent-blueprints/pull/62).
No new deployment or Azure verification occurred. Next: require exact-head CI and obtain
separate rollout authorization. Keep the existing
POC's partial evidence, #65/#66, PR draft and **Approved / Not Validated**.

## 2026-11-29 - Corrected hosted route and telemetry privacy

| Time (US Central) | Status | Task | Completed details | PR |
| --- | --- | --- | --- | --- |
| 10:57 CST | In progress | POC telemetry | Version 13 was promoted but its callback base returned 404. Journal-published version 14 corrected the base and is fixed at 100%; a fresh ORS-001 completed with one claim, effect and terminal event. Application Insights showed linked API, Foundry, hosted and MAF spans, but 90 other hosted dependency URLs contained query strings. A locally tested urllib-disable and callback-path guard awaits exact-head CI and live verification. | #62 |
| 12:20 CST | Blocked | Telemetry privacy | Five deployed HTTPX logs contained synthetic callback identifiers. An uncommitted HTTPX log filter passed the 76-test hosted suite, but local probes still reproduce URL exposure in HTTP client exception and Azure SDK spans; no new deployment occurred. Resolve those surfaces and verify failure visibility before publication. | #62 |
| 12:27 CST | In progress | Azure SDK tracing | Local tests identified Azure Core `DistributedTracingPolicy` on the async Foundry storage path. A tracing-plugin prototype retained parented spans and error signals without the tested URL canaries; broader coverage and Azure verification remain outstanding. | #62 |
| 12:32 CST | In progress | Callback error privacy | A local 403 callback exposed its synthetic case identifier in a parent exception span. The local fix preserves the HTTP error type and status while removing the URL from its message; hosted business tests pass. Broader telemetry privacy remains unverified. | #62 |
| 12:44 CST | Blocked | Managed-identity log privacy | A synthetic managed-identity transport failure exposed its URL in Azure Identity warning logs. SDK span redaction did not protect this logging path; determine a scoped fix before publication. Attribution of all live identity dependencies remains unverified. | #62 |
| 12:46 CST | Blocked | Foundry storage log privacy | An uncaught synthetic storage transport failure exposed URL canaries in four AgentServer error logs, including exported logs. The span prototype preserves correlation and failure status, but the log privacy regression fails; no candidate was published. | #62 |
| 13:04 CST | In progress | Privacy and startup | Unintegrated filters pass combined synthetic identity/storage failure tests. A real AgentServer constructor probe found that a `RuntimeError` from the observability callback can be swallowed; integration must enforce a fail-closed postcondition. HTTPX transport-failure spans and UUID handling remain under investigation. | #62 |
| 13:28 CST | In progress | SDK privacy integration | The local Azure Core plugin and targeted SDK logging filters protect tested storage, identity and startup failure paths; the host fails closed. The hosted suite passed 91 tests before a final sanitized error-event refinement, followed by seven passing Azure Core tests. Explicit tracing disablement is preserved; an unset setting may auto-enable. HTTPX transport-exception privacy remains blocked, and no new candidate was deployed. | #62 |
| 13:53 CST | Locally verified | HTTPX privacy | Tested sync/async transport failures retain error status and sanitized exception types without URL-bearing messages. Optional HTTP header capture is disabled. Hosted tests passed 97, publisher tests passed 19, and the isolated repository suite ran 116 with two optional skips. Arbitrary parent spans, baggage, deployed metric settings, exact-head CI, and live verification remain outstanding; urllib spans and duration metrics are disabled. | #62 |
| 13:57 CST | Blocked | AgentServer baggage | A local real-bootstrap probe exported synthetic inbound and locally created baggage through Azure Monitor logs and native spans. Trace-context-only propagation prevented inbound baggage but not all locally created baggage in logs. No new deployment occurred; live exposure is unverified. | #62 |
| 14:06 CST | Blocked | Responses-host baggage | With traceparent and no inbound baggage, a synthetic request through the real Responses host exported SDK-created response and conversation identifiers in logs and a conversation identifier on native MAF spans. Trace parentage and the tested MAF error signal remained. Live exposure is unverified. | #62 |
| 14:08 CST | Blocked | Native SDK log messages | An independent local reproduction also showed synthetic response, conversation and checkpoint identifiers directly in AgentServer and MAF console log messages. Whether those messages reach Azure export is unverified. No new deployment occurred. | #62 |
| 14:10 CST | Blocked | Privacy alternatives | A public logging-handler wrapper removed baggage from tested Python log attributes but did not cover direct OpenTelemetry log emission or native SDK message bodies. A public span-start processor sanitized tested MAF spans but not identifiers added later by the application hook. The alternatives were not integrated; Azure and OTLP export remain unverified. | #62 |
| 14:19 CST | Blocked | Privacy alternatives | The inspected request path used Python logging; direct OpenTelemetry emission was demonstrated only by synthetic injection. A refined handler preserved tested error, latency and trace signals but leaked a synthetic checkpoint identifier with spaces and synthetic exception details. A separate MAF probe showed that start-only span redaction misses later attribute writes. No alternative was integrated or deployed; Azure and OTLP results remain unverified. | #62 |
| 14:21 CST | Blocked | Session enrichment | A local AgentServer processor probe showed that a configured synthetic session ID is added to log attributes even when baggage is cleared. The live configuration and export are unverified. | #62 |
| 14:28 CST | In progress | POC privacy timebox | The user directed the team to continue the SDK privacy fix for 30 minutes and, if unresolved at 14:58:12 CST, track it in a GitHub issue and proceed with the development POC. Critical and security-critical safeguards remain required; no failed check is relabeled as passed. | #62 |
| 14:49 CST | In progress | SDK privacy investigation | A local generated-workflow probe found the synthetic conversation ID in a correlation property, not the origin-only URL, of six HTTPX dependency envelopes. No direct OpenTelemetry or HTTPX logs were observed on that tested path; a synthetic direct-OpenTelemetry log still bypassed the proposed unintegrated handler. One loopback probe was flaky; Azure export remains unverified. | #62 |
| 14:58 CST | Deferred | SDK privacy investigation | The timebox expired with SDK log privacy unresolved. The sanitized follow-up is tracked in [issue #66](https://github.com/ppenumatsa1/agent-blueprints/issues/66); proceed only with synthetic POC data and retain critical security safeguards. No new candidate deployment or exact-head candidate CI has occurred. | #62 |
| 15:16 CST | Partial | Telemetry rollout | Candidate `b295634` passed [exact-head CI 8/8](https://github.com/ppenumatsa1/agent-blueprints/actions/runs/46309589933), and hosted version 15 was published and routed at 100%. Synthetic ORS-001 completed with one claim, effect and terminal event. API and web image content was unchanged; protected settings, identities and secrets were preserved. | #62 |
| 15:21 CST | Blocked | Live telemetry verification | Compared with version 14, checked query-bearing dependency URLs fell from 90 to zero and HTTPX request messages from five to zero; both traces had 119 dependencies and 14 log messages matching a query-bearing URL pattern. Five version-15 Foundry HTTP dependencies reported 404 failures, while version-14 logs also showed five storage 404s; correspondence and meaning remain unverified. Workflow, HTTP, request and database links were observed with one upstream parent missing. POC Foundry browser access was denied; metric preservation, full correlation and noise reduction remain unverified. [Issue #66](https://github.com/ppenumatsa1/agent-blueprints/issues/66) tracks privacy. | #62 |
| Later | Deferred | SDK privacy disposition | The user deferred the unresolved SDK privacy follow-up in existing [issue #66](https://github.com/ppenumatsa1/agent-blueprints/issues/66) for the synthetic-only POC. No pass or duplicate issue. Authorized non-tab telemetry checks continue independently of browser verification; critical and security-critical checks still apply. | #62 |
| Later | Baseline only | Isolated browser smoke | The deployed baseline passed signed-out smoke in isolated Playwright Chromium. Neither the status fix nor the layout candidate is recorded as deployed or live-verified. The user authorized isolated Playwright for local and authorized live checks, not access to the user's tabs or browser state. Missing distinct requester/reviewer authentication blocks only the affected approval/rejection checks. | #62 |
| Later | Locally verified | Workflow Studio | Automatic decisions now display as not applicable; metadata labels the authoritative Case ID without a duplicate correlation label. The responsive studio retains drafts, distinguishes recorded outcomes from evidence, and labels live and polling activity separately. The generated profile passed 59 focused unit tests, 10 local Playwright Chromium checks, production build and CSP. Next: exact-head CI and authorized live verification. | #62 |
| 16:42 CST | Partial | Workflow Studio rollout | Candidate `fd99bc78d0a8c1ac8c63bd555caebbf66cb3e1ec` passed [exact-head CI 8/8](https://github.com/ppenumatsa1/agent-blueprints/actions/runs/46317965048). ACR build `ch13` produced web digest `sha256:7780603fcea3f08099b612fee459a2079673b01bfbf7a33b5ff730906da0926d`; revision `aborsfoundpv2n45-web--pr62-fd99bc7` is ready at 100%. Protected settings and secrets remained unchanged, self-approval remains disabled, isolated signed-out Playwright passed, and the protected cases endpoint returned 401 without authentication. Authenticated UI and distinct-reviewer checks remain unverified. | #62 |
| 16:46 CST | Partial | Synthetic Azure verification | ORS-001 completed with one claim, one effect and one terminal event. ORS-006/007 and all three ORS-008 variants returned their expected policy failures with no claims, effects or decisions and one terminal event each. ORS-004 remains unverified because its first response was terminal, so its pre-completion replay was not observed. | #62 |
| Later | Partial | Fresh telemetry verification | The fresh ORS-001 trace linked API, Foundry, hosted agent and MAF spans, with one upstream parent unobserved. Five of 119 dependencies failed with 404; checked dependency URL fields had no query, UUID or callback-path markers, and no failed requests or exception rows were found. Fourteen logs still matched a query-bearing URL pattern. Overall privacy, metric preservation and Foundry portal visibility remain unverified. | #62 |

Old development sessions and traces are disposable; existing authentication,
authorization, case bindings, idempotency, and distinct-actor approval remain
required. The previously documented seven audit findings are superseded by the
nine unresolved findings in [issue #65](https://github.com/ppenumatsa1/agent-blueprints/issues/65),
including the PostgreSQL TLS reporting discrepancy. Foundry portal visibility,
hosted baggage and exception exposure, and authenticated UI behavior remain
unverified. The PR stays draft and the plan **Approved / Not Validated**.

## 2026-11-27 - Approved observability and studio follow-up

| Time (US Central) | Status | Task | Completed details | PR |
| --- | --- | --- | --- | --- |
| 06:00 CST | Complete | Trace ingestion | A fresh synthetic run produced connected API, Foundry, MAF, and database spans. | #62 |
| 06:40 CST | In progress | Telemetry and studio | Infrastructure checks passed; the root suite ran 114 tests with two optional adapters skipped. Telemetry is underway; partial UI work is paused until telemetry verification. | #62 |
| 06:54 CST | Complete | Noise baseline | The original trace had 119 dependency rows, 26 token requests, and 200 log rows, 81 of which were credential noise. Successful request metrics were present. | #62 |
| 06:59 CST | In progress | Telemetry review | Focused API and hosted tests passed, but exception privacy and sampled-flag correlation issues require correction before UI work resumes. | #62 |
| 07:38 CST | In progress | Telemetry review | Focused API and hosted tests pass; review identified a fail-open redaction path and polling-root retention that need resolution before rollout. | #62 |
| 08:12 CST | Blocked | Telemetry review | Redaction failure now fails closed in local tests. Sampled polling roots are still retained to preserve returned trace parentage; broader HTTP telemetry privacy and useful failure diagnostics need review. No follow-up rollout has occurred. | #62 |
| 08:42 CST | Blocked | Telemetry privacy | Local probes identified additional Azure SDK path/exception exposure and inbound baggage exposure in AgentServer logs; these remain unresolved. Telemetry is not deployment-ready. | #62 |
| 08:58 CST | Blocked | Telemetry privacy | Synthetic local probes reproduced URL path and allowed query values in Azure Monitor dependency envelopes, exception text in OTLP spans, and untrusted baggage in Azure Monitor log envelopes. The deployed export paths remain unverified. Disabling SDK instrumentation alone loses dependency spans and propagation. | #62 |
| 09:11 CST | In progress | Parallel implementation | User authorized separate telemetry and studio worktrees. Prior uncommitted candidates are preserved; integration and deployment await both workstreams and their checks. | #62 |
| 09:17 CST | Blocked | Authenticated UI preflight | Browser access to the existing POC tab was not approved; authenticated browser verification remains unverified. Local work and CI preparation continue without bypassing browser approval. | #62 |
| 09:18 CST | Complete | Integration baseline | The isolated integration worktree passed 18 infrastructure tests, 18 hosted publisher tests, and 114 root tests with two optional adapter skips. Both implementation workstreams remain in progress. | #62 |
| 09:20 CST | In progress | Telemetry | A separate worktree produced a locally tested partial backend change that suppresses fast successful polling operation logs. Hosted privacy and polling-span reduction remain unresolved; the candidate has not been integrated or deployed. | #62 |
| 09:22 CST | In progress | Workflow Studio | A local candidate passed frontend, generated-profile, accessibility, and proxy-configuration checks. Search, editable use-case inputs, and approval-state wording need follow-up before final integration. | #62 |
| 09:24 CST | In progress | Local integration | Initial telemetry and studio commits are integrated in an isolated worktree. Focused telemetry (30), generator (10), and frontend (62) tests passed; the frontend build and CSP check passed. Further privacy and UX work remains. | #62 |
| 09:26 CST | In progress | Generated UI and telemetry | The independently generated UI passed 70 tests, build, CSP, and responsive browser checks. Hosted probes still expose synthetic exception text and downstream baggage in OTLP; mitigation is under investigation. | #62 |
| 09:31 CST | Complete | Local studio checks | History search, editable inputs, and approval-state wording are integrated. Source and generated UI tests passed (63 and 72), as did builds, CSP, and responsive browser checks. Azure UI verification remains pending. | #62 |
| 09:32 CST | Complete | Local history checks | Generated-project history browser tests passed (5); the production-built studio signed-out smoke passed (1). These checks do not replace authenticated Azure UI verification. | #62 |
| 09:33 CST | Blocked | Hosted telemetry | A local test of the pinned AgentServer bootstrap and loopback OTLP collector reproduced synthetic downstream baggage in logs and exception text in traces. Supported exporter injection was not found; the partial mitigation is not a complete privacy fix. | #62 |
| 09:36 CST | In progress | Hosted telemetry | Investigating the documented custom observability callback as a possible privacy-safe alternative; equivalent native tracing, exporter behavior, and error visibility still need proof. | #62 |
| 09:40 CST | Blocked | Hosted telemetry | An experimental application-owned callback sanitized synthetic Azure Monitor and OTLP export envelopes while retaining tested parentage and error status. It did not establish native Foundry enrichment, identity, metrics, or all destinations, and conflicts with the approved AgentServer-owned initialization requirement; it is not implemented. | #62 |
| 09:44 CST | Blocked | Hosted telemetry | The documented AgentServer configuration exposes no confirmed ordered sanitizer for all managed exporters. Actual A365, OTLP, and platform-injected settings remain unknown; the existing connected Azure trace does not verify export privacy. Obtain a supported privacy boundary and verify the enabled destinations before rollout. | #62 |
| 09:48 CST | In progress | Deployed telemetry and UI | The user directed an evidence-first investigation of actual configuration and authorized synthetic exposures while independently tested UI work continues. Local canaries alone are not proof of a deployed leak. | #62 |
| 09:52 CST | Complete | Local authenticated UI flow | A generated-profile test exercised loading, editing, scoped submission, history, activity, and server-gated decisions using mocked identity and services. The generated UI suite passed 73 tests. Real authenticated Azure browser behavior remains unverified. | #62 |
| 09:55 CST | In progress | Draft PR integration | UI and partial backend telemetry changes were published for independent review. Exact-head CI has not yet started; hosted privacy investigation and deployment remain pending. | #62 |
| 10:03 CST | Complete | Preliminary exact-head CI | Readiness run `46029725804` passed 8/8 jobs on `11db5c44df7f8f8eb9e4d6d06996def7353f331b`. Later changes require their own exact-head CI. | #62 |
| 10:06 CST | In progress | Deployed telemetry privacy | An aggregate query of a previously authorized synthetic trace confirmed its case identifier in five hosted dependency URL fields. Deployed baggage and exception exposure remain unverified; this finding does not establish a customer-data leak. Source-specific mitigation and correlation tests are in progress. | #62 |
| 10:11 CST | In progress | Confirmed URL exposure | The user requested a minimal supported fix, independent URL/baggage/exception tests, and exact-head CI. Prepare the subsequent Azure rollout and authenticated UI test after CI; do not start them in this request. | #62 |
| 10:20 CST | Locally verified | Hosted callback URLs | Public HTTPX request hooks remove path, query, and userinfo from locally exported dependency URLs; exporter envelope, OTLP, status, metrics, and parentage checks passed. Deployed instrumentation scope is inferred, and the fix is not yet live. Separate local OTLP probes still exposed downstream baggage and exception text; deployed exposure remains unverified. | #62 |
| 11:45 CST | Locally verified | Workflow Studio UI | Shared frontend passed 64 tests, build, CSP, and Chromium E2E local/history/studio (1/5/1). A fresh generated Order Resolution frontend passed 74 tests, build, CSP, E2E (1/5/1), and responsive accessibility (1). The timeline now has distinct empty copy and status text uses semantic theme tokens. Exact-head CI, Azure deployment, and authenticated live UI verification remain pending. | #62 |
| 11:50 CST | In progress | Exact-head CI trigger | No automatic PR check run appeared after the UI candidate push. Added a manual dispatch trigger to the existing readiness workflow; its eight jobs are unchanged. Exact-head 8/8 result remains pending before any Azure rollout. | #62 |

- **Issues:** Useful Foundry/Application Insights transaction spans are
  obscured by credential and polling noise; the current operator UI does not
  match the usable three-panel MAF Workflow Studio reference.
- **Approved sequence:** Implement telemetry and the reference-aligned UI in
  parallel in separate worktrees; integrate, validate, and deploy both together
  on the existing development POC before remaining scenario testing.
- **Requirements:** Preserve errors, slow requests, metrics, correlation,
  authentication, authorization, and self-approval controls. Avoid unnecessary
  framework and CopilotKit upgrades.
- **Foundry ingestion cause and correction:** The POC Application Insights
  component disables local authentication, but the project connection used
  API-key authentication and the project identity lacked the component-scoped
  telemetry role. The existing connection now uses project managed identity
  and the project identity has the narrowly scoped publisher role. A fresh
  synthetic ORS-001 produced a connected API, Foundry platform, hosted MAF,
  and database trace in Application Insights. Environment-specific identifiers
  and raw evidence are retained outside this public repository.
- **Noise baseline:** A bounded query for that trace returned 119 dependency
  rows, including 26 managed-identity token requests, and 200 hosted-agent log
  rows, including 81 credential initialization or successful-token messages.
  Two initial Windows CLI queries failed with `BadArgumentError`; the same
  read-only query succeeded with single-quoted KQL string literals.
- **Metric baseline:** The API exported `blueprint.operations` and
  `blueprint.operation.duration` for successful `http.request` operations.
  The baseline window contained no failed-request metric sample, so failure
  metric preservation still requires a focused check.
- **Local contract checks:** The Foundry connection and scoped-role changes
  passed all 18 infrastructure tests, and the Bicep template compiled. The
  role's deterministic assignment seed matches the existing scoped deployment.
  The isolated root suite ran 114 tests: 112 passed and two optional
  application-adapter tests were skipped because no adapters were selected.
  These checks do not replace exact-head CI or Azure rollout verification.
- **Historical remaining gaps:** At that time, noise reduction and UI changes
  were in progress and not yet deployed or verified. The initial frontend test could not start because
  Vitest was absent; dependencies were restored from the existing lockfile and
  the test had not yet been rerun. Foundry portal trace visibility remained
  unverified after a `403`; the later current status is recorded above.

## 2026-11-27 - PR #62 development POC deployment

Status: **Development POC deployed; validation partial**. The deployment plan
remains **Approved / Not Validated**, PR #62 remains draft, and production
readiness is not claimed.

### Hosted-agent startup failure

- **Issue:** Foundry hosted-agent version 10 failed before application
  initialization. Its session log reported
  `PermissionError: [Errno 13] Permission denied:
  '/home/session/.agentserver'`.
- **Cause:** Foundry set `HOME=/home/session`, while the non-root image user
  owned `/home/hosted`. AgentServer derived its default file-backed state root
  from `HOME` and could not create the required directories.
- **Impact:** The first ORS-001 case was created, but the API did not receive an
  acknowledged Foundry start within the bounded timeout and recorded
  `AmbiguousCreate`. That case was not replayed.
- **Fix:** Set
  `AGENTSERVER_STATE_ROOT=/home/hosted/.agentserver` in a permission-only image
  layer based on the verified version-10 image digest. Local construction with
  Foundry's `HOME=/home/session` override completed without filesystem errors.
  The corrected immutable image was pushed as
  `sha256:278843a486038c230c78bd658bd1e1a9a59a8c3c40f05dcdbafbd9a27b07223c`.
- **Evidence:** The image was journal-published as hosted-agent version 11,
  reached `active`, and was promoted to the fixed 100% route. Final version-11
  sessions executed ORS-001 and ORS-004 successfully.
- **Historical record:** The original ambiguous version-10 case remains
  unchanged. A new authorized case was used rather than replaying its unknown
  start operation.

### Image publisher correction

- **Issue:** Foundry rejects platform-reserved variables in image-container
  definitions, including `FOUNDRY_PROJECT_ENDPOINT`,
  `APPLICATIONINSIGHTS_CONNECTION_STRING`, and
  `APPLICATIONINSIGHTS_AUTH_MODE`.
- **Fix:** Image publication filters those variables from the submitted
  container definition while retaining the complete target configuration in
  the journaled publication identity.
- **Evidence:** All 18 focused publisher tests passed. Operation
  `pr62-3cfdbd9-image-v3-homefix-20261127t1114z` acknowledged active version 11
  on the expected immutable digest while the route remained fixed to version
  10.

### Web proxy corrections

- **Issue:** The generated web proxy first targeted the Docker Compose hostname
  `api:8000`; the initial Azure HTTPS correction then forwarded the public web
  hostname to the API upstream and returned HTTP 502.
- **Fix:** The deployed web revision uses the API HTTPS FQDN, TLS SNI, and the
  upstream host header.
- **Evidence:** Revision `aborsfoundpv2n45-web--pr62-3cfdbd9-v3` is healthy at
  100% traffic; the root, health endpoint, and authenticated proxied API path
  returned their expected responses.
- **Remaining gap:** The deployment-portable nginx correction is not yet
  represented in the repository-generated web configuration.

### Final authorized scenario results

- **ORS-001:** completed; one claim, one effect, one terminal event.
- **ORS-004:** completed idempotently; original outcome returned, one effect,
  and no duplicate terminal event.
- **ORS-006:** failed explicitly with `policy_evidence_missing`; zero effects
  and one terminal event.
- **ORS-007:** failed explicitly with `policy_evidence_conflict`; zero effects
  and one terminal event.
- **ORS-008:** the digest-invalid, expired, and non-applicable variants all
  failed explicitly with `policy_evidence_invalid`; each had zero effects and
  one terminal event.
- **Remaining gaps:** ORS-002, ORS-003, ORS-005, and ORS-009 were not run.
  Seven Azure Policy audit findings remain unresolved. The evidence is for a
  development POC only.
