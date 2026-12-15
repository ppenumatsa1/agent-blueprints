# Order Resolution user flow

This is a developer-facing Studio for synthetic Order Resolution cases, not
a real order console or a chat transcript. Use the
[local setup](development.md#local-compose-startup) or the
[authorized Azure procedure](../deployment/README.md)
for the selected environment. The [business specification](business-specification.md)
defines supported cases; the [technical flow](technical-flow.md) describes
what the browser calls and what the server verifies.

## Personas

| Persona | Goal in Studio |
| --- | --- |
| Workflow developer acting as a submitter | Load or edit a synthetic issue, submit it, and inspect the proposed and verified outcome. |
| Reviewer with authorized case access | Reopen a pending case, inspect the proposal and current eligibility, and approve or reject only if the server permits it. |
| Developer or verifier inspecting behavior | Compare replayed stages, tool observations and durable receipts; run isolated proposal checks without submitting a workflow. Use only identities and synthetic scenarios selected for the environment. |

The same developer can exercise more than one role, but a signed-in account,
known case ID or tool role does not grant decision authority. In the default
assigned-reviewer lane, a separate assigned reviewer is required. In the
isolated shared `app_users` lane, the reviewer field is absent and an
eligible user can review their own or another accessible case. Tool access
and approval authority are distinct; see [identity flow](identity-flow.md).

## 1. Sign in and submit an issue

1. Choose **Sign in** and use an authorized Entra account. Studio loads the
   current submission policy before enabling the form. If it cannot load
   the policy, use **Retry submission policy**; Studio does not guess the
   reviewer mode.
2. In **Start Workflow**, pick a **Synthetic use case** and **Load use case**
   to populate a draft, or use **Advanced: edit request JSON**. Loading is
   neither a submission nor a test. Supply a **Reviewer object ID** when the
   assigned-reviewer form requires it. **New Run** starts a fresh workspace;
   changing the draft is not a retry of an earlier request.
3. **Information to request** can add an **Order summary** or **Payment
   summary** intent. This is a request for optional read context, not a
   permission grant or a switch to another action policy. The default local
   lane cannot serve those hosted reads; selecting an unsupported request
   does not cause a fallback or fabricate a result.
4. Choose **Submit issue**. Studio validates the draft shape and retains a
   submission key for an unchanged attempt. The server validates input and
   policy independently. If the request fails or its outcome is ambiguous,
   inspect existing history or the known case before starting a new run.

## 2. Follow a run and review the proposal

```mermaid
flowchart TD
    A["Signed in"] --> B["Load or edit a synthetic draft"]
    B --> C["Submit issue"]
    C --> D["Selected run and recorded progress"]
    D --> E{"Eligible pending review?"}
    E -->|"Yes"| F["Review proposal and choose an enabled decision"]
    E -->|"No"| G["Read current outcome or safe failure"]
    F --> G
    G --> H["Check Latest Output for verified applied actions"]
    I["History or open by case ID"] --> D
    J["Test Tools"] -. "Load input or start a POC demo" .-> B
```

- **Selected run** shows a case status, current decision and whether the
  execution record is complete. `recovering` is a display state for a
  recorded completion whose execution is not yet confirmed. A failure or
  unavailable projection is not a successful action.
- **Approval** shows whether review is needed, whether controls are
  available, and which actions are enabled. A missing, expired or mismatched
  binding or a server denial can make controls unavailable. The service
  rechecks the current case, proposal and actor on submission. If an approval
  is recorded while execution remains unconfirmed, do not treat it as a
  receipt. Rejection records a decision without applying the action.
- **Latest Output** can show **Proposed**, **Awaiting review**, **Applied**,
  **Rejected**, **Failed**, or **Unavailable**. The proposal is explicitly
  not a receipt. **Verified applied actions** lists only the authoritative
  synthetic actions returned by the service. **No verified execution receipt
  is available** can mean no action or no captured proof; legacy summaries are
  labeled separately.

## 3. Reopen history and interpret progress

**Workflow history** lists permitted records with case status, decision and
browser-local timestamps; a summary appears where available. Filter by
status, search loaded rows, load another page, or use **Open a resolution
case** with a known case ID. Opening a case fetches it under the current
account rather than trusting the list row. No matches, empty history and a
read error are different UI states; use **Retry history** or **Refresh** as
appropriate. Switching case or signing out invalidates in-flight views.

The **Event Timeline** replays recorded events, then tries to observe new ones.
It can report replaying, connecting/live, reconnecting, resynchronizing, or
unavailable; on an eligible failure it explains that it is showing
authorized snapshots instead. It labels legacy or incomplete capture rather
than backfilling invisible stages. It distinguishes:

| What is shown | What it means |
| --- | --- |
| Case status, decision recorded/denied, and effect status | A recorded lifecycle fact. A decision denial is not a decision; a claimed or unknown effect is not verified. |
| Authorization, Policy, Proposal, Approval, Effect and Persistence | Observed business-stage events, with start/resume phase and started/succeeded/failed where captured. |
| Triage, Policy, Resolution and HITL executor callbacks | Application-observed native executor events where recorded, not a complete execution trace. Older event versions omit some event types. |
| Tool requested, allowed, denied, started, succeeded, failed, or no-call | Recorded tool observations when the projection supports them, not raw tool output. A no-call or an upstream failure is not an authorization denial. No tool event does not establish what happened. |

The AG-UI observer describes the read-only connection, not workflow execution.
Use the authoritative case and Latest Output for decisions and effect state;
use [observability](observability.md) for approved evidence collection.

## 4. Run demos or isolated rule checks

In the isolated `app_users` POC, **Test Tools → Start all demo cases** starts
the supported synthetic browser scenarios one at a time. It creates new
workflow records, including the automatic refund case. Use **Start demo**
for a single scenario and **Open demo** to inspect or make a decision on the
original case. The panel names the scenario that is starting, and you can
open and review previously started cases without waiting for the rest of the
batch. The launcher never decides for you. If a start is not confirmed, check
history before retrying. Replay, worker interruption and assigned-reviewer
denial remain integration checks.

Under **Isolated rule checks**, **Run case** or
**Run all** checks the runnable proposal-rule fixtures; inspect **View
result** for **Rules passed**, **Rules failed** or **Not covered**. Integration
scenarios are not runnable here; a timeout, denial or unavailable fixture
does not become a passing result. Loading a fixture only prepares a draft,
and neither isolated checks nor their results enter workflow history or
Latest Output. Use the [verification guide](../verification/README.md) for
full scenario, checkpoint, tool, browser and deployment evidence.
