# Order Resolution technical flow

This describes the interactions in the checked-in implementation, not the
results of a live run. See [architecture](architecture.md) for boundaries,
[technical specification](technical-specification.md) for the contracts,
[identity flow](identity-flow.md) for token audiences and consent,
[data and state](data-and-state.md) for durable records, and
[user flow](user-flow.md) for what the developer sees.

## 1. Browser admission and case creation

1. MSAL obtains a delegated token for the selected account. The browser calls
   the origin-relative `/api` proxy; the API validates the access token and
   applies its own scope, actor and case policy.
2. `GET /api/studio/capabilities` tells Studio which submission mode to
   display. An unavailable or invalid response disables new submissions; the
   capability response is not an authorization grant.
3. `POST /api/cases` carries the reviewer selection (or none in shared mode),
   the JSON payload and `Idempotency-Key`. The server normalizes the input,
   checks the selected policy and tool availability, and creates the case
   before starting execution. An identical retry uses the existing case;
   reusing the same key for a different request identity conflicts. For a
   summary request, a durable case-to-demo-order association is required.
4. `OrderResolutionService` dispatches to the configured host. The native
   graph runs `triage → [optional tool_stage] → policy → resolution → hitl`.
   At `resolution` the graph commits the authoritative proposal or a safe
   policy-evidence failure. At `hitl` it applies an eligible automatic action
   or emits a typed approval request. Missing, invalid or conflicting policy
   evidence cannot be repaired with generated model output.

## 2. Local execution and review

```mermaid
sequenceDiagram
    actor U as Submitter
    actor R as Authorized reviewer
    participant S as Studio
    participant A as FastAPI and case service
    participant G as Local native MAF host
    participant C as Private file checkpoints
    participant D as PostgreSQL
    U->>S: Submit synthetic issue
    S->>A: POST case with token and idempotency key
    A->>D: Create or recover the same case
    A->>G: Start case under per-case lock
    G->>D: Commit deterministic resolution
    alt Review required
        G->>C: Persist exact pending request checkpoint
        G->>D: Publish pending request binding
        R->>S: Open case and choose a decision
        S->>A: POST case decision with current binding
        A->>D: Authorize and record bound decision
        A->>G: Resume matching pending request
        G->>C: Restore persisted checkpoint
    end
    opt Automatic action or approved proposal
        G->>D: Commit synthetic action and ledger together
    end
    G->>C: Verify terminal continuation when required
    G->>D: Record completion or safe failure
    S->>A: Read case and authoritative Studio output
```

The actor comes from the token, not request JSON. The decision request
binds the outcome to the case, proposal version, action, destination,
handle and channel. The host verifies the pending native request before
delivering its response and reconciles SQL and checkpoint transitions under
the case lock. A terminal business decision is immutable; a conflicting
attempt cannot replace it. A rejected case does not apply an action.
Restart or retry uses durable state and the action ledger, not blind
re-execution. This is a single-host file-checkpoint design, not shared-volume
failover.

## 3. Hosted execution, delegated tools and review

```mermaid
sequenceDiagram
    actor U as Submitter or reviewer
    participant A as FastAPI and Responses bridge
    participant F as Foundry native Responses
    participant G as Hosted MAF
    participant T as Native Toolbox and Business MCP
    participant D as PostgreSQL via API
    U->>A: Authorized submit
    A->>F: Create or resolve workload conversation
    A->>D: Bind case, actor and correlation
    alt Ordinary or order-summary start
        A->>F: Stored background Response with workload identity
    else Delegated payment start
        A->>F: Fresh synchronous stored Response with submitter OBO
    end
    F->>G: Start bound workflow
    opt Configured delegated payment read
        G->>T: Request bound synthetic payment projection
        T-->>G: Authorized result or explicit failure
    end
    G->>A: Authenticated proposal and approval callbacks
    A->>D: Persist proposal and, in delegated lane, approval checkpoint
    opt Fresh delegated review
        U->>A: Submit bound decision with fresh delegated authority
        A->>F: Fresh synchronous review with reviewer OBO
        F->>G: Run review executor
        G->>T: Verify reviewer for this case and decision
        G->>A: Claim exact checkpoint and decision
        A->>D: Validate and persist the claim
        G->>G: Restore checkpoint and deliver decision
        G->>A: Apply eligible effect and finish
        A->>D: Verify durable business outcome
    end
```

- **Ordinary start:** the bridge creates or resolves a Foundry Conversation,
  prebinds it in PostgreSQL, and submits a native background Response. The
  hosted application independently validates that binding when it receives
  the invocation. It uses the authenticated hosted-state callbacks, not a
  forwarded browser bearer token, to reach business state.
- **Read-tool paths:** a supported order summary can use the bound
  `/api/order-tools` MCP path under the selected hosted configuration. The
  native delegated Toolbox uses the cohosted `/api/business/mcp` path for
  selected payment reads and fresh review. The payment turn carries the
  submitting actor through OBO, preserving a separate API-bound correlation
  without attaching the workload-owned conversation as its native Responses
  conversation. Tool capability flags, policy, case and order binding, and
  downstream identity checks all apply. The bound MCP path checks the policy
  version and digest and validates a receipt against the requested tool and
  order. A selected summary that cannot be obtained fails closed; a
  discovery failure or no-call does not demonstrate denial by the protected
  handler.
- **Native bound continuation:** for a non-delegated hosted handle, the
  bridge binds reviewer and command, resolves the native pending call ID, and
  sends a structured `function_call_output` to the existing conversation.
  That call ID is not the durable decision binding.
- **Fresh delegated review:** for a checkpoint-backed review handle, the
  bridge obtains a fresh token for the review turn. The hosted application
  verifies delegated review through Toolbox before claiming the exact stored
  checkpoint and decision via the API. It restores that checkpoint into
  a request-scoped MAF store, delivers the bound decision, and checks the
  outcome. The API confirms the durable decision and completion. Neither a
  conversation nor a workload token substitutes for the reviewer.
- **Unknown acknowledgments:** the hosted operation journal distinguishes
  acknowledged/known-failed operations from unresolved writes. Reconcile
  the known case, operation and response state before acting; timeout or a
  lost response is not permission to send a second create or effect.

The [deployment runbook](../deployment/README.md) owns publication, route and
environment dependencies. Hosted and local completion are not interchangeable
verification results.

## 4. Reads, progress and retries

| Surface | Interaction and guarantee boundary |
| --- | --- |
| Case and output | `GET /api/cases/{case_id}` returns the authorized case. `GET /api/studio/cases/{case_id}?schema_version=2` separately projects `latest_output` and current allowed decisions. The browser schedules case refreshes for incomplete runs and invalidates obsolete reads; an old timeline cannot grant case access or decision eligibility. |
| History | `GET /api/studio/cases` serves authorized, status-filtered keyset pages. Search in Studio covers loaded rows only. Coarse database filters are not the final authorization policy. |
| Durable replay and live events | The browser reads `/api/studio/cases/{case_id}/events` in bounded pages, negotiates a supported schema, then opens `/events/stream` from the last accepted case cursor. It validates case, event and cursor consistency, and reconnects or resynchronizes within bounds. The supported async stream rechecks token and case access; the browser clears stale observations on authorization failures. |
| Observation fallback | After eligible event/stream failures, the browser first verifies case access and can fall back to `/steps` snapshots or legacy `/activity`, with their own refresh and polling behavior. Snapshot cursors are not a durable commit watermark. No fallback creates a decision, receipt or missing stage. |
| Isolated Test Tools | The catalog and `/api/studio/tests/{case_id}/run` are protected, read-scope fixture operations. They run deterministic proposal rules only and do not invoke the workflow, model, tools or effect path. |

The durable timeline distinguishes case/decision/effect records from
application-observed callbacks and tool events. AG-UI v2/v3 observer lifecycle
is the status of a read-only subscription, not a native workflow status.
Timeline events never decide whether a case can be approved or whether an
effect was applied; those facts come from the separately authorized output
and decision projections. See [observability](observability.md) and the
[verification guide](../verification/README.md) for evidence boundaries.
