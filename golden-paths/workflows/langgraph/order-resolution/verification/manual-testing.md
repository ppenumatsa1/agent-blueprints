# LangGraph Order Resolution: manual Studio checks

Use only a specifically authorized environment, accounts, and synthetic
inputs. These scenarios are instructions, not evidence that a deployment or
integration has passed.

**Current evidence boundary:** use the
[single acceptance table](../docs/parity-matrix.md#acceptance-tracker), not
the historical pilot paragraphs below, for December 20 disposition. It
records completed v7 cross-user approval/rejection and protected-summary
observations, reconciled ORS-004 evidence, and the still-unverified live
ORS-009 denial. The current source's isolated Alice regression is not a live
test. This guide grants no new case, approval attempt or deployment permission.

1. Sign in and confirm submission policy loads. Simulate or observe a policy
   loading failure and confirm it is visible and retryable.
2. Load a synthetic case, submit once, and inspect status, history, latest
   output, and timeline. Reopen the original case by history and ID. Check
   that a proposal is not presented as a verified action.
3. In `app_users` mode, exercise an authorized same-user review and, where
   available, a cross-user review. In assigned-reviewer mode, use distinct
   authorized and unauthorized reviewers; verify the latter cannot decide.
   Record actual server behavior without treating UI visibility as authority.
4. Exercise approval, rejection, missing or invalid policy evidence, and
   unavailable or denied summary tools. Check that failures and denials are
   visible and no unverified effect is shown as applied.
5. Refresh a pending case, reopen history, and observe timeline reconnection
   when a stream is interrupted. Verify keyboard navigation and readable
   labels at desktop and narrow viewport widths.
6. Run an isolated rule check and confirm it does not create workflow history.
   Demo launchers create cases; check history before retrying an ambiguous
   launch or decision.

Record environment, source revision, time, identities by role, case IDs in
private notes, expected and actual outcomes, and pass/fail/unverified status.
Browser checks do not establish worker recovery, idempotency, external effect
deduplication, or independent human review.

## Isolated `app_users` pilot

For the authorized pilot, use the designated pilot user, not Alice or Bob,
with synthetic input. An authorized user may submit and review their own case
in `app_users` mode; record both actions and their actual results. Run this
only against the separately verified configured workflow version, not inert
bootstrap v1. A declared downstream permission is not consent: if the pilot
requires an interactive downstream prompt, the user completes it on the
trusted platform with that configured agent. Never ask them to consent on v1.

This manual same-user lane is separate from
[`live.spec.ts`](tests/frontend/e2e/live.spec.ts), which explicitly requires
distinct owner and reviewer identities and fills a reviewer object ID. Do not
reuse, relax, or report that two-user Playwright test as the pilot result.
Neither lane implies a pass until its own authorized live checks complete.

## Alice and Bob acceptance in the isolated `app_users` deployment

Use the LangGraph Studio URL provided in the handoff, not a MAF or production
bookmark. Open separate signed-in Edge profiles for Alice and Bob. Verify the
displayed account and loaded submission policy in each profile. This
deployment must report `app_users` and must not require a reviewer ID. Stop
the affected case if the app or persona is wrong; do not switch deployment
mode or change roles to make a case pass.

Use the authorized test accounts: Alice (`Workflow.User`, `Order.Support`)
and Bob (`Workflow.User`, `Order.Supervisor`), with the applicable delegated
grants. Use the [LangGraph access reconciliation](../deployment/applications.md#provision-existing-alice-and-bob-accounts)
for these two accounts, then sign in again in both profiles. A role on the
MAF app does not grant access to this app. The user completes any sign-in,
MFA, or consent prompt in the trusted browser.

For each row, load the named synthetic use case under **Start Workflow** and
select the indicated **Information to request** option. Submit once, record
the case ID privately, and open that same ID in the other profile when the
case calls for a different reviewer. Check **Latest Output**, **Approval**
and **Event Timeline**. A proposal is not an applied action.

The following is the **historical December 17 candidate snapshot**, not the
current acceptance status. That candidate had the native summary flag enabled and pinned the
split-scope Toolbox version. The user specifically authorized the four
summary submissions, stopping before any decision or refund. Bob's order
and payment reads are verified at the actual Business boundary, each from
one submission. Independent readback confirmed no decisions or effects in
either case. Each of Alice's summary cases was later submitted once; both
starts returned 503 with unknown outcomes. Her order read succeeded at Business,
but the workflow stopped before policy or proposal. Her payment platform
call failed without an established Business denial; independent readback
found an incomplete start and tool error before policy or HITL. Both Alice
cases had zero decisions, continuations or effects. Neither outcome proves a
permission error. The
[protected-summary release](../deployment/applications.md#enable-protected-summaries-without-broadening-persona-access)
and [serving artifact record](../deployment/applications.md#december-17-native-summary-candidate)
separate prerequisites, publication and acceptance. The two no-summary rows
retain their earlier live pilot evidence; they were not rerun on this
candidate. Do not resubmit either unknown Alice operation.

For summary-only verification, submit a separate fresh `ORS-002` case for
each row and stop before any approval or rejection. An allowed read should
leave the workflow awaiting review with no effect. Obtain any required
specific browser-action confirmation before submission; sign-in readiness
does not supply it. Do not replay an old pending case or broaden Alice's
consent to make the payment-denial row runnable.

| Case | Action | Expected outcome |
| --- | --- | --- |
| ORS-002, high-risk refund | Alice submits with no summary; Bob opens the same case and approves once. | Pending before review with no applied action. Bob's approval is recorded on Alice's case; exactly one verified USD 18.50 synthetic refund. |
| ORS-003, damaged item | Alice submits a fresh no-summary case; Bob opens it and rejects once. | Pending proposal for one replacement; terminal **Rejected** (scenario comparator: `escalated`), with no applied shipment or refund. |
| Order summary | Alice submits a new `ORS-002` case with **Order summary**. | Business authorizes the read of the bound synthetic order; no payment details or action before review. |
| Order summary supervisor | Bob submits a different fresh `ORS-002` case with **Order summary**. | Business authorizes the same case-bound order projection under Bob's own delegated identity; no action before review. |
| Payment summary allow | Bob submits a new `ORS-002` case with **Payment summary**. | Business authorizes the read of the bound synthetic payment; no action before review. |
| Payment summary deny | Alice requests **Payment summary** on a separately authorized fresh `ORS-002` case. | Explicit denial at the intended protected boundary, with no payment details or effect. A verified normal-flow Toolbox authorization/consent denial satisfies POC; a disabled path, generic transport failure or malformed arguments does not. Do not force a denied request through Business MCP. |

For both observed Bob cases, the exported Business successes are the read
evidence; **Pending** alone is not. Independent database readback found one
request per case, acknowledged operations, native checkpoints including
the HITL interrupt, and zero decisions, continuations or business effects.
Summary projections are deliberately validated and discarded, not rendered
in Studio.
Keep actual case identifiers and UTC windows in the private operator handoff.
Do not approve or reject these summary-only cases, including after their
review handles expire.

If a start or review has an unknown outcome, check history or reopen the
original case. Do not retry the operation or substitute a new submission for
its reconciliation. Record the observed result separately from expected
behavior and ask the coordinator to corroborate tool authorization and
authoritative effects. The hosted workflow does not render the protected
summary projection or model-generated explanation in Studio. Treat the
summary rows as not runnable when the selected path or grants are unavailable;
see the [caller-contract and evidence limits](../docs/parity-matrix.md#source-review-framework-differences-and-open-parity-items).
Two accounts used by one person show cross-account authorization, not
independent human review. UI refresh or reopening a case is not worker
interruption or exactly-once evidence.

## API-level cases with the delegated test client

Studio cannot repeat an idempotency key or choose the scopes of a request.
When selected, run these cases from a private script that calls the API as the
signed-in operator after the
[test-client authorization](../deployment/applications.md#authorize-the-azure-cli-as-the-delegated-api-test-client).
Follow the
[delegated API test authentication standard](../../../../../factory/standards/delegated-api-test-authentication.md)
for tokens, timeouts, and private evidence. Use only fresh synthetic cases and
keep keys, case IDs, tokens, and raw readbacks out of Git. These rows are
instructions, not evidence.

| Case | Action | Expected outcome |
| --- | --- | --- |
| ORS-004, basic duplicate prevention | Warm the API with a read. Submit one fresh `ORDER-LOW` case with one `Idempotency-Key`. After it completes, send the same key and payload once more. | The first call completes with one verified USD 7.90 partial refund. The replay returns HTTP 200 with the original completed case. Read-only database counts show one conversation, one start, one request and binding, one verified effect, and one terminal event, and no new row after the replay. |
| ORS-004, concurrent same key | Only when separately selected and authorized, submit two identical fresh `ORDER-LOW` requests concurrently with the same key. | Reconcile both responses against one original case and one verified USD 7.90 refund. A 503 is not a successful acknowledgment or permission to retry; one-case/one-effect database evidence is required. |
| ORS-004, changed payload | For a selected completed synthetic case, submit its same key with a changed normalized payload once. | HTTP 409 and unchanged original case/effect counts. Do not use an unresolved case. |
| ORS-009, role denial | After release of the reviewed fix and explicit fresh-test authorization, use Alice's existing support role and a pending case's current valid handle to submit exactly one otherwise-valid approval. | Explicit denial at the intended API, Foundry, Toolbox or Business boundary; one `decision_denied` audit as required by the MAF POC baseline, pending preserved and no unauthorized decision/effect. Confirm availability for Bob without submitting another decision. |
| Missing-scope denial (deferred) | Submit one fresh `ORDER-HIGH` case. Attempt a decision with a token that lacks `workflow.approve`. | HTTP 403 `Access denied.`; the case stays pending with the same status, proposal, and decision fields; one `decision_denied` audit event; no approved or rejected decision, claim, effect, or terminal event. |

The Azure CLI authorization covers all three scopes, and a request for fewer
scopes still returns all three, so it cannot produce the token the
missing-scope row needs. That check is deferred to the Prototype maturity
until a separately authorized narrower pre-authorization or a dedicated test
client exists. Do not substitute a malformed-handle denial, a role-based
denial, or another check for missing-scope evidence. For the separate POC
`ORS-009` role-boundary check, preserve Alice's existing restricted role and
approved grants. Record an API 403, `decision_denied` audit, unchanged pending
case and zero effects only if observed. Hidden Studio controls are UI evidence,
not an API decision attempt. The basic `ORS-004` row alone does not cover concurrent,
overlapping, changed-payload, or pre-completion replays.

Never resend after a 503 or a timeout, mint a replacement key, or replay an
unknown case. Reconcile through a read of the original case and read-only
database counts.
