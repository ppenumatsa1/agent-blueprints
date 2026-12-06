# POC 1 deployment history

This is the historical plan and evidence snapshot recorded before the
procedural consolidation. Statements below about the "current" task,
candidate, authorization, procedures, or results describe that snapshot
only; they do not select or authorize present operations. Use the
[active plan](deployment-plan.md) and its referenced procedures instead.
The [original committed snapshot](https://github.com/ppenumatsa1/agent-blueprints/blob/f5d6be6cc37930169388d401f2a309b4bd65730f/.azure/deployment-plan.md)
also preserves this record. Private journals and artifacts remain outside Git.

---

# Archived deployment execution plan

This is the living plan for an authorized task, not a standing authorization or
an execution log. Select only the operations and checks needed for the task,
its dependencies, and applicable mandatory gates. The foundation documentation
work authorizes no Azure operation and establishes no deployment status.

## Current task: POC 1 resumption after frontend-only rollout

**Status: revised POC 1 synthetic execution scope approved on 2026-12-06;
preflight blocked. No live cases submitted.** The selected milestone is the
minimum functional MAF Python Order Resolution POC 1
on the explicitly authorized isolated-synthetic-development `app_users`
policy. PR #62 is open and remains draft at
`19b336ca6ad3f129010496e37de482583d1134dd`. Existing approvals apply only to
their recorded target, operations, conditions and limits. The user authorized
the selected synthetic cases on the existing deployment with both tool flags
unchanged and "No summary requested"; no deployment, configuration,
permission change or POC 2 work is authorized. This approval does not waive
mandatory preflight, security, actor admission, or evidence requirements.
Keep target bindings and private evidence outside Git.

### Last verified checkpoint

Read-only reconciliation on 2026-12-06 at approximately 15:15 CST found:

| Boundary | Observation |
| --- | --- |
| PR and gates | The PR head above matches passing exact-head [readiness run 47671642582](https://github.com/ppenumatsa1/agent-blueprints/actions/runs/47671642582) and [security run 47671642496](https://github.com/ppenumatsa1/agent-blueprints/actions/runs/47671642496). All required security-gate jobs succeeded; findings below remain open. |
| Web | The active, healthy revision receives 100% of traffic and uses `sha256:8d0b7de2e02ad4c26fa83ca6e1c2aac791243c64cccd4843e57cf6b82b95134e`. Its current ready revision matches the terminal verified rollout journal. |
| API | The active, healthy revision receives 100% of traffic and uses `sha256:aadafe976722435b0c590863774dfbef85337f0e9b0957ba67d87a10a3d3430d`. Its configuration reports source and deployment revision `cb2bb16d2ea40af339a3865b417a1ac4a3048345`; that is not independent build proof. |
| Hosted agent | An earlier read observed one `FixedRatio` route sending 100% to active version `19`, configured with `sha256:046ca613ad7f9c2ec5441de1e884b2c4fdcc9d1eecba013aa92882895dcf0598` and the required `/api/internal/hosted/v1` callback. Its reported source/deployment revision matched the API; the image build and current route remain independently unverified. |
| Database | The configured PostgreSQL server reports `Ready`. The earlier read-only inspection found base `0002` and profile `0007` through `0012` already present; schema state was not re-queried in this reconciliation. No POC 1 migration was indicated. |
| Policy and flags | The API reports `app_users`, `ORDER_RESOLUTION_POC_SELF_DECISION=false`, and both `ORDER_RESOLUTION_TOOL_MCP_ENABLED` and `ORDER_RESOLUTION_HOSTED_TOOLS_ENABLED` set to `true`. The general default remains `assigned_reviewer`. |

Both Container App revisions were scaled to zero at the observation time;
the revision health and routing observations are not an authenticated
functional test. Comparing the reported API/hosted source with the PR head
found no tracked changes in the relevant backend, hosted-agent or generator
paths. This does not prove the generated build contexts, resolved dependencies,
base-image digests or runtime compatibility. Do not rebuild or redeploy an
unchanged component merely to repeat completed work.

The frontend rollout is complete: the candidate web image was built using
the approved npm proxy, the registry digest was verified, and private
before/after snapshots recorded preservation of both apps' identities,
secrets or references, configuration and unrelated settings. No API,
hosted-agent, route, tool-flag or permission change was made in that rollout.
The first web patch was rejected with HTTP 415 and reconciled unchanged before
the journaled JSON retry succeeded. The private snapshot taken before the
new revision became ready still showed the earlier ready revision; the final
journal and current ready revision agree. A historical isolated signed-out
UI smoke and the documented health response `204` passed; neither proves an
authenticated POC case.

Native Windows Copilot CLI Browser Use with Edge and VS Code's separate
integrated-browser Chat tools each passed an isolated loopback interaction.
These checks do not establish access to the POC or to the eventual test
actor's dedicated Edge profile.

### Historical first-order review of the proposed API update

The API update described below is **not part of the revised approved scope**.
The following are historical source-based expectations and read-only
observations, not results of a post-change live test. The proposed operation
would change the two **API** environment variables only; it would not change the
hosted agent's independently configured flag or graph.

1. **Workflow and tools.** With
   `ORDER_RESOLUTION_TOOL_MCP_ENABLED=false`, the API does not mount
   `/api/order-tools` or start and validate its MCP service. With
   `ORDER_RESOLUTION_HOSTED_TOOLS_ENABLED=false`, API-hosted tool grants and
   authority, receipt and observation endpoints are unavailable. A request
   with `summary_intent` is rejected with HTTP 503 before case creation;
   requests without that field are expected to follow the ordinary workflow,
   subject to the existing authorization and runtime dependencies. The
   frontend still offers order and payment summaries as well as "No summary
   requested"; the API-only change does not hide those options. Use no
   summary for the selected POC 1 flow; user-facing behavior after the change
   remains unverified. See the [submission service](../profiles/order-resolution/overlay/backend/app/order_resolution/service.py)
   and [request composer](../blueprints/maf/workflow/frontend/src/components/request-composer.tsx).

   **Dependency and risk:** hosted version 19 independently had its
   `ORDER_RESOLUTION_HOSTED_TOOLS_ENABLED` flag enabled. Its tool stage remains
   in the graph and normally returns `no_call` without a summary intent.
   Existing tool-backed work may still need the disabled API endpoints and
   could fail or need reconciliation. The local checkpoint compatibility
   tests do not establish live recovery. **Recovery:** preserve
   PostgreSQL-owned business state and host-owned checkpoints separately;
   assess known affected in-flight work before changing the flags and
   reconcile any uncertain effect before retrying. Do not fabricate
   checkpoints, erase sessions, replay ambiguous effects or assume that
   switching revisions restores workflow state. Restoring flags is a
   separately authorized operation, not an automatic fallback.

2. **API revision and availability.** A template environment update creates a
   new immutable Container Apps revision. The API was observed in
   single-revision mode with 100% ingress traffic. The platform normally
   keeps the old revision serving until the new revision passes provisioning,
   scaling and readiness checks; a failed deployment leaves traffic on the
   old revision. This does not prove cold-start latency, in-flight request
   continuity, or application-level availability, especially since the
   observed revisions had scaled to zero. No database migration or hosted
   route change is indicated by the flag update.

   **Dependency and risk:** confirm current revision mode and capture the
   exact prior revision and configuration privately; preserve identity,
   secrets, network and unrelated configuration, and verify the resulting
   revision and settings. Existing state may be affected by interrupted work
   or the tool dependency described above. **Recovery:** use one journaled
   writer and reconcile ambiguous writes before retrying; stop on unexpected
   changes. A return to a prior revision or flag restoration requires
   separate applicable authorization and compatibility assessment. The
   repository's image-only rollback does not restore API environment,
   hosted route or database state and is not a full rollback.

3. **Positive and negative test identities.** Existing identities and
   permissions have **not** been shown sufficient for all mandatory selected
   tests. A positive browser actor needs server-side `Workflow.User`
   admission and effective delegated `workflow.read`, `workflow.write` and
   `workflow.approve` scopes. SPA preauthorization and the CLI principal do
   not prove these for the chosen browser identity. Required negative
   evidence covers an unadmitted actor, missing or invalid scopes, and an
   `app_users` actor attempting a non-shared case, with no protected effect.
   The availability of suitable existing identities and safe methods for
   each is unverified.

   **Dependency and blocker:** the existing live acceptance driver additionally
   expects an `Acceptance.Operator` identity with `workflow.read` even in
   `app_users` mode. At the original review its availability was unknown; a
   later private identity checkpoint reports those claims in an existing CLI
   token and read-only endpoint guard observations, not access to an actual
   case snapshot. Its credential-bearing auth file is not a reason to extract
   browser tokens.
   The driver also requires one supplied `source_revision` and
   `deployment_revision` to match; it does not independently verify each
   component. The API/hosted components report `cb2bb16` while the web
   publication journal records `19b336c`. Record actual per-component
   provenance and establish a supported evidence path rather than inventing
   parity or weakening the driver.
   **Recovery:** verify existing actor admission, consent, denial identities
   and the authorized test method; stop affected tests if unavailable.
   Identity, consent or permission changes require separate scoped
   authorization. The actor verification is also a condition of the
   previously recorded flag-change authorization, whereas other live-test
   prerequisites do not automatically block the deployment write.

4. **ORS-005 recovery scenario.** The minimum POC 1 outcome does not
   universally require ORS-005. The current `app_users` runner reports it
   blocked because native hosted interruption and continuation are not
   implemented in that runner. **Dependency:** ORS-005 is mandatory if the
   approved scenario, applicable gate or a claimed full recovery evaluation
   includes it. Otherwise track it as a separate blocked recovery gap, not
   a passed check or an invented rollout gate. **Recovery:** use a separately
   authorized supported interruption/continuation method and record its
   evidence when that scenario is selected; do not infer live recovery from
   local checkpoints or fixtures. See the [live acceptance driver](../profiles/order-resolution/overlay/backend/tests/live_acceptance.py).

5. **Security dispositions.** The recorded owner disposition permits
   high/medium findings to be tracked for this isolated synthetic development
   POC, so the identified Zod and noncritical CodeQL findings are not
   automatically blockers on severity alone. The logs reported passing
   exact-head jobs and no critical or unclassified findings or head secrets,
   but the underlying required artifacts had not been re-read at that review
   point; see the subsequent results below. **Dependency and blocker:** before
   a write, retain and review current exact-head evidence and dispositions;
   fail closed for critical or unclassified findings, verified secrets, failed
   security-critical checks, or missing, stale, failed or unavailable required
   evidence. Historical telemetry privacy failures and current unknowns
   (#66), and Azure Policy findings (#65), remain open; a deferral is not a
   pass or permission to ignore an immediate uncontrolled risk.
   **Recovery:** stop the affected operation, obtain or restore valid evidence
   or remediate the hard-stop issue, and reassess under the existing gate.
   CSP verification, Zod follow-up and non-blocking findings remain tracked;
   production readiness is not implied.

### Exact resumption point and remaining operations

1. **Preflight the approved scope.** Refresh the exact
   PR head, CI/security results, authorized target, app policy, component
   state and applicable permissions. Resolve the component-reuse evidence
   gaps below before affected live operations. Verify the selected actor's
   admission and effective scopes before authenticated cases. Reuse the
   completed frontend deployment and private rollout journal; do not republish
   the web image.
2. **Leave both tool flags unchanged.** Use "No summary requested" for the
   selected cases and verify no summary intent is submitted. The enabled tool
   endpoints remain exposed and subject to applicable security controls; a
   no-call is not evidence of tool authorization or a waiver. The previous
   plan's proposed flag change is superseded for this execution.
3. **Prepare authenticated testing.** Establish the required shared-mode
   denial evidence using existing authorized identities. If an identity,
   consent, admission or required denial check is unavailable, stop the
   affected submissions; do not create identities or grant permissions.
4. **Run separately authorized synthetic cases** only after their prerequisites:
   ORS-001 automatic completion; ORS-002 same-user approval; ORS-003 same-user
   rejection; ORS-004 replay; ORS-006 and ORS-007; and every ORS-008
   invalid-evidence variants. Capture the decision audit, business outcome,
   single synthetic effect and authorized replay as applicable. Record
   functional, security, evaluation and telemetry outcomes separately.

### Current execution results — 2026-12-06

Registry metadata below was observed by approximately 15:56 CST.

| Check | Result and boundary |
| --- | --- |
| Approved scope | **Passed:** existing deployment, both flags unchanged, no summary, synthetic POC 1 cases only. No configuration, permission or infrastructure changes are authorized. |
| PR and CI | **Passed:** PR #62 remains draft at `19b336ca6ad3f129010496e37de482583d1134dd`; readiness run `47671642582` and security run `47671642496`, including their listed jobs, succeeded for that head. |
| Security reports | **Passed for recorded scan hard stops:** exact-head SARIF, OSV and redacted Gitleaks reports were downloaded to restricted private storage, matched GitHub artifact digests and reviewed. Python and Actions SARIF had no findings; JavaScript SARIF had two `js/bad-tag-filter` results. OSV had two instances of `GHSA-mrhx-c7xc-m3w5` for Zod, in source and generated frontend lockfiles; Gitleaks had zero findings. Existing noncritical dispositions, owners and #65/#66 remain open. This does not establish live privacy or full deployed security. |
| Web provenance | **Supporting evidence:** the private publication journal records source `19b336c` and a push digest verified against the registry. A publisher journal alone is not independent proof of source-to-image provenance. |
| API provenance | **Blocked:** configuration and the previously authorized rollout journal report source `cb2bb16`. A fresh scoped resource projection and registry manifest lookup match the API digest above; the journal itself does not contain that digest. The registry reported zero OCI referrers for that digest. None of these observations independently binds the source and build inputs to the image. |
| Hosted provenance | **Blocked:** the digest recorded for version `19` was found in the authorized registry, with zero OCI referrers. The earlier version/route observation was not refreshed in this investigation; configured image metadata is not a running-image measurement. Independent source-to-image provenance remains unverified. |
| Build records and compatibility | **Unverified:** a bounded query returned 42 successful registry task runs; none listed either digest as an output. Other build records or non-OCI attestations may exist. The tracked source comparison and frontend-only code diff support reuse, but original generated contexts, resolved dependencies, base images, build configuration, deployed interface/runtime compatibility and applicable image security evidence are not established. |
| Runtime mode | **Passed as configuration observation:** API is in `app_users` mode, legacy self-decision is false and both tool flags remain true; web and API report running with 100% single-revision traffic. No authenticated functional outcome is implied. |
| Actor and shared-mode denials | **Partially observed/unverified:** a separate private identity checkpoint reports existing directory assignments and an unadmitted-actor candidate, but the browser actor's sign-in, admission and effective scopes, and suitable restricted-scope and non-shared-case denial setups remain unverified. SPA preauthorization and the CLI identity do not prove browser admission. |
| Acceptance evidence reader | **Partially observed/unverified:** the private checkpoint reports an existing CLI operator token with the required role and read scope, plus expected invalid-revision and nonexistent-case responses. No actual case snapshot or independent effect oracle has been verified. |
| Cases and evidence | **Blocked/not run:** ORS-001 through ORS-004, ORS-006, ORS-007 and the ORS-008 variants; authorization, audit, effect counts, evaluation and current telemetry are unverified. ORS-005 remains a separate blocked recovery gap unless selected by an applicable requirement; ORS-009's distinct-reviewer oracle is not satisfied by shared-mode denial alone. |

The clarified [POC procedure](../.github/skills/azure-poc-deploy/SKILL.md#execute)
requires the candidate to match PR head and exact-head CI/security; new builds
use that candidate. An unchanged component may instead retain its own build
revision only with independently verified source-to-image and deployed
identity evidence, relevant build-input and interface/runtime comparison, and
applicable security evidence. A reported revision, source diff, registry
digest or CI result alone is insufficient. Stricter applicable
single-revision and independent-provenance gates remain unchanged.

To unblock reuse, recover trustworthy original build records or attestations
that bind each exact source and its build inputs to the corresponding digest,
independently verify them and the current deployed revision or hosted
version/route, and assess compatibility and applicable security evidence.
Alternatively, a future verified candidate rebuild and rollout requires
separate scoped authorization and all applicable gates; it is not authorized
here. No OCI referrers or matching retained task runs is not proof that no
other evidence exists. Stop affected live submissions while required evidence
is missing; also confirm the designated test profile, actor and required
denial interfaces before later live cases.

The skill clarification and this plan are uncommitted working-tree changes;
the passing runs above cover PR head `19b336c`, not those edits. If a later
commit changes the candidate, require fresh exact-head CI and security results.
This investigation authorizes no deployment or live case.

### Deployment prerequisites and identities

- Before any subsequent write, reconfirm the existing authorized target,
  isolated status, candidate SHA, exact-head CI and the
  [security gate](../docs/azure-foundry/application-security.md#github-and-application-security-gate).
  Retain and review the exact-head SARIF, OSV and redacted Gitleaks reports and
  their finding dispositions. Missing, stale, failed, unclassified or other
  hard-stop evidence is not a pass. The exact-head security reports were
  retained and reviewed during preflight; recheck candidate binding and
  freshness before later operations. Their GitHub artifact expiry was listed
  as 2026-12-13.
- The [mode-selection gate](../.github/skills/azure-poc-deploy/SKILL.md#mode-selection-and-separately-authorized-phases)
  requires the approved `app_users` policy and existing application-level
  delegated-scope authorization before rollout writes. The earlier inspection
  found SPA preauthorization for the three scopes; reconfirm as required.
  This does not establish a particular browser actor's admission or consent.
- No API update or deployment write is in the revised scope. Confirm existing
  health, route, flags and component provenance without modifying them. Preserve
  the private rollout snapshots; do not repeat or imply a new preservation
  comparison for a write that is not performed.
- The API managed identity remains the runtime database/Foundry identity.
  The existing schema-owner identity is separate and is not needed unless
  current inspection proves a separately authorized migration is necessary.
  Do not repeat migrations `0010`-`0012` or any other already-applied
  migration. No Entra, consent, RBAC, firewall, network, infrastructure,
  database, hosted-agent or route change is included in the current scope.
  Do not use the broader provisioning/deployment or migration
  scripts; retain the fixed-route journaled publisher for any separately
  authorized hosted publication.

### Authenticated live-testing prerequisites

- Use the user's actual browser identity in a user-designated dedicated Edge
  test profile through the verified native Windows Browser Use path. The user
  completes sign-in, MFA and sensitive prompts. The VS Code integrated-browser
  result is a separate local check, not proof of access to that Edge profile.
  Never copy or inspect profiles, passwords, cookies, tokens or browser
  storage; do not assume the browser actor is the Azure CLI principal.
- Verify server-side `Workflow.User` admission and effective delegated read,
  write and approve scopes. SPA preauthorization alone is insufficient. The
  shared-mode branch permits an admitted, scope-validated actor to submit and
  decide their own shared case; it does not authorize non-shared cases or
  alter strict-mode distinct-reviewer requirements.
- Before shared-mode submissions, establish the applicable negative checks
  for an unadmitted user, missing or invalid scopes, and an `app_users` user
  attempting a non-shared case. Use existing authorized test identities and
  synthetic data only. Earlier anonymous and invalid-token `401` responses
  do not prove these checks.
- These live actor and denial checks did not block the completed frontend-only
  update; they remain applicable to the authorized shared-mode live tests.

### Acceptance, findings and remaining gaps

- Bind each observed result to the exact source, environment, applicable
  deployment revision and immutable digest. Record each scenario, denial,
  evaluation and telemetry check as `passed`, `failed`, `blocked` or
  `unverified`; a fixture, signed-out smoke or green CI is not live or
  production readiness. Use the authorized telemetry reader separately,
  display each KQL query before running it, and record privacy and
  browser-to-API-to-Foundry correlation only where actually observed.
- Exact-head security logs report zero critical or unclassified findings,
  two noncritical JavaScript `js/bad-tag-filter` results, two high OSV entries
  for the existing Zod advisory in source/generated lockfiles, and zero
  Gitleaks head findings. The assistant owns follow-up for the CSP verifier
  limitation and Zod exposure review/tested upgrade. The owner's recorded
  synthetic-development disposition permits high/medium findings to be
  tracked later, but does not waive critical or security-critical checks.
- Issue #65 remains open for nine historical Azure Policy audit entries,
  including PostgreSQL findings that conflict with a later configuration
  observation. Issue #66 remains open for SDK telemetry privacy: historical
  synthetic URL/log checks failed, while current-revision telemetry and
  privacy are unverified. Preserve their recorded development-scope
  dispositions without relabeling failures or unknowns as passes.
- The selected actor's admission and effective scopes, live denial checks,
  authenticated scenarios, evaluation and current telemetry remain
  unverified. ORS-005 is blocked if selected because its interruption and
  continuation runner is unavailable; it is not automatically a deployment
  gate. ORS-009's distinct-reviewer oracle is not replaced by a single
  shared-mode denial result. Do not use real business data or infer
  production readiness.

The protected Windows migration handoff references the original WSL session,
rollout journals, snapshots and historical approvals. Preserve that archive
and recheck current evidence where a preflight requires it; do not put its
contents or tenant-specific bindings in Git.

## Task and authorization

For the task, record:

- Objective, non-goals, selected maturity profile and milestone when applicable,
  scenario when applicable, and acceptance criteria.
- Target environment, affected components and dependencies, exact source
  revision, intended operations, and any existing authorization with its target
  and limits. Keep tenant-specific values and private evidence outside Git.
- Scope category, applicable procedures and checks, genuinely inapplicable
  checks with reasons, evidence locations, and the responsible verifier.

Confirm each intended operation is covered by applicable authorization.
Continue to use an existing approval while its recorded target, operations,
conditions, and limits cover the task; do not request it again unnecessarily.
Request additional or amended authorization only when an operation is not
covered or a required condition is not met. A required gate does not itself
authorize an operation. Resource creation, deployment, migration, identity or
role changes, and live submissions must be covered by applicable authorization;
an existing approval may cover them within its recorded scope and conditions.

## Select the scope

| Scope | Selection and dependencies |
| --- | --- |
| Infrastructure only | Validate the authorized infrastructure change and its impact; use the applicable infrastructure procedure and provider checks. Do not deploy application components unless separately authorized and required. |
| Application only | Build and update the authorized application components; assess schema, configuration, identity, routing, and integration dependencies. Migrate only when required and separately authorized. Do not provision infrastructure by default. |
| Component specific | Change only the selected component and any authorized dependencies. Check affected interfaces and evidence; an unchanged component need not be redeployed merely because it exists. |
| Full deployment | Include all components and operations required for the selected target, subject to their individual authorizations and dependencies. |

Use the execution procedure and runbook applicable to the selected components
and target. Follow their documented dependencies and constraints; this plan
does not select a provider-specific deployment tool or grant permission to use
one.

## Execution and validation

1. **Preflight:** verify the authorized target, exact-head CI and applicable
   security evidence, required permissions, component compatibility, and
   existing state. A missing, stale, failed, or unverified required result is
   not a pass. Review applicable findings and stop at existing hard gates.
2. **Prepare:** run scope-appropriate local checks; plan required migrations,
   provenance, routing, verification, and recovery. Confirm authorization
   covers each intended operation before executing it.
3. **Execute:** use one coordinated writer for authorized mutations. Preserve
   existing identities, secrets, networking, unrelated settings, and
   applicable security controls. Do not change an unchanged component unless
   the task or a dependency makes it necessary.
4. **Verify:** exercise the selected interface and workflow, including
   applicable positive and negative authorization, approval, effect safety,
   privacy, and telemetry checks. Distinguish tests, evaluations, security,
   and live observations. Apply all mandatory CI, security, and release gates;
   the active plan cannot waive them.
5. **Record and recover:** bind results to the source revision, environment,
   deployment revision, and image digest when applicable. Record `passed`,
   `failed`, `blocked`, or `unverified` and relevant owners and next actions.
   Stop and reconcile ambiguous writes before retrying; use only authorized
   recovery actions. Do not present local fixtures or earlier-head evidence as
   current live validation.

Follow [engineering standards](../docs/engineering-standards.md), the
[readiness contract](../docs/readiness-contract.md), and security requirements
applicable to the selected task. The descriptive maturity catalog is not an
automated readiness gate.

## History and open evidence

The [historical deployment plan at `cb2bb16`](https://github.com/ppenumatsa1/agent-blueprints/blob/cb2bb16d2ea40af339a3865b417a1ac4a3048345/.azure/deployment-plan.md)
preserves prior scopes, approvals, failures, validation records, and execution
evidence. It is an immutable record, not proof of the current target's state,
current-head CI, or new authorization.

Check the current status and disposition of any open findings relevant to the
task. Preserve existing hard gates and scoped exceptions; do not relabel a
failed or unverified check as passed.
