# Engineering Lessons Log

This informational log extracts reusable lessons for workflows, harnesses, and
applications, including MAF and LangGraph. The
[Issues, Fixes, and Changes log](issues-fixes-changes.md) and linked workstream
records retain implementation details and original evidence.

Validation is limited to the cited revision, environment, and observation. A
promotion candidate is a suggestion, not a change to policy or procedure. Promote
only after validation at the intended scope and owner review. This log does not
authorize work, instruct agents, add gates, or supersede the
[contributor workflow](../../AGENTS.md), selected maturity policy, or applicable
contracts.

## 2026-12-20 — Authorize a valid decision before persisting its intent

**Source:** LangGraph [role-denial regression](issues-fixes-changes.md#2026-12-20---langgraph-ors-009-role-denial-regression)
at `655a2cd` and the [acceptance table](../../golden-paths/workflows/langgraph/order-resolution/docs/parity-matrix.md#acceptance-tracker).

- **Problem:** An earlier live Alice attempt left a pending case and an
  approved intent after an unknown resume. `invalid_arguments` was not a
  verified authorization denial and did not identify the failing boundary.
- **Resolution:** The shared-user API now checks `Order.Supervisor` for an
  approved decision within the existing binding transaction, after valid
  pending-handle checks and before intent insertion or remote dispatch.
  Existing identities, scopes, reviewer rules and MAF behavior are unchanged.
- **Validation:** The isolated regression verifies 403, one `decision_denied`
  audit, zero intent/decision/effect and subsequent Bob binding of the same
  case. The original live operation was not replayed; its exact argument
  error remains unresolved. Release and a separately authorized fresh
  denial check are still required for live ORS-009 acceptance.
- **Promotion candidate:** Authorization-boundary guidance — distinguish
  role denial from expiry, missing scope and transport validation. This
  source-only correction is not a tenant-wide policy or an added POC gate.

## 2026-12-20 — Isolate discovery at the Toolbox endpoint

**Source:** [LangGraph acceptance tracker](../../golden-paths/workflows/langgraph/order-resolution/docs/parity-matrix.md#acceptance-tracker).

- **Problem:** A per-source tool allowlist does not isolate the endpoint-wide
  `tools/list` that native result validation can perform after a successful call.
- **Resolution:** Pin a purpose-specific immutable endpoint and keep native
  validation enabled. Preserve existing grants; record a Toolbox consent
  denial separately from an authorization decision made by the Business API.
- **Evidence boundary:** Keep isolated native checkpoint recovery evidence
  separate from the exact deployed interruption window. The latter is deferred
  to Prototype for this POC; the tracker records the evidence without adding gates.

## 2026-12-17 — Separate configuration, inspector and runtime evidence

**Source:** LangGraph Order Resolution [operational evidence](issues-fixes-changes.md#december-17-langgraph-operational-evidence).

- **Problem:** A successful inspector connection and secure server settings
  could be mistaken for proof of the hosted runtime's actual TLS session.
- **Resolution:** Record the identity mapping, effective grants, inspector
  transport and runtime-session observation separately. Reconcile business
  effects with read-only authoritative records rather than replaying decisions.
- **Validation:** The initial quiet sample observed no hosted connection.
  A later sample overlapping an authorized summary invocation observed the
  actual checkpoint AgentIdentity and new API writer using TLS 1.3, with
  native writes inside the hosted session. Client `verify-full` remains a
  separately read configuration, not a server-side attestation. Effective
  default `TEMPORARY` was disclosed; no persistent-schema DDL is not a claim
  that temporary-table creation is forbidden.
- **Promotion candidate:** Deployment documentation — distinguish configured
  transport from an observed runtime session without adding a new gate.

## 2026-12-17 — Distinguish application registration from persona enrollment

**Source:** LangGraph [Alice/Bob provisioning cause](issues-fixes-changes.md#december-16-langgraph-alice-and-bob-provisioning).

- **Problem:** A separately enrolled pilot worked while the two nominated
  users had role definitions but no assignments or downstream consent.
- **Resolution:** Reuse the explicit persona reconciler for each isolated
  deployment. Preview the exact app-role assignments and principal-only
  grants; never infer them from registration declarations or another app.
- **Validation:** The authorized LangGraph apply and readback added only
  four missing assignments and four missing grants. MAF was refused as a
  target; unrelated Studio grants and persona boundaries were preserved.
- **Promotion candidate:** Deployment examples — distinguish resource
  provisioning, persona enrollment, fresh sign-in and live authorization
  results without adding a separate orchestrator or tenant-wide consent.

## 2026-12-17 — Scope delegated connections by tool purpose

**Source:** LangGraph [native-summary prerequisites](issues-fixes-changes.md#december-17-native-summary-prerequisites-and-cold-start-correction).

- **Problem:** A shared connection requests its configured scopes even when
  the selected tool needs fewer. Adding a read-only user to an endpoint does
  not fix a mismatched delegated resource or consent request.
- **Resolution:** Use the existing native Toolbox with a separate order-only
  connection and server label. Preserve the payment/review source, user
  grants and workload lane; enable the native path without legacy tool
  routes or database privileges.
- **Validation:** Connection, immutable Toolbox and Blueprint scope
  readbacks passed. Subsequently authorized Bob order and payment calls
  have actual protected Business successes; Alice's outcomes remain
  separately tracked rather than inferred from those positive cases.
- **Promotion candidate:** Provisioning examples — keep app roles, principal
  consent, Blueprint inheritance, endpoint admission and tool authorization
  distinct rather than broadening one to compensate for another.

## 2026-12-17 — Verify the Graph credential's tenant explicitly

**Source:** LangGraph [tenant-bound persona provisioning](issues-fixes-changes.md#december-17-tenant-bound-persona-provisioning).

- **Problem:** `az ad` rejects `--subscription`; a subscription flag on
  `az rest` is not sufficient evidence of tenant binding for non-ARM Graph
  requests.
- **Resolution:** Obtain the Graph credential for the explicit subscription,
  verify its subscription and tenant, and keep the Graph authorization header
  in process memory. Do not switch the shared CLI default or follow redirects.
- **Validation:** Read-only live probes established the CLI behavior, and the
  existing offline fixture verified scoping and fail-closed mismatches.
  Live preview and apply of the fix were not exercised.

## 2026-12-17 — Separate tool success from the enclosing workflow result

**Source:** LangGraph [Alice protected-summary starts](issues-fixes-changes.md#december-17-alice-protected-summary-starts).

- **Problem:** A protected Business read succeeded, while its enclosing
  workflow start returned an unknown outcome. A platform error on a separate
  payment call did not establish a Business authorization denial.
- **Resolution:** Correlate actual tool and platform observations with
  authoritative workflow state. Preserve the original unknown operations;
  investigate platform errors with their private correlation evidence rather
  than replaying them or broadening access.
- **Validation:** The order read succeeded but the workflow stopped at
  `tool_stage`; a local pinned fixture demonstrated that a later failed
  tool-list request can propagate after a successful call. The live cause and
  deployed-image equivalence are unconfirmed. Payment readback found an
  incomplete start and generic tool error, not a verified denial.
- **Promotion candidate:** Troubleshooting guidance — report each boundary
  independently without treating a reproducible hypothesis as root cause.

## 2026-12-17 — Bound cold starts without replaying requests

**Source:** LangGraph [Studio deadline correction](issues-fixes-changes.md#december-17-native-summary-prerequisites-and-cold-start-correction).

- **Problem:** Scale-from-zero startup can exceed a UI read deadline even
  when the warm API and token cache work.
- **Resolution:** Reuse the existing abortable read with one bounded
  deadline, explicit retry and unchanged fail-closed write controls. Do not
  add a keepalive loop or change replica cost as an incidental fix.
- **Validation:** Anonymous latency and platform startup observations
  isolated a token-independent boundary. Old-source regressions failed;
  corrected unit and local browser checks passed. They do not prove the
  cause of each live timeout or authenticated remediation.
- **Promotion candidate:** Troubleshooting guidance — compare cold and warm
  behavior before attributing a generic timeout to identity.

## 2026-12-17 — Verify exported records, not exporter initialization

**Source:** LangGraph [bounded API export](issues-fixes-changes.md#december-17-native-summary-release-and-bounded-export).

- **Problem:** A configured exporter or successful health request does not
  establish ingestion, correct parentage, or privacy across authenticated
  workflow boundaries.
- **Resolution:** Use one scoped synthetic trace and canaries, inspect the
  actual retained fields and W3C parent, and keep logs and metrics as
  separate privacy surfaces. Preserve managed-identity ingestion and secret
  references rather than copying instrumentation credentials into records.
- **Validation:** The anonymous request had its expected parent and no
  probe-canary hits. Later authenticated records established partial real
  parent joins and a Business order-read success, but not every immediate
  parent or the executed graph/tool markers. No effect span was expected
  from the pending cases. Bounded authenticated-record and console
  scans had no credential patterns. Aggregate joins also classified the two
  stored GenAI-content records: synthetic arguments were stored, other
  inspected content fields were empty, and table protection remained
  unverified on both queried API versions. Source and pinned-exporter
  inspection did not establish the hosted process's export configuration;
  platform request spans alone cannot attest to it. Neither a content
  reference nor clean pattern counts proves that content is absent or
  universally private. A stopped session's empty logstream also cannot
  verify the application exporter, even when its configured destination
  and ingestion role are correct.
- **Promotion candidate:** Observability guidance — label the exact exercised
  boundary and disclose SDK-added fields instead of claiming universal
  export or redaction.

## 2026-12-17 — Exercise the provisioning preview itself

**Source:** LangGraph [scoped provisioning follow-up](issues-fixes-changes.md#december-17-native-summary-prerequisites-and-cold-start-correction).

- **Problem:** PowerShell property-projection shorthand was suppressed by
  inherited `-WhatIf`, making read-only identity discovery fail before a
  useful preview.
- **Resolution:** Use explicit script-block property reads and bind every
  CLI call to the verified subscription without switching a shared default.
  Keep the exact existing persona matrix and principal-only consent.
- **Validation:** Mocked preview, WhatIf, apply, partial-grant, no-op and
  wrong-target fixtures passed locally and in the existing Linux
  infrastructure job on `cf8cd4c`; no cloud credentials or writes were used.
- **Promotion candidate:** Provisioning tests — exercise preview and apply
  separately, including preservation of unrelated principals.

## 2026-12-16 — Separate deployment prerequisites from live E2E evidence

**Source:** LangGraph Order Resolution [draft #70](https://github.com/ppenumatsa1/agent-blueprints/pull/70);
[staged bootstrap record](https://github.com/ppenumatsa1/agent-blueprints/blob/9433bb3398612dbf990a3046084e6a270149fb94/factory/docs/issues-fixes-changes.md#staged-application-and-inert-hosted-bootstrap)
and [application deployment guide](https://github.com/ppenumatsa1/agent-blueprints/blob/4f177f9e6078689461483bcc8d97d5708130fbee/golden-paths/workflows/langgraph/order-resolution/deployment/applications.md).

- **Problem:** Requiring a normal authenticated E2E run before deploying the
  workflow that the run needs creates a circular dependency.
- **Root cause:** Preflight checks, prerequisites discovered during staging, and
  acceptance evidence were treated as if they had the same execution order.
- **Resolution:** Configure the independently matched, authorized
  AgentIdentity client UUID as the exact Business allowlist candidate, retain
  existing fail-closed authorization, and activate the hosted API. Observe
  live delegation and normal E2E against the resulting deployment. The
  discovery stage was optional and did not verify delegation.
- **Reusable principle:** For each check, name the operation it protects and the
  boundary it exercises. Keep actual prerequisites before that operation and
  evidence that requires the resulting deployment after it. Use existing
  read-only validators to distinguish effective startup permissions from
  unrelated upstream grants before enabling an optional feature.
- **Validation:** Staged fail-closed behavior passed source fixtures. The
  operator observed control-plane publication and routing, hosted deployment,
  and anonymous HTTP 401 responses. Later [fresh synthetic reviews](issues-fixes-changes.md#delegated-review-root-cause-summary)
  also verified live delegation and the normal approval and rejection paths.
  This does not establish full E2E acceptance. The later
  [summary inspection](issues-fixes-changes.md#december-16-langgraph-acceptance-evidence-review)
  found missing startup privileges despite an existing delegated grant; the
  feature was left off.
- **Promotion candidate:** Deployment plan — label preflight, in-stage
  discovery, and post-deployment acceptance separately.

## 2026-12-16 — Use simple routing for an isolated synthetic POC

**Source:** LangGraph Order Resolution [draft #70](https://github.com/ppenumatsa1/agent-blueprints/pull/70);
[v2 publication and routing record](https://github.com/ppenumatsa1/agent-blueprints/blob/9433bb3398612dbf990a3046084e6a270149fb94/factory/docs/issues-fixes-changes.md#hosted-publication-reserved-environment-names).

- **Problem:** Applying a production-style rollout to a scoped synthetic POC
  adds steps without proving that the normal authorized workflow runs.
- **Root cause:** Traffic routing, access control, and acceptance are different
  decisions; a routing percentage cannot substitute for the latter two.
- **Resolution:** Use the authorized stable route at 100% for the selected POC
  version and read it back. Preserve existing authorization and the prior
  version as applicable; do not add production gates to this scope.
- **Reusable principle:** Match promotion mechanics to the selected maturity,
  target, and authorization. A routing selector is not access control or
  evidence of runtime health.
- **Validation:** The operator observed active v2 at 100% on the stable route,
  with routing protocols and authorization schemes unchanged. The owner
  endorsed normal fail-closed authorization and no extra gates for this POC.
  That v2 readback did not verify route behavior outside the stable selector,
  live delegation, or final normal E2E. No production rollout claim.
- **Promotion candidate:** Deployment plan — distinguish a scoped routing
  change and readback from separately authorized runtime acceptance.

## 2026-12-16 — Track independent troubleshooting issues separately

**Source:** LangGraph Order Resolution [draft #70](https://github.com/ppenumatsa1/agent-blueprints/pull/70);
[foundation conflict](https://github.com/ppenumatsa1/agent-blueprints/blob/9433bb3398612dbf990a3046084e6a270149fb94/factory/docs/issues-fixes-changes.md#foundry-project-provisioning-conflict)
and [publication error](https://github.com/ppenumatsa1/agent-blueprints/blob/9433bb3398612dbf990a3046084e6a270149fb94/factory/docs/issues-fixes-changes.md#hosted-publication-reserved-environment-names).

- **Problem:** Provisioning, publication, and live delegated access can fail or
  remain open at the same time. One recovery can be mistaken for resolution of
  the whole deployment.
- **Root cause:** Related work shared a target but not a failure boundary or
  acceptance check. The causes of the two provider errors were suspected, not
  confirmed.
- **Resolution:** Track each operation's error, observed state, hypothesis,
  authorized recovery, and independent validation. Record a dependency only
  when it actually blocks the other work.
- **Reusable principle:** Resolve and close the boundary that was checked.
  Keep independent authorized work moving and retain unresolved items as such.
- **Validation:** Scoped foundation recovery and corrected publication were
  observed separately; the original foundation attempt remained failed. The
  proposed provider error causes remain **provisional**. Later live review
  evidence is recorded separately in the [issues log](issues-fixes-changes.md#delegated-review-root-cause-summary).
- **Promotion candidate:** Skill — separate troubleshooting entries by
  operation and define a closure observation for each.

## 2026-12-16 — Compare transport defaults, not just architecture

**Source:** LangGraph Order Resolution [draft #70](https://github.com/ppenumatsa1/agent-blueprints/pull/70);
[delegated review investigation](issues-fixes-changes.md#delegated-review-root-cause-summary).

- **Problem:** Matching architecture and successful token acquisition did not
  establish that a replacement client could reach the same downstream service.
- **Root cause:** The replacement client's environment isolation also disabled
  discovery of the runtime trust bundle. The precise historical connection
  exception was not established.
- **Resolution:** Provide the runtime trust bundle explicitly while preserving
  certificate verification and proxy isolation.
- **Reusable principle:** When swapping a wrapper for a direct SDK, compare
  effective TLS trust, proxy and timeout settings using the pinned versions.
  Use the last successful boundary and the first failing boundary to choose
  the next check, not the top-level HTTP status.
- **Validation:** Focused TLS regressions verified trust and rejection behavior.
  A fresh deployed delegated review passed the previously failing boundary.
- **Promotion candidate:** Troubleshooting skill or technical documentation —
  add transport defaults and last-good boundary to the existing diagnosis flow,
  not to deployment prerequisites.

## 2026-12-16 — Exercise prerequisite writes through the normal entry point

**Source:** LangGraph Order Resolution [draft #70](https://github.com/ppenumatsa1/agent-blueprints/pull/70);
[LangGraph approval evidence](issues-fixes-changes.md#december-16-fresh-langgraph-approval-after-the-case-binding-fix).

- **Problem:** A normal case reached review, but the verifier could not see
  the order association the application was expected to create.
- **Root cause:** The association was written only on an optional path. A
  positive fixture that created it directly did not exercise the missing write.
- **Resolution:** Create the same-tenant association with the new case in a
  single transaction. Seed the prerequisite order in the regression, not the
  association the application must write.
- **Reusable principle:** Exercise the production entry point and read back
  the exact persisted dependency before continuing. A fixture that creates
  the dependency itself cannot prove the normal workflow creates it.
- **Validation:** PostgreSQL tests covered the normal and cross-tenant paths.
  A fresh isolated live approval found one linked projection before review
  and exactly one synthetic effect afterward.
- **Promotion candidate:** Verification documentation — use the normal
  creation path in existing acceptance scenarios and assert their persisted
  prerequisites and authoritative effects.

## 2026-12-16 — Verify delivery where the evidence is consumed

**Source:** LangGraph Order Resolution [draft #70](https://github.com/ppenumatsa1/agent-blueprints/pull/70);
[acceptance evidence review](issues-fixes-changes.md#december-16-langgraph-acceptance-evidence-review).

- **Problem:** Working local instrumentation and a provisioned monitoring
  connection did not establish exported trace correlation or privacy.
- **Root cause:** Connection configuration, application export, ingestion
  and permission to query are separate boundaries.
- **Resolution:** Distinguish console phases, exporter configuration and
  results from the selected destination. A denied query cannot support a
  claim about payload content or missing spans.
- **Reusable principle:** Verify the specific invocation at its intended
  destination, including actual parentage and privacy coverage. Apply the
  same reasoning to a tool result, a durable observation and a rendered view.
- **Validation:** Source privacy fixtures passed; the live API was confirmed
  local-only and the selected Insights read returned 403. Export and live
  privacy were not verified.
- **Promotion candidate:** Verification documentation — illustrate how to
  report partial observability without adding a deployment gate.

## 2026-12-15 — Reconcile ambiguous writes against authoritative state

**Source:** MAF Order Resolution [#69](https://github.com/ppenumatsa1/agent-blueprints/pull/69);
[concurrent submission reconciliation](issues-fixes-changes.md#2026-12-15---order-resolution-concurrent-submission-reconciliation);
LangGraph [isolated pilot review evidence](issues-fixes-changes.md#december-16-isolated-langgraph-pilot-review-outcomes-unknown).

- **Problem:** Overlapping submissions for the same intent produced an unknown
  outcome for one caller, creating pressure to retry.
- **Root cause:** A write had started before its acknowledgment was available;
  the response could not establish whether an effect had occurred.
- **Resolution:** Reconcile the original intent against authoritative state
  instead of resending it. Compare the bound request, start, effect, and
  terminal result.
- **Reusable principle:** A timeout or ambiguous response is not evidence of
  no effect. Preserve the original operation identity and use authoritative
  observations before any safe, authorized retry. Distinguish an observed
  upstream status and its normalized response from the underlying cause. Use
  sanitized, correlated boundary signals before error normalization to
  localize the failure. Absence of effects at one inspection is point-in-time
  evidence, not proof that an effect cannot have occurred.
- **Validation:** Verified for the selected overlapping synthetic case: one
  start and one effect. Sequential pre-completion replay and the distinct
  post-decision interruption window were not established. In the separate
  LangGraph pilot, ingress HTTP 500 responses explained normalized 503s.
  A [fresh synthetic review](issues-fixes-changes.md#december-16-fresh-langgraph-pilot-toolbox-initialization-localized)
  then localized failure to MCP initialization after token acquisition, but
  cancellation did not identify an HTTP or protocol cause. A
  [follow-up trace](issues-fixes-changes.md#december-16-fresh-langgraph-v4-pilot-connection-failure-before-http)
  distinguished a connection failure without an HTTP response. A verified
  source configuration mismatch remained separate from proof of the live
  cause. No unknown review was replayed.
- **Promotion candidate:** Engineering standards — illustrative evidence for
  existing reconciliation guidance, not a new requirement.

## 2026-12-16 — Token consent is not endpoint admission

**Source:** LangGraph Order Resolution [draft #70](https://github.com/ppenumatsa1/agent-blueprints/pull/70),
[cross-account review evidence](issues-fixes-changes.md#december-16-langgraph-cross-account-review).

- **Problem:** A second reviewer could open a pending case but could not
  approve or reject it after their roles and delegated grants were provisioned.
- **Root cause:** The service endpoint still restricted callers to the
  earlier pilot. Directory grants did not alter that endpoint policy.
- **Resolution:** Add only the intended reviewer to the existing endpoint
  allowlist, preserve the other restrictions, and repeat the workflow on
  fresh synthetic cases without replaying the rejected attempts.
- **Reusable principle:** Treat client admission, token issuance, endpoint
  admission and downstream action authorization as distinct. A working
  pilot is evidence for its own identity, not for other users.
- **Validation:** Exact endpoint policy readback and fresh cross-account
  approval and rejection with persisted application receipts.
- **Promotion candidate:** Deployment plan — name the expected principals
  at each existing authorization step; no new gate.

## 2026-12-15 — Distinguish evidence coverage from a clean result

**Source:** LangGraph Order Resolution [draft #70](https://github.com/ppenumatsa1/agent-blueprints/pull/70);
[scanner coverage and dependency findings](https://github.com/ppenumatsa1/agent-blueprints/blob/9433bb3398612dbf990a3046084e6a270149fb94/factory/docs/issues-fixes-changes.md#osv-coverage-and-dependency-findings).

- **Problem:** A scanner ran and uploaded an artifact, but its report failed
  validation; an inventory fix could be mistaken for remediation of findings.
- **Root cause:** The validator did not recognize a tracked input reported by
  the scanner. Separately, the report contained dependency findings.
- **Resolution:** Match validator coverage to actual scanner inputs, preserve
  findings checks, then verify the resolved dependencies and rerun source checks.
- **Reusable principle:** Report input coverage, findings, and runtime
  compatibility as separate claims. A parsed report does not clear findings
  and a clean scan does not prove an application starts.
- **Validation:** Replaying the captured report reached the findings check and
  still failed. A later exact-source revision passed readiness and security,
  including clean Linux installation, tests, and the image build; two medium
  findings remained in unchanged dependencies. Neither run qualifies another head.
- **Promotion candidate:** Documentation — example of separating scan coverage,
  severity disposition, and compatibility results.
