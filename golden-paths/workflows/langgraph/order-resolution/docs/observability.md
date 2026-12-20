# Observability evidence

Use native Foundry, LangChain and Azure OpenTelemetry instrumentation for the
selected runtime; these queries do not configure exporters. API, Responses,
graph, protected tool and effect signals must be verified in the target after
an authorized synthetic invocation. Configuration and local fixtures are not
proof of cloud export. Keep the authoritative case, approval and effect records
separate: successful HTTP or a span is not proof of a business effect.

The dated observations below retain their original windows and sources.
December 20 evidence and remaining POC limits are maintained only in the
[acceptance table](parity-matrix.md#acceptance-tracker). In particular,
selected exported parent edges and bounded privacy scans do not resolve the
hosted exporter's `Forbidden` diagnostics or prove a complete span chain.

## Correlation contract

Propagate valid W3C trace context from API through Responses to graph, tool and
effect where supported. Do not propagate untrusted baggage or credentials.
Preserve actual `OperationId`, `Id`, and `ParentId`; use an opaque
`order_resolution.case_id` separately from the trace ID. Independently
invoked resume can use another trace and a real OTel link where available;
never invent parentage. A missing span, broken parent or absent link is an
evidence gap, not an inferred success.

Application span markers include `order_resolution.graph`,
`order_resolution.tool`, and `order_resolution.effect`. Tool spans use bounded
`order_resolution.tool.name` and `order_resolution.tool.outcome` (`allowed`,
`denied`, `failed`); effect spans use
`order_resolution.effect.outcome` (`applied`, `not_applied`, `unknown`).
The [runtime source](../hosted-agent/src/order_resolution_langgraph/graph.py)
implements these markers; source presence does not prove they were exported
for a particular invocation.

## Sources, metrics and troubleshooting

| Source | Implemented signals and interpretation |
| --- | --- |
| [API telemetry](../backend/app/infrastructure/telemetry.py) | Validated `traceparent`, allowlisted attributes, privacy-safe logs and Azure Monitor/local modes. Token, URL-query, baggage and raw exception content are not legitimate correlation fields. |
| [Workflow observations](../backend/app/order_resolution/observability.py) | Case/conversation correlation, bounded stages and outcomes, validated durable start-to-resume trace links. A link is distinct from a parent edge. |
| [Hosted graph](../hosted-agent/src/order_resolution_langgraph/graph.py) | Graph/tool/effect spans and post-invocation stage batches; a yielding HITL node is not completed review or execution. |
| [Telemetry tooling](../verification/telemetry/transaction.kql) | Inspect actual App Insights parents and selected outcomes; [privacy queries](../verification/telemetry/privacy.kql) check only named tables/patterns. |

API instruments are `blueprint.operations`, `blueprint.operation.duration`
(seconds), `blueprint.model.tokens`, `blueprint.retries` and
`blueprint.outcomes`. Their dimensions are bounded operation/outcome,
provider/token type, retry reason or outcome kind/status, not case IDs,
identities or payloads. A defined instrument does not show that its exporter
delivered it; model-token instrumentation does not prove a runtime model call.
Business decision/effect counts remain authoritative PostgreSQL observations,
not inferred metrics or synthetic production SLOs.

For a failed existing operation, inspect its exact source/window and
operation journal first, then actual API/Foundry/Toolbox/Business parents,
bounded hosted boundary logs and database state. Keep authentication,
consent, argument validation, transport and execution failures distinct.
`telemetry.export`/metric-export diagnostics and a `Forbidden` frame need
their own effective-identity/export evidence; do not infer a missing grant
or install a second exporter. Unknown writes are not replayed. Additional
logstream access or a new invocation requires the corresponding operator
authorization. Record absent sources and stop at the existing POC evidence
bar rather than adding a tracing gate.

## Synthetic POC procedure

1. Record source and deployed revision or image digest when observed, UTC
   invocation window, expected outcome and observed trace IDs. Capture
   separately the protected-boundary allow and deny and durable effect result.
2. Set an observed ID and narrow UTC window in
   [transaction.kql](../verification/telemetry/transaction.kql). Repeat for
   each start or resume trace. Inspect actual parentage and API, Responses,
   graph, tool, and effect signals; absence remains unverified. Neither native
   span naming nor cross-process export is assumed. For a single invocation,
   export the query results privately as a JSON array and compare explicit
   span IDs and expected outcomes:

   ```powershell
   python .\verification\telemetry\check.py --input $PrivateRows --trace-id $TraceId --api-span $ApiSpan --responses-span $ResponsesSpan --case-id $OpaqueCaseId --tool get_payment_summary --tool-outcome denied
   ```

   Add `--effect-outcome` when an effect marker is expected. The checker
   follows recorded parents, not timestamps, tool HTTP status, or case ID
   alone. Review cross-trace links separately. The durable case and tool
   observations establish authorization and effects, including an expected
   absence of effects; no marker is not standalone proof of no effect.
3. Run [privacy.kql](../verification/telemetry/privacy.kql) on each trace and
   inspect relevant exported telemetry through authorized access. It returns
   counts of a few patterns and cannot prove absence of all sensitive data.
   Record missing sources and coverage; do not publish trace payloads.
4. Report functional, protected access, model evaluation and telemetry
   separately as passed, failed, blocked or unverified. No local comparison
   establishes hosted export, authorization or real-model quality.

The approved isolated synthetic POC may retain synthetic model input/output,
tool definitions or arguments in native diagnostics. This is not permission
for real customer cases or additional content capture. Do not export
credentials, access tokens, consent URLs, claims, payment details, SQL
parameters, or non-synthetic payloads. Restrict telemetry access and retention;
secure private evidence outside Git. Logs and traces require separate review;
the queries cover only the listed App Insights tables.

## December 17 bounded API export evidence

The API source `570667c40fc02db26a75cf65c6dd55aa8785ea77` is deployed with
managed-identity Azure Monitor ingestion; its connection string is a secret
reference, not an inline application setting. See the
[component release record](../deployment/applications.md#december-17-native-summary-candidate).
The exporter reported configured, with no failure or disabled marker during
the observed release window.

One synthetic anonymous protected-case request produced exactly one
`AppRequests` row for its supplied trace ID. The exported `ParentId` matched
the supplied W3C parent, the route was the template `GET /cases/{case_id}`,
and the result was `401`. Query-bearing URL, source, user and session fields
were empty; client IP was zeroed and the role-instance label was
`not-collected`. Properties were limited to `blueprint.request.id`,
`blueprint.agent.version`, `blueprint.deployment.revision`,
`blueprint.case.id`, `blueprint.technical.status` and the service-added
`_MS.ResourceAttributeId`. The inherited service label still contains
`maf-workflow`; this is naming reuse, not evidence that MAF was modified.

The probe placed synthetic canaries in its query, bogus bearer, custom
header, baggage and tracestate. The bounded scan across requests,
dependencies, traces, exceptions, events and metrics found zero canary hits;
console logs also had zero hits. API metric dimensions contained operation,
outcome and bounded service/resource metadata, not case, user or token
dimensions. Ingestion also populated geographic fields; this probe did not
establish their source or end-user attribution.

This proves only that API request's export and inspected privacy surfaces.
It does not by itself prove authenticated-path privacy, cold-scale-down
flushing, or parentage through Responses and hosted graph/tool/effect spans. The exported
technical-status property was `succeeded` on the HTTP `401`; it is not a
business-success assertion. Older native diagnostics expose additional
platform fields, including user identifiers and tool arguments/URLs; their
current authenticated path needs separate inspection under the existing
synthetic-only policy. No raw fields or values are published here.

## December 17 authenticated workflow evidence

Each of Alice's authorized summaries was later submitted once. The order
start returned 503/unknown despite a root-correlated Business `get_order_summary` success;
the platform trace also included a `tools/list` HTTP 500 and JSON-RPC
`-32006`. Independent readback found a native `tool_stage` error before
policy, proposal or review, and zero effects. A local pinned MCP 1.30.0
fixture reproduced propagation of a later `tools/list` 500 after a successful
`tools/call`. This is consistent with the live observations, not proof of
the platform root cause or binary equivalence to the deployed image.

Alice's payment start also returned 503/unknown. Its platform
`get_payment_summary` call returned HTTP 500, error category `unknown` and
RPC `-32006`. Independent database readback found one created, incomplete
case, an acknowledged conversation, unknown start, and a generic
`tool_stage` error before policy or HITL. Both Alice cases had zero decisions,
continuations, actions, ledger entries and effects. The reported
20:13:40–20:17:30 root-and-case-matched exported payment set contained zero
Business read events and zero native payment-call spans; this does not prove that no
physical Business call occurred. Payment denial remains unverified.

Both Alice stored content references joined one-to-one to content records.
The synthetic request keys matched expected types, and selected credential,
email and JWT patterns returned zero matches; the evidence collection did
not persist raw content. These bounded observations do not establish full
privacy. In a bounded payment stream, 146 frames matched both the Azure
Monitor exporter namespace and `Forbidden`; they are not necessarily
distinct events. Explicit numeric 401/403 and known
authentication-exception classes were not observed. Exporter auth mode,
identity, status and root cause remain unverified; this diagnostic does not
establish a missing grant or the payment failure's cause.

Read-only inspection found the intended v6 Toolbox v2 labels, OBO connection
bindings, scopes and endpoints, not evidence of a cross-wire or missing
grant. Generic RPC errors do not reveal nested failures or prove consent.
Use existing private correlation evidence for platform/service-owner
diagnosis; do not replay unknown starts or publish raw trace identifiers.

The signed-in Studio read window exported two
`GET /studio/capabilities` and two `GET /studio/cases` requests, all `200`,
with durations of 96–180 ms. Their deliberately private records do not
identify which browser profile received them; a server `200` is not proof
that Alice's interface became ready. Three associated in-process dependency
records had empty data and bounded metadata targets, with no credential,
identifier, SQL or payload patterns in the inspected classification.

Bob's separately authorized fresh order-summary submission then produced an
actual Business `business.read` trace naming `get_order_summary` with
`blueprint.business.read.outcome=succeeded`. At the deployed source, that
outcome is emitted only after authorization, case binding and the typed
Business result, not from a Pending projection. Independent database
reconciliation found zero decisions, continuations or effects and native
checkpoints through the HITL interrupt.

Recorded parent IDs establish `POST /cases` to `foundry.invoke` to the hosted
`agentsv2 invoke_agent`, and native `POST /mcp` to
`tools/call get_order_summary`. The platform's
`orders___get_order_summary` shares the trace root, but its immediate parent
and some MCP parents were not exported. No `order_resolution.graph` or
`order_resolution.tool` markers were found in the scoped result. Effect
markers are not expected from these pending, undecided cases; their absence
does not diagnose an effect exporter. This is partial distributed
correlation, not a passing strict complete-chain check; timestamps and shared
roots do not fill missing parents.

The scoped order window included 174 API requests, 146 API dependencies,
three hosted requests and the Business success trace. These counts include
Studio polling, not additional workflow submissions. Bounded pattern scans
found no bearer, credential-key or consent-URL matches in those queried
records. A separate revision/window-scoped console scan covered 327 rows
with zero such matches or exporter failures; those console rows are not
individually case-attributed.

The native tool record retains `gen_ai.tool.call.arguments` and a
`_MS.GenAIContentId` reference. Bob's separate payment case also has one
root-correlated Business `get_payment_summary` success after payment-scope,
supervisor-role and case checks. Its exported API-to-hosted and MCP-to-tool
joins have the same missing-parent and graph-marker limits. The scoped
payment records comprised 158 API requests, 143 API dependencies, three
hosted requests and the Business trace; the revision/window console scan
covered 342 rows. The selected credential/consent patterns and exporter
failure counts were zero. There was no case-specific canary in either
authenticated submission.

Each order/payment content reference was safely joined to exactly one
`AppGenAIContent` record by content ID, trace ID and span ID, using server-side
aggregate classification rather than exporting payloads. Both stored
records had exactly one top-level `request` dictionary with exactly
`case_id`, `order_id` and `run_id`; the case ID parsed as a GUID and the other
two values were strings. This matches the deployed typed `ReadRequest`
contract, with no unknown fields. Neither matched the selected bearer,
credential-key, consent-URL, email or JWT patterns. Each matched record's
input/output messages, system instructions, tool definitions, tool-call
result and evaluation explanation were empty. These checks cover only those
two matched records and selected patterns, not all sensitive data.

Table readback reported Analytics plan and 90-day retention. The queried
ARM representation did not return protection status; one supported newer
`2025-02-01` read also omitted it. Protected-table access therefore remains
**unverified**, not presumed enabled or disabled. Successful classification
proves this inspecting principal can read the two records, not who else can.
Microsoft
documents [separate protection for sensitive GenAI content](https://learn.microsoft.com/azure/azure-monitor/app/protect-sensitive-content).
Content references do not mean the underlying arguments were not stored.
The approved synthetic diagnostic policy and anonymous canary result do not
establish full authenticated privacy. Keep raw records and real identifiers
private; do not claim complete telemetry acceptance from bounded scans.

The missing graph/tool markers are not an established native limitation.
The deployed source constructs the runtime with observation enabled and
wraps executed nodes and summary calls in explicit OTel spans. A bounded
search across requests, dependencies, traces, exceptions and events found no
such names or attributes in either case window, including outside the
identified roots. Offline inspection of the pinned Azure Monitor exporter
confirmed that it supports `INTERNAL` spans as in-process dependencies.
AgentServer's privacy settings do not disable those explicit spans.

Platform-generated invocation records do not establish that the hosted
application's AgentServer exporter is configured or delivering. Its actual
process destination, sampler/processors, credentials and export failures
remain the boundary to diagnose. Preserve the supported platform-provided
configuration and Entra ingestion; do not add a competing exporter or place
platform-reserved Application Insights variables in the agent definition.

A bounded supported Foundry logstream read of Bob's existing v6 session
returned HTTP `200`, then `Stopped`, `stream_interrupted` and EOF, with no
stdout/stderr configuration or exporter frames. That stopped-session result
does not establish an absence of export failures. No restart or new
invocation was attempted. Control-plane readback found the selected project's
managed-identity Insights connection points to the exact intended component,
which disables local-key authentication. The configured project identity
already has Monitoring Metrics Publisher at that exact scope. This is not
proof of the credential selected by the hosted process, and no new role is
justified by these observations.

No supported safe process/environment-presence read was identified. The
smallest remaining check is bounded native logstream observation while an
independently authorized session is active, such as a remaining Alice test.
If configuration/export diagnostics are unavailable there, retain the
technical gap and use an explicitly authorized support investigation rather
than guessing a setting, changing reserved variables or adding infrastructure.
See the supported [hosted monitoring](https://learn.microsoft.com/azure/foundry/agents/how-to/manage-hosted-agent#view-logs-and-monitor)
and [platform environment contract](https://learn.microsoft.com/azure/foundry/agents/how-to/configure-hosted-agent-env-variables#review-platform-environment-variables).
