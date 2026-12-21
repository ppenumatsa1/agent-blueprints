# Acceptance matrix and results

## Run context

- **Source repository and revision:** `ppenumatsa1/agent-blueprints`; current candidate is an uncommitted integration working tree based on `2563c14256e0e8f61fd7b5ca9623d70e2dcedffd`. No commit or PR identifies the combined tree.
- **Environment/operator:** Local Windows validation used Python 3.12.10, Node.js 22.24.0, Docker and PostgreSQL 17. The intended Azure target remains the owner-specified East US 2 tenant/subscription. Do not put tenant IDs, principal IDs, secrets, or private evidence in this repository.
- **Deployment target:** The dedicated resource group and scoped app registrations are being configured in the approved environment; no application/database deployment, deployed revision or published digest is claimed yet.
- **Applicable profile/checks:** POC profile; G1–G6 organize checks and are not sequential approval gates.
- **Builder/verifier:** Outcome owners verify their own changes; coordinator verifies integration. This is not a separate independent-verifier claim.
- **Timing:** Execution started at `2026-12-21T12:29:20-06:00`; integration completion is recorded below. No deployed slice or final live acceptance was observed. Active work, external waiting, and coordination overhead were not independently measured.
- **Current run status:** The approved follow-up's affected local builds, suites, container runtime smoke, Bicep contracts, dependency audits and structural/documentation checks pass after one targeted harness-fix cycle. Hosted checks and deployed acceptance remain `unverified`; historical results retain their original scope.

All source references below mean the current uncommitted working tree based on the stated baseline; they are not a commit or deployed revision.

## Requirement and case matrix

| Requirement ID / source | Case ID and expected result | Category / check / evidence source | Source revision | Environment / deployment revision | Result and observed outcome |
| --- | --- | --- | --- | --- | --- |
| F1 | Catalog, cart CRUD, and server totals | G1/G5; `quality`, `acceptance` | Working tree | Local component tests; no deployed app | `unverified`; no real-identity end-to-end run |
| F2 | Successful checkout yields one order and stock decrement | G1/G5; `acceptance` | Working tree | Deployed flow pending | `unverified` |
| F3 | Decline creates no accepted order or stock effect | G1/G5; `acceptance` | Working tree | Deployed flow pending | `unverified` |
| F4 | Invalid quantity/insufficient stock rejected without corruption | G1/G5; `acceptance` | Working tree | Deployed flow pending | `unverified` |
| F5 | Same key replays; conflicting intent returns 409; no duplicate effects | G1/G5; `quality`, `acceptance` | Working tree | Deployed flow pending | `unverified` |
| F6 | Alice/Bob ownership isolation, Customer Admin denial, Charlie/Dana Customer access | G2/G5; `security`, `acceptance` | Working tree | Genuine user sessions pending | `unverified`; existing actors resolve through read-only discovery, but deployed sign-ins and cases are not tested |
| F7 | `ppenumatsa` Admin views orders/attempts and changes inventory | G2/G5; `security`, `acceptance` | Working tree | App role assignment and live test pending | `unverified`; local UI tests pass, but deployed role enforcement/sign-in was not tested |
| F8 | Scheduled one-state-per-tick sequence, event/notification idempotency | G1/G5; `quality`, `acceptance` | Working tree | Deployed job pending | `unverified`; worker tests pass locally, no scheduled run observed |
| F9 | Re-sign-in returns own order history/status/notifications | G5; `acceptance` | Working tree | Genuine user sessions pending | `unverified` |
| N1 | ACA frontend/API reachable; backend healthy with DB | G3; `deployment` | Working tree | Local container smoke only; ACA not deployed | `unverified` |
| N2 | Entra sign-in, protected API, and Admin denial | G2; `security` | Working tree | Live identity tests pending | `unverified` |
| N3 | Bicep deployment, one migration, distinct managed identities, least privilege, scheduled job | G3; `deployment` | Working tree | Three templates compile/lint/contracts pass; deploy and grants pending | `unverified` |
| N4 | Correlated privacy-safe checkout and job telemetry | G4; `observability` | Working tree | App Insights evidence pending | `unverified` |
| N5 | Exact-revision build/quality/structural/secret/SAST/dependency checks pass | G1/G2/G6; `quality`, `security`, `compliance` | Working tree | Affected local checks pass; exact-head hosted CI pending | `unverified`; npm/pip audits report no known vulnerabilities, but required hosted secret/SAST/resolved-dependency scans are not yet observed |
| N6 | Deployed automated successful order and negative path | G5; `acceptance` | Working tree | Deployed E2E pending | `unverified` |
| N7 | Twenty bundled synthetic SVGs served from the frontend origin without bearer tokens; unknown asset 404, security/cache headers and rendered catalog image | G2/G3; `security`, `deployment` | Working tree | Current local nginx/asset smoke passes; deployed render pending | `unverified` live; no Blob or private-network provisioning is required |
| N8 | Six documentation roles, 4+1 views, canonical identity flow, manifest and structural validation | G6; `documentation`, `compliance` | Working tree | Current structural validator and 34 targeted documentation/compliance tests pass | `passed` for local structural coverage, with one Windows symlink skip; not functional/deployed acceptance |

## Verification coverage

### Historical integration results

The following results were recorded at 13:30:49 CST before the owner-approved
static-image/public-network/container follow-up. They are retained, not
relabelled as current-candidate results.

- Frontend: `npm run lint`, `npm run format:check`, `npm run typecheck`, `npm test` (48 tests) and `npm run build` passed in `frontend`. A local image built successfully; container smoke returned `/healthz` 200, served a deep-link SPA fallback with CSP, and applied the runtime API proxy. No real API or Entra flow was exercised by that smoke.
- Backend: Ruff, format, mypy, Bandit and 30 tests passed against an isolated PostgreSQL 17 container; one existing Starlette/httpx deprecation warning was emitted.
- Fulfillment: 20 tests, both Ruff selections, formatting and strict mypy passed against the actual backend adapter source.
- Acceptance harness: 13 helper tests passed, seven deployed Playwright cases were discovered (not run), and JavaScript syntax checks passed.
- Infrastructure and Factory: both Bicep files compiled and linted; Factory verification passed 99 tests with two skips; `git diff --check` and project structural compliance passed.
- Frontend dependency audit at that checkpoint did not complete because the configured package proxy returned HTTP 429; the successful follow-up below supersedes that audit status.
- Structural compliance passed on that uncommitted integration tree with `python factory/verification/scripts/validate_project_compliance.py golden-paths/apps/mini-ecommerce`; it validates declarations and local references only.

### Current follow-up observations

- At 15:01:18 CST, full static re-evaluation found no remaining source FAIL: twenty SVGs exist and parse (maximum 1,035 bytes), eighteen Python sources AST-parse, affected TOML/JSON/profile YAML and JavaScript/PowerShell syntax parse, and all three container build contexts are present. This is not build, suite or runtime evidence.
- Frontend and verification `npm audit --audit-level=high` retries through the configured registry each exited zero with zero vulnerabilities. Unchanged lockfile hashes and evidence limits are recorded in [evidence.json](evidence.json); no repeat install or audit was needed.
- Required exact-head CI and secret/SAST/resolved-dependency scans: not run. No E2E case was run against Azure.
- At 15:31 CST, affected current local validation is complete: backend 36 PostgreSQL-backed tests, worker 20 tests, verification 15 helper tests, and frontend 83 distinct tests (61 unaffected initial passes plus 22 targeted asset-test passes after the harness fix). Lint/format/type checks, locked resolution/sync, OpenAPI no-diff, wheel/sdist, Bandit and pip-audit pass.
- All three container builds and backend/job non-root/trusted-CA/import smoke checks pass. Real loopback nginx smoke serves all twenty SVGs with the expected MIME/security/cache behavior, rejects an unknown SVG with 404, and serves health/deep links. Temporary test containers were removed.
- All three Bicep templates compile/lint and pass the shared infrastructure contract checks. The current structural validator and 34 targeted Factory tests pass; one Windows-specific symlink case is skipped locally. One targeted fix cycle repaired test/check harnesses, not application behavior; successful unaffected checks were not repeated.
- Telemetry and managed identity evidence: pending live deployment.
- No model/agent evaluations apply.
- Current preflight: CLI account/tenant/subscription and subscription permissions match the authorization. Use CLI while the owner checks MCP separately; do not broaden permissions. PostgreSQL is Registered; generic quota `BadRequest` is not a capacity value. US SKU catalogs are not allocation proof. A dedicated POC resource group now exists in East US 2; no database allocation is claimed.
- All five existing designated actors resolve. Fresh readback found one Customer account disabled; do not change or replace that identity. Scoped API/SPA app setup continues independently; all genuine sign-ins and role-enforcement acceptance remain unverified.

## Summary and gaps

- **Execution start:** 2026-12-21T12:29:20-06:00 (first parallel workstream launch).
- **First deployed vertical slice:** Not observed.
- **Integration completion:** `2026-12-21 13:30:49 CST` (`2026-12-21T19:30:49Z`), after local validation and documentation reconciliation.
- **Final acceptance:** Not observed.
- **Active work, external waiting, and coordination overhead:** Record observed durations at final acceptance; do not sum parallel workstream durations.
- **Current outcome:** Affected current local checks pass after one bounded harness-fix cycle; hosted checks and deployed POC acceptance are not claimed.
- **Owner / next action:** Continue autonomously with draft PR/exact-head hosted CI/security, scoped Azure provisioning and app roles/database grants, immutable deployment and live acceptance. An actual East US 2 allocation failure permits the owner's preauthorized cost-comparable approved US fallback/equivalent development SKU; record the failure and decision. Record human-only sign-in/account restrictions while continuing unaffected work; create no users, weaken no controls and do not merge.
