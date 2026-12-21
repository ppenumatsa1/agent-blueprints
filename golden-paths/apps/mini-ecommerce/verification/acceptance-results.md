# Acceptance matrix and results

## Run context

- **Source repository and revision:** `ppenumatsa1/agent-blueprints`; published application/image source is `fa6095a711635401e8beba02b71a1f700956c9d6` in draft [PR #73](https://github.com/ppenumatsa1/agent-blueprints/pull/73). Current database-target/configuration and acceptance-harness follow-ups require their own publication and hosted result.
- **Environment/operator:** Local Windows validation used Python 3.12.10, Node.js 22.24.0, Docker and PostgreSQL 17. Use the authorized Azure CLI tenant/subscription; application resources remain East US 2 and the owner-approved database-only fallback is South Central US. Do not put tenant IDs, principal IDs, secrets, or private evidence in this repository.
- **Deployment target:** Registry, environment, telemetry and four managed identities exist; three images are published by immutable digest. The South Central US PostgreSQL server reports Ready on the same B1ms SKU and the repaired foundation completed at 16:43 CST. Workload deployment and database bootstrap/grants remain in progress; no running-image, healthy application or business-acceptance claim follows.
- **Applicable profile/checks:** POC profile; G1–G6 organize checks and are not sequential approval gates.
- **Builder/verifier:** Outcome owners verify their own changes; coordinator verifies integration. This is not a separate independent-verifier claim.
- **Timing:** Execution started at `2026-12-21T12:29:20-06:00`; integration completion is recorded below. No deployed slice or final live acceptance was observed. Active work, external waiting, and coordination overhead were not independently measured.
- **Current run status:** Application-source local checks and hosted CI/security pass. Current-actor harness discovery has six cases and 16 helper tests pass after the accessible SVG-title regression fix. Database-target/configuration follow-ups pass affected Bicep contracts but need their new-head hosted result. Deployed business acceptance remains `unverified`; historical results retain their original scope.

Working-tree references below mean the scoped follow-up to the published application source, not a deployed revision. Hosted outcomes apply only to their explicitly identified commit.

## Requirement and case matrix

| Requirement ID / source | Case ID and expected result | Category / check / evidence source | Source revision | Environment / deployment revision | Result and observed outcome |
| --- | --- | --- | --- | --- | --- |
| F1 | Catalog, cart CRUD, and server totals | G1/G5; `quality`, `acceptance` | Working tree | Local component tests; no deployed app | `unverified`; no real-identity end-to-end run |
| F2 | Successful checkout yields one order and stock decrement | G1/G5; `acceptance` | Working tree | Deployed flow pending | `unverified` |
| F3 | Decline creates no accepted order or stock effect | G1/G5; `acceptance` | Working tree | Deployed flow pending | `unverified` |
| F4 | Invalid quantity/insufficient stock rejected without corruption | G1/G5; `acceptance` | Working tree | Deployed flow pending | `unverified` |
| F5 | Same key replays; conflicting intent returns 409; no duplicate effects | G1/G5; `quality`, `acceptance` | Working tree | Deployed flow pending | `unverified` |
| F6 | Alice/Bob ownership isolation, Customer Admin denial, Charlie Customer access | G2/G5; `security`, `acceptance` | Working tree | Four current actor bindings/assignments verified; genuine sessions pending | `unverified`; Dana is intentionally excluded, not blocked or deferred; live isolation/role cases have not run |
| F7 | `ppenumatsa` Admin views orders/attempts and changes inventory | G2/G5; `security`, `acceptance` | Working tree | App Admin assignment verified; live test pending | `unverified`; configuration and local UI checks do not prove deployed role enforcement/sign-in |
| F8 | Scheduled one-state-per-tick sequence, event/notification idempotency | G1/G5; `quality`, `acceptance` | Working tree | Deployed job pending | `unverified`; worker tests pass locally, no scheduled run observed |
| F9 | Re-sign-in returns own order history/status/notifications | G5; `acceptance` | Working tree | Genuine user sessions pending | `unverified` |
| N1 | ACA frontend/API reachable; backend healthy with DB | G3; `deployment` | Working tree | Actual workload deployment and DB bootstrap in progress | `unverified`; local smoke and server allocation are not live application health |
| N2 | Entra sign-in, protected API, and Admin denial | G2; `security` | Working tree | Live identity tests pending | `unverified` |
| N3 | Bicep deployment, one migration, distinct managed identities, least privilege, scheduled job | G3; `deployment` | Working tree | Three-template contracts and actual foundation pass; workloads/bootstrap/grants/schedule pending | `unverified`; PostgreSQL allocation and Entra app roles do not prove SQL grants or migration |
| N4 | Correlated privacy-safe checkout and job telemetry | G4; `observability` | Working tree | App Insights evidence pending | `unverified` |
| N5 | Exact-revision build/quality/structural/secret/SAST/dependency checks pass | G1/G2/G6; `quality`, `security`, `compliance` | App source `fa6095a7`; follow-up working tree | App-source hosted CI/security pass; follow-up hosted revision pending | `unverified` for the follow-up; prior green CI/security and clean npm/pip audits are not evidence for a new head |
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
- Hosted [CI](https://github.com/ppenumatsa1/agent-blueprints/actions/runs/50906828662) and [security](https://github.com/ppenumatsa1/agent-blueprints/actions/runs/50906828632) passed for published application source `fa6095a711635401e8beba02b71a1f700956c9d6` at 15:53 and 15:54 CST. Current follow-ups need their own hosted revision; no Azure E2E pass is inferred.
- At 15:31 CST, affected current local validation is complete: backend 36 PostgreSQL-backed tests, worker 20 tests, verification 15 helper tests, and frontend 83 distinct tests (61 unaffected initial passes plus 22 targeted asset-test passes after the harness fix). Lint/format/type checks, locked resolution/sync, OpenAPI no-diff, wheel/sdist, Bandit and pip-audit pass.
- All three container builds and backend/job non-root/trusted-CA/import smoke checks pass. Real loopback nginx smoke serves all twenty SVGs with the expected MIME/security/cache behavior, rejects an unknown SVG with 404, and serves health/deep links. Temporary test containers were removed.
- All three Bicep templates compile/lint and pass the shared infrastructure contract checks. The current structural validator and 34 targeted Factory tests pass; one Windows-specific symlink case is skipped locally. One targeted fix cycle repaired test/check harnesses, not application behavior; successful unaffected checks were not repeated.
- Telemetry and managed identity evidence: pending live deployment.
- No model/agent evaluations apply.
- Current environment: CLI account/tenant/subscription and permissions match the authorization. Use CLI while the owner checks MCP separately; do not broaden permissions. Actual East US 2 allocation failed `SkuNotAvailable`; the new South Central US server now reports Ready on Standard_B1ms. A retained failed-name location binding required a database-only name override. Concurrent TLS/administrator writes caused provider busy/inaccessible errors; serialization fixed those and the foundation completed at 16:43 CST. Application resources remain East US 2.
- At 16:08 CST, Graph readback verified exactly operator Admin plus Alice/Bob/Charlie Customer assignments. Dana is intentionally disabled and excluded; only our superseded Dana app assignment was removed, with no user mutation. Genuine sign-ins and live role enforcement remain unverified.
- At 16:11 CST, all three production images were published by immutable digest. Backend and frontend source are unchanged by the database/harness follow-ups; image publication is not running-image evidence.
- The current harness has six active deployed cases. A focused regression reproduced N7's incorrect bare-title-only assertion; the one-line attribute-compatible fix passes all 16 helpers without changing assets, dependencies, images or the other security assertions.

## Summary and gaps

- **Execution start:** 2026-12-21T12:29:20-06:00 (first parallel workstream launch).
- **First deployed vertical slice:** Not observed.
- **Integration completion:** `2026-12-21 13:30:49 CST` (`2026-12-21T19:30:49Z`), after local validation and documentation reconciliation.
- **Final acceptance:** Not observed.
- **Active work, external waiting, and coordination overhead:** Record observed durations at final acceptance; do not sum parallel workstream durations.
- **Current outcome:** Published application-source CI/security and image publication pass; the regional foundation is deployed. Workloads, database bootstrap, genuine user acceptance, scheduling and exported telemetry are not yet accepted. Current follow-ups require publication and new-head hosted checks.
- **Owner / next action:** Continue autonomous workload deployment, migration/seed/grant verification, genuine browser cases and scheduled effects/telemetry. Operator-scripted acceptance follows the delegated API test standard; temporary own-scope CLI preauthorization on the multitenant API needs a specifically scoped owner decision. That decision affects only the dependent scripted cases, not deployment or independent browser/database/job work. Create no users, weaken no controls and do not merge.
