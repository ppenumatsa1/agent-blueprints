# Architecture and extensions

This project is independently owned. Its local prototype is a React/MSAL
client, an authenticated FastAPI service, a native Microsoft Agent Framework
(MAF) workflow, and PostgreSQL. [Setup](setup.md) describes the local stack.
The included synthetic application is explicitly selected; it is not a
fallback for a failed model or tool call.

The browser sends bearer tokens to the API. The API validates identity and
authorizes each case, while the use case coordinates policy, the native
workflow, and persistence. The local host uses MAF file checkpoints on a
private single-host volume. PostgreSQL separately holds business records,
decisions, audit records, and the action ledger. A per-case database lock
coordinates transitions; checkpoint and database writes are not one atomic
transaction. Recovery reconciles them. Neither a conversation nor a
checkpoint is a human approval.

### 4. A database action

The action and its ledger entry commit in one PostgreSQL transaction.
Consequential external effects require service-specific authorization,
downstream idempotency, and authoritative reconciliation; otherwise fail
closed and use manual resolution. An outbox only persists intent. It cannot
deduplicate an external effect after a lost acknowledgment.
The [testing guide](testing.md) describes local verification boundaries.

## Authorized history and activity

The generic history API uses the existing PostgreSQL `wf_cases` fields for
tenant, owner, assigned reviewer, status, decision, and timestamps. Fixed SQL
predicates filter tenant and `(owner_id = caller OR reviewer_id = caller)`
before status filtering and bounded candidate batches; they are only a
coarse prefilter, not the complete application authorization policy. The
service applies the configured `AccessPolicy.authorize_read` to each complete
candidate before adding it to the public page. It continues stable descending
`(created_at, id)` keyset scans until it has an additional authorized record
or exhausts the candidates, with at most 1,000 candidate authorizations over
10 batches of at most 100 per request. If the budget is exhausted while further
candidates remain and the authorized page is not complete, the service raises
`HistoryScanLimitExceeded`; the API returns a generic 503 without a partial
page, count, or cursor. Permitted records are never silently dropped. Public
pages remain capped at 100 rows, contain no counts or
payload/identity/checkpoint fields, and only expose a versioned, status-bound
cursor from the last returned authorized record when another authorized
record exists. Policy input is never converted into SQL.

The history sidebar bounds initial and paginated reads to 15 seconds, cancels
obsolete requests, and offers a retry after an error. Cancellation also stops
waiting for MSAL token acquisition, but cannot cancel MSAL's underlying work.
Same-account authentication status updates retain the client; an account
change still replaces it. Token acquisition resolves that same account from
the current MSAL cache and fails if it is no longer present. The optional
submission-policy read fails closed and shows safe error details without
exposing raw service responses.

Per-record activity reads only committed `wf_audit` rows, repeats the same
tenant/owner/reviewer predicate in SQL, and filters to a fixed event allowlist
before pagination. Public activity contains only fixed generic event types
and timestamps. Unknown event names, actor IDs, payloads, request IDs,
checkpoint IDs, prompts, model responses, and tool contents are not
projected. Application audit state and native MAF continuation/checkpoint
state remain separate. Existing single-case reads and decision endpoints
remain unchanged.

The studio separately refreshes an incomplete selected case through the
authorized case-read endpoint at five-second intervals after each completed
read. Switching cases or signing out invalidates late results; read
authorization failures clear the displayed case. Refresh stops on read error,
execution completion or a reported failure; reopening the case retries it.
This is not a deadline on an in-flight read or proof of cloud availability.

### Live activity

The authenticated activity stream sends only fixed refresh signals and
heartbeats, not audit rows. Each tick revalidates the bearer token and case
read policy; it returns its database connection before waiting. The browser
reconciles by rescanning the existing authorized activity pages and replacing
its snapshot. Reconnects do not resume from a presumed commit watermark: an
audit identity or transaction timestamp can be assigned before a later
commit. Concurrent inserts may require another scan before they appear.

Streams end after 30 seconds; a refresh on a stream sustained for 20 seconds
resets the failure budget. Three short or failed attempts lead to ten-second
polling; clients without a stream implementation also use polling. Token
acquisition and connection deadlines are 15 seconds; the idle
deadline is 20 seconds. Cancellation stops awaiting a token and prevents a
late fetch, but cannot cancel MSAL's underlying operation. Scans start at most once per 15
seconds and stop after 50 pages or 60 seconds, surfacing
an error rather than showing a silently truncated snapshot. A supplied
`Last-Event-ID` must be a valid activity cursor but is only a hint, never a
watermark. Switching accounts or cases cancels the stream and reads. Local
tests do not establish live Entra or cloud proxy behavior. SSE does not submit
synchronous callbacks to an executor. Per process, at most four async I/O
operations and 32 streams run, with a five-second cancellation deadline per
operation. Malformed token headers fail before I/O. Async HTTPS reads a bounded
signing-key response, cached for five minutes per application identity. A single
refresh can run at once; unknown-key and failed refreshes are throttled for 30
seconds. Expired keys are never reused on failure. Rotation to an unknown key
during that throttle may temporarily deny a stream, which can fall back to
authorized polling. The existing delegated-token validator still verifies each
token locally on every tick. Separate async
PostgreSQL connections use read-only mode and five-second connection, statement,
and lock deadlines, and never borrow from the synchronous API pool. Each
connection closes before waiting for another tick.

Streaming supports the standard service, PostgreSQL reader, default case policy,
Entra validator, and password-mode database credentials only. Custom
implementations, managed-identity database credentials (which require synchronous
SDK token acquisition), and the Order Resolution service fail closed to polling.
Tests verify async HTTP cleanup, cancellation of a locked database read,
server deadlines, read-only enforcement, capacity recovery, and authorization.
Platform DNS resolution may still use underlying library executor threads;
DNS hangs, TLS/network black holes, and process-wide shutdown are not proven
bounded.

The case, activity, and history GET handlers share a nonblocking, per-store
polling admission limit for PostgreSQL stores, including the generated Order
Resolution store. At the supported minimum pool size of two, one read is
admitted so healthy polling remains available. This is a compatibility
exception, not a two-connection business reservation: a stalled read can
leave only one connection, while the standard local workflow needs one for its
advisory lock and another for a nested transaction. In a disposable PostgreSQL
reproduction, a simulated stalled read caused a business submission to time
out. Configure at least three connections to leave two outside the polling
limit; at sizes of three or more the limit is `min(4, pool_max_size - 2)`.
Those two slots are not exclusively reserved: other traffic can still exhaust
the pool. At capacity reads return 503 after authentication. A slot stays
occupied until the synchronous handler actually exits, even if its caller
stops waiting. Tests exercise repeated stalled reads, rejection, cleanup and
generated Order Resolution with local PostgreSQL; simulated stalls hold
connections but do not reproduce network black holes.
This is containment, not cancellation or an I/O deadline: a stalled worker
and connection can remain occupied indefinitely. Authentication occurs before
admission and can itself stall. Non-PostgreSQL stores remain unchanged; custom
services, stores, policies or connectors may use additional connections or
spawn work, so their isolation is not established. Managed-identity token
acquisition, network black holes, worker shutdown, and multi-process capacity
are unverified. These remain reliability blockers.

An unsupported service receives a 503 from the stream endpoint before stream
authentication; it sends no activity information. The browser then falls back
to the existing activity API, which independently authenticates and
authorizes each polling request. The failure budget and polling behavior are
client-side recovery, not an exemption from authorization. The UI shows
activity updates and access errors, but does not indicate that polling is active.

## Optional protocol context

The studio can provide opt-in, read-only AG-UI `Context` to an application-owned
consumer. It contains a fixed description and an allowlisted status value for
an already authorized case. It does not expose identity, payload, checkpoint,
prompt, model or tool content; it is not an event stream, transport, or agent
run. Context is disabled by default, may be sensitive, and is not authorization.
The optional CopilotKit adapter follows the same contract. Providers and
consumers remain trusted application code; cleanup does not prove remote
revocation or prevent a consumer from transmitting the value.

## Typed MAF extension patterns

Hosted composition is a separate infrastructure adapter, not a second
application framework. The composition root accepts only an integrated Agent
A `WorkflowHost` adapter and fails closed when it is absent. This project does
not invent `/runs` routes or duplicate the native Responses workflow in the
API. The adapter may use the API UAMI, but it never carries the user's bearer
token. Agent A owns hosted execution, checkpoint/session bytes, and native
action invocation; PostgreSQL owns business state, opaque correlation, and
effect idempotency.

The contracts in `backend/app/extensions/` compose MAF-native components;
they are not a second runtime or a guarantee that a provider is configured.

- **Model selection:** `ModelSelection` is a small application-owned
  configuration value with explicit provider and model IDs; it is not a
  replacement for MAF's client protocol. The application resolves its selected
  provider-specific client and passes the MAF `SupportsChatGetResponse`
  directly to `Agent`. The synthetic fixture accepts a provider mapping only
  to test that selection; it adds no reusable provider registry or factory
  protocol. No default provider or fake response is installed.
- **Prompt assets and agent construction:** `PromptAsset` is loaded from an
  application-owned, explicitly versioned file. Its SHA-256 content digest
  identifies bytes for reproducibility; it is not a signature, approval, or
  trust proof. The app supplies `PromptAsset.instructions`, its configured
  client, and tools directly to MAF `Agent`; the SDK already owns agent
  construction. Prompts are instructions, not authorization. Principal-bound
  agents are request-scoped and must not be shared across callers.
- **Tools and authorization:** The synthetic fixture uses MAF's native
  `@tool` decorator and gives the resulting `FunctionTool` directly to
  `Agent`. It binds the authenticated `Principal` in a request-scoped closure.
  The only custom boundary is application-owned `ToolAuthorization`, because
  MAF tool registration does not authorize application resources. Each handler
  must reauthorize the principal and model-supplied resource identifiers before
  reading protected data or causing an effect; the callback must return exactly
  `True`, and the example rejects `False` or `None`. The example demonstrates a
  scope- and resource-gated read-only call; it does not authorize business
  decisions or external effects. No generic tool registry is needed, and direct
  registration does not sandbox Python or provide idempotency. Consequential
  remote effects remain blocked pending service-specific authorization,
  verified downstream idempotency, authoritative reconciliation, and
  fault-injection evidence required by [#32](https://github.com/ppenumatsa1/agent-blueprints/issues/32).
  An outbox persists intent but cannot deduplicate a downstream effect after a
  lost acknowledgment; without verified idempotency and reconciliation, fail
  closed and use manual resolution.
- **Reference alignment:** At pinned `foundry-public` revision
  [`4543075`](https://github.com/ppenumatsa1/maf-monorepo/tree/45430753c5f3e75716ea3822d2b2b52fbb4f1c34/agents/underwriting/foundry-public/backend),
  `create_foundry_maf_client` constructs the configured provider client,
  `build_underwriting_workflow` composes concrete `Executor` instances with
  `WorkflowBuilder` and host-provided checkpoint storage, and prompt content
  is built by a direct application function. This blueprint follows those
  native composition seams rather than copying the reference's separate
  wrappers. Its model client's synthetic fallback is deliberately not reused;
  failed or unavailable model calls must not become fabricated output.
- **Extension limits:** Typed contracts and fixture tests do not sandbox
  arbitrary trusted Python callbacks or prove that every possible extension
  cannot bypass authorization, approval, recovery, idempotency, or readiness.
  That absolute non-bypass acceptance criterion remains unverified; adopters
  must review and test each callback and keep consequential effects blocked.
- **Executor/workflow composition:** implement the existing
  `WorkflowFactory` signature with MAF `Executor` and `WorkflowBuilder`;
  receive the checkpoint provider selected by the host. Keep workflow name,
  executor identity, pending request IDs, response contract, and checkpoint
  ownership stable for the local host. The generated synthetic example uses
  an application-owned `SyntheticApprovalExecutor` and workflow factory while
  preserving the host-required workflow name, executor ID, request/response
  shape, and host-supplied checkpoint provider. Its source/generated
  integration tests exercise approval, rejection, restart, and both local
  crash-recovery windows. No generic orchestration layer is added.
  Foundry-managed hosting/checkpoints and recovery remain unverified
  under [#19](https://github.com/ppenumatsa1/agent-blueprints/issues/19),
  [#20](https://github.com/ppenumatsa1/agent-blueprints/issues/20), and
  [#22](https://github.com/ppenumatsa1/agent-blueprints/issues/22).
- **Evaluation contracts (#25):** applications define versioned
  `EvaluationDataset` cases and an `EvaluationRubric` with explicit finite
  score thresholds. The application invokes MAF's native `Evaluator`,
  `LocalEvaluator`, `@evaluator`, and `evaluate_agent()` APIs; this extension
  owns no evaluator protocol or orchestration wrapper. Before mapping or
  reporting unavailable results, the application passes the unique readiness
  check IDs from its selected contract to `validate_for`,
  `map_evaluation_results`, or `unavailable_assessment`. This list is a
  consistency input, not trusted authorization or a substitute for the
  independent validator. Unknown, malformed, or duplicate configured check
  IDs reject before the application invokes the native evaluator.
  `map_evaluation_results` normalizes native per-item scores to one
  `CheckEvaluation` per readiness check ID. Scores for a criterion not mapped
  to that case are rejected rather than ignored. Missing observations or
  unavailable native results remain unverified; below-threshold, duplicate,
  unknown, or malformed observations fail. Invalid thresholds, including oversized
  integers, reject before evaluation; invalid observation scores fail closed.
  Exceptions from the native evaluator/provider/tool propagate without
  synthetic fallback. Trace references and scores are not evidence bytes,
  digests, or authenticated provenance, and do not change the independent
  readiness validator. The explicitly named synthetic fixture exercises
  native local evaluation with synthetic responses and result mapping only;
  no live model quality or browser end-to-end hint was verified. See
  [evaluation.py](../backend/app/extensions/evaluation.py) and the
  [evaluation tests](testing.md#evaluation-extension-tests).

The generated synthetic application constructs a MAF `Agent` from an
application-supplied MAF client, prompt asset, and authorization-bound tool,
but it does not call a model. No real provider credentials or model response
are available as test evidence. Model input and tool arguments remain
untrusted; API authorization, persisted human decisions, recovery, idempotency,
and readiness gates remain outside the model. Consequential external effects
remain blocked by [#32](https://github.com/ppenumatsa1/agent-blueprints/issues/32).

Application-specific profiles, business rules, acceptance cases, and UI
behavior belong in the selected project's documentation. The blueprint
README documents framework extension points; the project profile documents
Order Resolution behavior and evidence boundaries.
