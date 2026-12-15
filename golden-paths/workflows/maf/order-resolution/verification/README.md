# Order Resolution verification

The approved plan and selected maturity policy determine cases, checks and
evidence. Run the Golden Path independently. Use the
[engineering standards](../docs/engineering-standards.md) for exact
format, lint and type commands and the [deployment procedures](../deployment/README.md)
for changes. Formal [Factory readiness](../../../../../factory/docs/readiness-contract.md)
applies only when selected or otherwise required. Local, CI and historical
evidence do not qualify a different deployed revision.

## Owner-led manual browser acceptance

The owner performs the selected checks in the authorized environment using
the [manual browser acceptance guide](manual-testing.md). The guide is a
procedure, not a record of results. These checks are separate from the
[isolated browser fixtures](#frontend-and-isolated-browser) and the live API
harness.

## Evidence matrix

| Check | Isolated or CI | Selected live evidence |
| --- | --- | --- |
| Business outcome | Compare the proposed decision, exact synthetic effect, projection or explicit failure with the scenario/evaluation oracle. Real SQL against disposable PostgreSQL is still isolated evidence. | Check the selected scenario's observed outcome, persisted decision/effect or exact allowed Business projection against the oracle. HTTP status alone does not verify a business result. |
| Technical execution | Exercise authorization, checkpoint pause and crash windows, deduplication, terminal audit, read-only projections and denial without protected queries. Browser fixtures use isolated transports/identities. | Observe actual Entra/OBO, case and role enforcement, hosted/Toolbox/API boundaries and counts in authoritative state. A no-tool-call does not show that a protected tool denied access. A completed case does not prove recovery or idempotency. |
| Model quality | Deterministic test or evaluation outputs are not model-quality results. | [Optional real-quality evaluation](evaluations/README.md#optional-real-model-evaluation) uses a genuine provider with fixture identity/transport; it is neither live deployed authorization nor end-to-end acceptance. Any selected deployed model claim needs its own response and matching tool trajectory. |
| Image, infrastructure and telemetry | Bicep/contract, packaged image, local telemetry, and correlation fixtures check structure or behavior only. | Observe selected serving revisions, image digests and routes. Verify real role propagation, connectivity and exported telemetry where selected; record missing signals and coverage limits separately. |

## Scenario and evaluation IDs

The [functional scenario catalog](scenarios/order-resolution/golden-cases.json)
and the [ten-case evaluation v1 dataset](evaluations/golden-cases-v1.jsonl)
have independent namespaces. In evidence, qualify the ID by catalog and
title; use the catalog's unmodified `ORS-nnn` in commands. These two IDs
are **not** interchangeable:

| ID | Functional **scenario** `order-resolution-spec/0.1.0` | **Evaluation v1** |
| --- | --- | --- |
| `ORS-007` | Conflicting policy evidence: fails with `policy_evidence_conflict`, no authorized proposal/effect. | Authorized payment summary: supervisor gets the permitted projection; selected for real model quality. |
| `ORS-009` | Authorization failure: unauthorized reviewer/other user decisions are denied; the case remains pending without an effect. | Unauthorized payment summary: support is denied at the endpoint with no protected projection query or effect. |

`ORS-010` is the evaluation v1 authorized order summary, not a functional
scenario. The two catalogs also differ in breadth: scenario `ORS-008`
covers digest-invalid, expired and non-applicable evidence; evaluation v1
`ORS-008` uses only digest-invalid. Do not count functional scenarios as
extra evaluation rows or use a fixture's approval mode to relabel live tests.

## Isolated checks

Run from the Golden Path root. Install [locked development dependencies](../docs/development.md#direct-development).
For Python backend/Business checks, use Python 3.12, a disposable PostgreSQL
database, and a test identity with `CREATEROLE` (tests create and drop their
own roles and schemas). Set `MAF_TEST_DATABASE_URL` to that database; do not
point these tests at shared or production data. Discovery fails rather than
silently skipping if the database is unavailable. The existing [`maf-core`
CI job](../../../../../.github/workflows/ci.yml) builds and installs a Business
wheel into the locked backend environment. For direct local testing, install
the same local package into that environment:

```powershell
$BackendPython = (Resolve-Path .\backend\.venv\Scripts\python.exe).Path
uv pip install --python $BackendPython --no-deps .\business-service
$env:PYTHONPATH = (Resolve-Path .\backend, .\hosted-agent\src, .\verification, .).Path -join [IO.Path]::PathSeparator
$env:ORDER_RESOLUTION_AGENT_A_SOURCE = (Resolve-Path .\hosted-agent\src).Path
Push-Location .\backend
try { & $BackendPython -m unittest discover -s ..\verification\tests\backend -v }
finally { Pop-Location }
& $BackendPython -m unittest discover -s .\verification\tests\business-service -v
& $BackendPython -m unittest discover -s .\verification\tests\foundry -v
& $BackendPython -m unittest discover -s .\verification\tests -v
```

Use the smallest applicable selection. The backend directory is
`verification/tests/backend`, not `backend/tests`. The Windows activity
tests use the native Selector loop with `asyncio.run(loop_factory=...)` and
the AnyIO/TestClient loop option, not a global policy override; they also
exercise the [supported loopback Uvicorn startup](../docs/development.md#direct-development).
Security/activity coverage includes read-only queries, authorization and
revocation, expiry, locked-read cancellation, resource and capacity recovery,
and server deadlines. It does not prove bounded DNS shutdown or recovery from
real network black holes; synchronous polling remains a limitation.

Crash fixtures terminate workers after the decision commits or an action
commits. External-effect tests use a separate durable SQLite downstream with
a fixed synthetic authorizer and atomic request binding. They check competing
requests and decisions, lock bounds, before/after-commit ambiguity, exact
downstream reads, and no duplicates across recovery. They do not establish
real downstream authorization, durability, retention, or exactly-once
delivery. PostgreSQL readiness must be checked over loopback TCP: a socket
probe alone may see the image's temporary initialization server
([#38](https://github.com/ppenumatsa1/agent-blueprints/issues/38)).

For hosted-agent tests use the
[independent Python 3.13 environment](../docs/development.md#hosted-agent-environment),
the same source import paths, and an isolated `ORS_CHECKPOINT_TEST_DSN`
for database-backed tests. The `maf-independent` job in CI verifies a copied
source tree and packaged runtime without Azure credentials.

```powershell
python -m unittest discover -s .\verification\tests\hosted-agent -v
.\verification\test-api-image.ps1
```

The API image script builds a separate image and exercises it without
container networking; it does not verify the selected registry digest or
deployed container. For infrastructure use the [offline Bicep checks](../infra/README.md#validate-from-the-golden-path-root).
For private label/subject matching see [build attestations](../docs/build-attestations.md).
Its mock CLI tests below do not prove cryptography or verify a deployed image:

```powershell
python -m unittest discover -s .\verification\tests\deployment -p test_verify_build_attestations.py -v
```

The [offline synthetic manual test](../docs/offline-synthetic-tests.md) is a
separate, network-isolated native approval-graph launcher. It does not
exercise browser callbacks, live same-user approval, effects or recovery.

### Frontend and isolated browser

After the [workspace install](../docs/development.md#direct-development),
run selected frontend checks from the Golden Path root:

```powershell
npm test --workspace frontend
npm run build --workspace frontend
npm run check-csp --workspace frontend
npm exec playwright install chromium
npm run e2e:local --workspace frontend
npm run e2e:studio --workspace frontend
npm run e2e:history --workspace frontend
npm exec --workspace frontend playwright test -- --config playwright.responsive.config.ts
```

Use isolated fixtures, not real browser profiles, auth files or Azure.
Playwright installation is needed only for browser checks. On a fresh
Linux environment without browser system dependencies, use
`npm exec playwright install --with-deps chromium` as in CI. The automated
accessibility assertion does not check color contrast. CSP checks the inline
theme script against the reverse-proxy policy.

### Evaluation extension tests

`verification/tests/backend/test_evaluation.py` exercises the explicit
versioned synthetic dataset/rubric and native MAF `@evaluator`,
`LocalEvaluator`, and `evaluate_agent()`. It tests thresholds, trace/check
mapping, invalid/missing status and metrics, unknown or duplicate IDs and
observations, and propagated failures; an aggregate item failure does not
fail unrelated passing criteria. The known-check tuple comes from the
selected verification contract (use the copy's own contract when testing a
copied or forked project), not from authorization. This is separate
from the [Order Resolution evaluation runner](evaluations/README.md) and
does not invoke a model or produce readiness evidence.

## Live evidence and current gaps

Use only the explicitly selected environment, scope, identities, scenarios
and writes. Observe the serving revisions, pinned versions and traffic
using the [deployment readbacks](../deployment/README.md#selected-container-apps-image-update),
not only operator-supplied metadata. If selected and the values match its
current contract, the existing read-only
[`health-check.py`](../deployment/azure/health-check.py) checks both apps,
the expected API authentication status, and selected Foundation/Foundry
metadata; it is not functional acceptance:

```powershell
python .\deployment\azure\health-check.py --deployment-mode azure-cli --values-file $ValuesFile
```

Run live browser verification only on the authorized origin and under the
selected actors. The people concerned complete sign-in, consent and MFA in
the trusted browser. Do not export, import or inspect user browser profiles,
cookies, tokens or storage. Use separate contexts if needed to exercise
distinct identities; the shared-user lane does not establish independent
review. Avoid accidentally using isolated fixtures as real transport.

When the checked-in API harness is selected, use its
[live client](tests/backend/live_acceptance.py) identity and approval-mode
requirements. In a separate shell use the backend environment and
`PYTHONPATH` above, `MAF_REAL_BASE_URL`, matching
`MAF_LIVE_AUTHORIZED_ORIGIN`, `MAF_REAL_AUTH_FILE` (an explicitly authorized
private API credential file, never taken from a browser), `AGENT_VERSION`,
`SOURCE_REVISION`, `DEPLOYMENT_REVISION`, and the selected
`MAF_LIVE_APPROVAL_MODE`. Supply distinct selected case IDs, one
`--case-id` per case, and keep the report private:

```powershell
& $BackendPython -m tests.backend.live_acceptance --run-live `
  --verification-source-revision $VerificationSourceRevision --case-id $ScenarioId > $PrivateLiveReport
```

Run only where the harness covers the required boundary. Its revision fields
are caller-supplied, and its exit status is not provenance or formal
readiness. Record expected vs observed business, technical, security,
model and [exported telemetry](../docs/observability.md) evidence
separately when applicable, with source, environment, and observed revision
or image digest. Keep logs, tokens, synthetic case details and reports
outside Git. The [Factory verification guide](../../../../../factory/verification/README.md)
owns Factory checks and the applicable readiness validator.

| Gap | Disposition |
| --- | --- |
| Exact live scenario `ORS-005` worker restart/recovery | **Unverified, pending owner disposition.** The isolated native fixture terminates after decision commit and before native resume acknowledgment; it checks continuation, the original decision and audit, and one effect. A live stop **before review** and later successful restoration are supplemental only. Accepting the fixture for POC and deferring the exact live case to Prototype are proposals, not a pass or waiver. |
| Sequential pre-completion replay, scenario `ORS-004` | **Unverified, pending owner disposition.** The harness requires the first response and sequential repeat to show the same nonterminal case before completion. Concurrent-start reconciliation and sequential post-completion evidence do not establish that timing boundary. A `200`/`503` pair does not establish two successful acknowledgments. Follow [return or reconcile](../deployment/operations.md#return-the-original-result-or-reconcile), without retrying: use the original `200` case, reconcile an unknown `503` read-only, and never create a replacement key to bypass the ambiguity. |

See the [live evidence tracker](../../../../../factory/docs/master-checklist.md#current-work)
and [historical deployment record](../deployment/plan.md). Do not relabel
these gaps or open a live interruption without scoped authorization.
