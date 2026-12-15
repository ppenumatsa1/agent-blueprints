# Order Resolution: manual business acceptance

Use this guide to run synthetic cases in the **isolated Azure POC**. The
test coordinator provides the current application link in the private
handoff; do not use the previous POC or a production bookmark. You only
need Microsoft Edge and authorized, already signed-in profiles. You do
not need a terminal, database access, or browser developer tools.

## Sign in and choose a path

1. In Edge, select the profile icon and open the existing **Alice** profile.
   Open the POC link. Do the same in a separate **Bob** profile window. When
   prompted, use **Sign in** and select the account that belongs to that
   profile. Use the app's signed-in account display to confirm the persona
   before submitting or deciding. Switching browser tabs is not switching
   accounts.
2. Confirm **Order Resolution** opens and **Start Workflow** loads without an
   authorization error. A reviewer field should not be required. If your
   account cannot open the app, the profile is wrong, or a reviewer ID is
   required, stop and record the issue. Do not create an account, change
   permissions, or switch environments to proceed.
3. Choose the run pattern below. The owner may use their existing personal
   Edge profile for the single-user demonstration after POC app access has
   been confirmed. Keep this profile separate from Alice and Bob. If the
   owner was already signed in to the app before access was updated, sign
   out of the app and back in as the same account before starting.

| Persona | Existing POC app access | Expected behavior |
| --- | --- | --- |
| Alice | `Workflow.User` and `Order.Support`, with delegated workflow access | Can submit and open cases in this POC and read an order summary. Cannot read payment details or approve the payment-gated refund. |
| Bob | `Workflow.User` and `Order.Supervisor`, with delegated workflow and tool access | Can submit and review, approve the payment-gated refund or reject the replacement, and read both summaries. |
| Owner | Same application roles and delegated access needed for Bob's path | Can perform the single-user demonstration after access is confirmed. Azure or directory administration does not itself grant app access. |

**Single-user demonstration:** In the owner profile, submit and approve
`ORS-002`, then submit and reject a **new** `ORS-003`. Stay in the same
profile for each submit/decision pair. Run the order and payment summary
checks in two further fresh cases. This demonstrates self-review in
`app_users`, not segregation of duties.

**Multi-user authorization:** Submit fresh `ORS-002` and `ORS-003` cases as
Alice. Open each by its Case ID as Bob and review it there. Alice can
open the pending case; the **Approve** button may be visible because the
app checks the payment permission separately when a decision is submitted.
Use Bob for the approval run. Compare Alice's successful order read and
payment denial with Bob's successful reads. This demonstrates the observed
role differences, not assigned-reviewer enforcement. Prototype and
Production retain strict assigned-reviewer behavior. See [identity and
review boundaries](../docs/identity-flow.md#assigned-reviewer-and-isolated-poc).

## Browser controls and recording

For a quick demonstration in the isolated POC, open **Test Tools** and
choose **Start all demo cases** or **Start demo** for a single scenario.
These are new synthetic workflow records, not a preview. **Open demo**
opens the original case as soon as it is available, even while another demo
case is starting. Workflow history and review remain available; wait for the
batch to finish before starting another submission. You still decide whether
to approve or reject each case. If a start is not confirmed, check Workflow
history before attempting another submission for that scenario.
For independent acceptance runs use the steps below and record each Case ID.

1. To start a fresh case, choose **New Run** if a case is selected. Under
   **Start Workflow**, choose the exact **Synthetic use case** and select
   **Load use case**. Check the preview against the inputs below. Do not edit
   the preset. Set **Information to request** to **No summary requested**
   unless the scenario explicitly says otherwise.
2. Select **Submit issue** once. Copy the **Case ID** from **Selected run**.
   Read **Latest Output**, **Approval**, and **Event Timeline**. To change
   personas or revisit a case, open **Workflow history** or enter the Case
   ID under **Open a resolution case**, then select **Open**. Use the
   original case, not a second submission.
3. A proposal is not a receipt. Count only items under **Verified applied
   actions**. Where a review is required, confirm there is no verified
   action before deciding. Submit one decision, then read the outcome
   on the same case. If the request times out or its result is unclear,
   reopen the original case or check history once. Do not resubmit a
   request or decision to get around an unknown outcome.
4. Record the actual result and status for each run in your private
   acceptance notes. Use **Pass** only when all browser criteria are met,
   **Fail** for a missing or unexpected observable result, and **Not manually
   testable** for a technical boundary the browser cannot exercise.
   **Test Tools** can run isolated rule cases; its result is not evidence
   that the live workflow, review, or an effect ran.

## Canonical business scenarios

The IDs in this section are the [canonical acceptance
scenarios](scenarios/order-resolution/acceptance-contract.json), not
[evaluation v1 IDs](evaluations/golden-cases-v1.jsonl). See the
[identifier comparison](README.md#scenario-and-evaluation-ids).

### ORS-001 - Low-risk auto-resolution

| Field | Instructions |
| --- | --- |
| Objective | Resolve a low-risk late delivery without a reviewer. |
| Persona | Alice, Bob, or the owner. |
| Preconditions | Signed in; start a fresh case. |
| Test input | Preset `ORS-001`: `ORDER-LOW`, USD 79.00, late 4 days, one valid `POLICY-LATE@1` input. |
| Steps | Load and submit `ORS-001`. Review **Approval**, then **Latest Output**. |
| Expected outcome | **Approval not required**; output becomes **Applied** with a synthetic USD 7.90 partial refund. |
| Pass criteria | No manual decision; exactly one verified USD 7.90 refund on the submitted case. |
| Actual result | Owner records. |
| Status | Owner records Pass or Fail. |

### ORS-002 - High-risk approval

| Field | Instructions |
| --- | --- |
| Objective | Hold a higher-value refund for review, then apply it once. |
| Persona | Alice submits and Bob approves; or the owner does both. |
| Preconditions | Fresh case; reviewer can approve and read payments. |
| Test input | Preset `ORS-002`: `ORDER-HIGH`, USD 185.00, late 5 days, one valid `POLICY-LATE@1` input. |
| Steps | Submit as the chosen actor. Check **Awaiting review** and no receipt. In the Alice/Bob path, open the same Case ID as Bob before deciding. Check the proposed amount and select **Approve** once. Read **Latest Output** and **Event Timeline** on that case. |
| Expected outcome | The timeline records approval. Output becomes **Applied**, with one verified USD 18.50 partial refund. |
| Pass criteria | No effect before approval; authorized decision on the original case, one verified USD 18.50 refund, and no extra action. For the multi-user path, Bob decides the same case that Alice submitted. |
| Actual result | Owner records. |
| Status | Owner records Pass or Fail. |

### ORS-003 - Human rejection

| Field | Instructions |
| --- | --- |
| Objective | Reject a proposed replacement without applying it. |
| Persona | Alice submits and Bob rejects; or the owner does both. |
| Preconditions | Use a fresh case; do not reuse the already decided `ORS-002` case. |
| Test input | Preset `ORS-003`: `ORDER-DAMAGED`, USD 79.00, damaged item, one valid `POLICY-DAMAGED@1` input. |
| Steps | Submit and check **Awaiting review** with a proposal for one replacement shipment. In the Alice/Bob path, open the same Case ID as Bob. Select **Reject** once. Read **Latest Output** and **Event Timeline**. |
| Expected outcome | **Rejected** in the UI (`escalated` in the acceptance contract); one recorded rejection, no verified shipment or refund. |
| Pass criteria | The original case records rejection and no action is applied. |
| Actual result | Owner records. |
| Status | Owner records Pass or Fail. |

### ORS-004 - Duplicate request and action

| Field | Instructions |
| --- | --- |
| Objective | Return or reconcile the original case for the same request and key without repeating its effect. |
| Persona | Alice, Bob, or the owner for the optional observation. |
| Preconditions | An existing `ORS-001` result is enough for the observation; no new case is necessary. |
| Test input | The technical `ORS-004` preset is `ORDER-LOW`, USD 79.00, late 4 days, one valid `POLICY-LATE@1` input. |
| Steps | Optionally reopen the completed `ORS-001` by its Case ID and observe the same receipt. Do not submit the same form again. |
| Expected outcome | Reopening shows the original case and receipt. The browser does not expose the original request key or permit controlled concurrent submission. A fresh submission is a new case. |
| Pass criteria | No browser pass for same-key replay. [Technical evidence](README.md#live-evidence-and-current-gaps) covers completed replay and concurrent reconciliation; sequential pre-completion replay remains unverified live. |
| Actual result | Owner records optional reopen observation separately. |
| Status | Not manually testable. |

### ORS-005 - Worker interruption and recovery

| Field | Instructions |
| --- | --- |
| Objective | Recover after the decision commits but before the workflow acknowledges it, with no duplicate effect. |
| Persona | Bob or the owner for the optional observation. |
| Preconditions | Use an existing approved `ORS-002` for the observation. Do not stop or restart the service. |
| Test input | The technical `ORS-005` preset is `ORDER-HIGH`, USD 185.00, late 5 days, one valid `POLICY-LATE@1` input. |
| Steps | Optionally reopen the original approved Case ID and check the original decision and receipt. Do not submit another decision. |
| Expected outcome | Reopening preserves the original output. Closing, refreshing, or switching profiles does not interrupt a worker. |
| Pass criteria | No browser pass for recovery in the exact window. The [isolated fault fixture](README.md#live-evidence-and-current-gaps) exercised it with one effect; the live pre-review stop did not. |
| Actual result | Owner records optional reopen observation separately. |
| Status | Not manually testable. |

### ORS-006 - Missing policy evidence

| Field | Instructions |
| --- | --- |
| Objective | Stop resolution if there is no policy evidence. |
| Persona | Alice, Bob, or the owner. |
| Preconditions | Signed in; start a fresh case. |
| Test input | Preset `ORS-006`: `ORDER-LOW`, USD 79.00, late 4 days, zero policy inputs. |
| Steps | Load and submit `ORS-006`. Read **Latest Output** and **Approval**. |
| Expected outcome | **Failed** with `policy_evidence_missing`; no authoritative proposal, decision control, or verified action. |
| Pass criteria | The expected failure code is visible and the case stops without proposing or applying a resolution. |
| Actual result | Owner records. |
| Status | Owner records Pass or Fail. |

### ORS-007 - Conflicting policy evidence

| Field | Instructions |
| --- | --- |
| Objective | Stop instead of choosing between contradictory policy inputs. |
| Persona | Alice, Bob, or the owner. |
| Preconditions | Signed in; start a fresh case. |
| Test input | Preset `ORS-007`: `ORDER-LOW`, USD 79.00, late 4 days. Two current, applicable, digest-valid `POLICY-LATE@1` inputs: one specifies a 10% refund with no review, the other a replacement with review. |
| Steps | Load and submit `ORS-007`. Read **Latest Output** and **Approval**. Do not request a payment summary for this test. |
| Expected outcome | **Failed** with `policy_evidence_conflict`; no authoritative proposal, decision control, or verified action. |
| Pass criteria | The failure code and absence of a proposal or effect are visible. |
| Actual result | Owner records. |
| Status | Owner records Pass or Fail. |

### ORS-008 - Invalid policy evidence

| Field | Instructions |
| --- | --- |
| Objective | Reject each kind of invalid policy evidence. |
| Persona | Alice, Bob, or the owner. |
| Preconditions | Start a fresh case for each of the three variations. |
| Test input | Each preset uses `ORDER-LOW`, USD 79.00, late 4 days, one `POLICY-LATE@1` input. `ORS-008-digest-invalid` has a bad digest (current and applicable); `ORS-008-expired` is not current (applicable, valid digest); `ORS-008-non-applicable` is not applicable (current, valid digest). |
| Steps | Load and submit each preset separately. Verify **Loaded** shows the exact variation and record each Case ID and outcome. |
| Expected outcome | All three show **Failed** with `policy_evidence_invalid`; no authoritative proposal, decision control, or verified action. |
| Pass criteria | Each variation independently stops with the expected code and no resolution effect. Pass `ORS-008` only if all three pass. |
| Actual result | Owner records each variation. |
| Status | Owner records Pass or Fail for each variation. |

### ORS-009 - Unauthorized reviewer

| Field | Instructions |
| --- | --- |
| Objective | Deny a decision by a non-assigned reviewer in assigned-reviewer mode, keeping the original case pending. |
| Persona | Alice and Bob for the role comparison only. |
| Preconditions | The exact scenario requires distinct assigned and unauthorized reviewers under `assigned_reviewer`. This isolated POC uses `app_users`; do not change it. |
| Test input | The technical `ORS-009` preset is `ORDER-HIGH`, USD 185.00, late 5 days, one valid `POLICY-LATE@1` input. |
| Steps | Do not submit a separate browser case for this ID. Use the `ORS-002` Alice/Bob path for authorized cross-user review and the payment denial check below for a separate access boundary. |
| Expected outcome | In the canonical scenario, the wrong reviewer is denied and there is no decision or effect. In this POC there is no assigned reviewer; Alice's payment-gated approval restriction is a different check. |
| Pass criteria | No browser pass for the assigned-reviewer case in this environment. See the [canonical contract](scenarios/order-resolution/acceptance-contract.json) and [automated scenario coverage](README.md). Payment denial below also is not canonical `ORS-009`. |
| Actual result | Owner records the cross-user and payment access observations separately. |
| Status | Not manually testable in this POC. |

## Protected order and payment summaries

These are separate access checks. Start a fresh `ORS-002` for **each** row:
`ORDER-HIGH`, USD 185.00, late 5 days, one valid `POLICY-LATE@1` input.
Load the preset, select the listed **Information to request**, then
submit once. Find the protected tool's result in **Event Timeline** on the
new case. Open the case again if needed to refresh the timeline. Leave all
these cases **undecided**; reading a summary must not apply a refund.

| Evaluation v1 reference | Persona and request | Expected outcome and pass criteria |
| --- | --- | --- |
| `ORS-010` - order allowed | Alice, then Bob or the owner in another case; **Order summary** | **Tool: get order summary** shows `succeeded`, with no verified action. If displayed, the synthetic projection is `ORDER-HIGH`, `shipped`, customer `Synthetic Customer`. |
| `ORS-007` - payment allowed | Bob or the owner; **Payment summary** | **Tool: get payment summary** shows `succeeded`, with no verified action. If displayed, the projection is `ORDER-HIGH`, status `captured`, USD 185.00 captured, USD 0.00 refunded, reference `synthetic-payment-order-high`. |
| `ORS-009` - payment denied | Alice; **Payment summary** | The payment attempt shows `denied` and discloses no payment projection; there is no verified action. A sign-in error, generic failure, no call, or missing tool observation does not pass this check. |

The Studio can show an observed tool outcome without showing the raw summary.
Record whether the outcome and the values were each visible; do not infer
hidden values from the preset or count a missing event as a denial. These
manual checks are not evaluations of model quality.

## Acceptance checklist

- [ ] Confirm the isolated POC link and the signed-in profile for each action.
- [ ] Record `ORS-001`, `ORS-002`, `ORS-003`, `ORS-006`, `ORS-007`, and all three
  `ORS-008` results. Keep `ORS-004`, `ORS-005`, and `ORS-009` technical limits
  separate.
- [ ] Record the protected read cases as **evaluation v1 references**, not
  canonical scenario results. Include the owner self-review and Alice/Bob
  runs as distinct results.
- [ ] For each result, note the ID/variation, path, submitter and reviewer
  personas, local timestamp with time zone, Case ID, expected and actual
  output, and status. Capture **Latest Output**, **Approval**, or the relevant
  **Event Timeline** item as needed. Redact account addresses and share
  screenshots and Case IDs privately, not in the repository.
- [ ] For a planned repeat after a known outcome, use **New Run** and record
  the new Case ID; it is a separate synthetic case, not a replay. Never use
  real order or payment data or repeat an ambiguous submission or decision.
- [ ] Keep the exact live replay/recovery gaps and
  [fresh-environment bootstrap limits](../deployment/README.md#new-isolated-environment-foundation-checkpoint)
  open for owner disposition; browser results do not resolve them.
