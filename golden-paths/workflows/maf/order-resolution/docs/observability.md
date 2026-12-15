# Observability

Use traces to explain an invocation and the case store to establish its
business outcome. A failed export is not a failed workflow; a transport
success is not a successful tool, approval, or effect.

## Signals and their owners

| Surface | Implemented signals | What the signal does not establish |
| --- | --- | --- |
| FastAPI | Structured operation logs and manual OpenTelemetry request spans and selected workflow, database and `identity.obo` operations. Server-generated `X-Correlation-ID` correlates request logs; case correlation is separate. Metrics include `blueprint.operations`, `blueprint.operation.duration`, `blueprint.model.tokens`, `blueprint.retries`, and `blueprint.outcomes` where observed, with bounded dimensions. | One request ID is not a case key or an authorization grant. Unavailable model usage, including cached-token counts, is not zero. |
| Foundry hosted MAF | AgentServer Responses create-span hook supplies an app-owned `invoke_agent` anchor. Native MAF instrumentation reports workflow/executor, model and tool spans; application phase and `workflow.stage.*` markers report authorization, policy/proposal, approval, effect and persistence. Hosted HTTP/SDK dependency instrumentation and bounded callback labels report selected transport operations. | Native platform/SDK spans are distinct from app-owned signals. The pinned Azure Projects Responses instrumentor is disabled in the hosted process; intentional SDK suppression is not evidence that the platform emitted nothing. |
| Business MCP | Cohosted FastMCP `business.read` span event with the allowlisted tool and `blueprint.business.read.outcome`; logs classify denial/failure without printing the JWT or projection. `succeeded` means a valid order/payment projection was produced before MCP serialization. | A successful HTTP status can carry a tool denial/failure. This read marker does not cover review or cancellation. Do not assume standalone Business export or full dependency coverage. |
| PostgreSQL → Studio | Authorized history and activity APIs expose bounded committed case, decision, effect, stage and tool observations. The optional activity stream and AG-UI observer describe durable/read-only presentation progress. | Browser connection lifecycle is not workflow execution. Committed observation position is not a checkpoint or a tracing span, and an incomplete observation batch does not by itself prove business failure. |

See [API telemetry](../backend/app/infrastructure/telemetry.py),
[HTTP middleware](../backend/app/api/middleware.py),
[stage signals](../backend/app/order_resolution/observability.py),
[hosted instrumentation](../hosted-agent/src/order_resolution_hosted/host.py),
[Responses span hook](../hosted-agent/src/order_resolution_hosted/observability.py),
[Business MCP](../business-service/src/business_service/mcp_server.py), and
[durable event writes](../backend/app/order_resolution/events.py).

## Correlation and destinations

- FastAPI extracts only valid W3C `traceparent`, not client baggage or
  `tracestate`. It returns `traceparent` when available. The API's Foundry
  client injects trace context into outbound requests; hosted instrumentation
  and callback spans report actual observed dependencies. Independently
  invoked start and resume can be linked across workflow phases; do not
  treat an OpenTelemetry link as an actual parent or assume one operation
  ID spans the approval wait.
- `TELEMETRY_MODE=local` is the API default: structured process output and
  local/in-memory instrumentation, not export to a collector. With Compose,
  use `docker compose logs api`; the web service disables access logging.
  Local fixtures can assert shape, redaction, links and exporter failure
  handling, not cloud ingestion.
- `TELEMETRY_MODE=azure-monitor` explicitly enables API trace and metric
  export using the configured `APPLICATIONINSIGHTS_CONNECTION_STRING`;
  `AZURE_CLIENT_ID` selects a managed-identity credential when supplied.
  Keep the connection setting out of logs and artifacts. Metrics use a
  periodic reader (`OTEL_METRIC_EXPORT_INTERVAL` in milliseconds).
  Configuration or initialization failure fails startup. Later instrumentation,
  export or flush failures emit fixed diagnostic signals without rerunning
  the action or changing its result; some telemetry may be lost. The
  exporter disables offline storage, Statsbeat, SDK statistics, and remote
  SDK configuration. The API exporter drops native FastAPI spans in favor
  of its own request span and removes selected FastMCP attributes. That
  filtering does not establish blanket sanitization of third-party events
  or status descriptions.
- The [observability Bicep](../infra/modules/observability.bicep) provisions
  Log Analytics and workspace-based Application Insights with explicit
  retention and daily quota. The checked-in templates enable public
  network ingestion/query endpoints and disable Application Insights local
  authentication; the endpoint settings are not anonymous access, nor
  proof of reachable or authorized ingestion. Container environment logs
  are [configured separately](../infra/modules/container-environment.bicep).
  The API exporter, hosted AgentServer export and platform-owned Foundry
  telemetry are separate; confirm each selected producer in the actual
  target. Do not infer export from configured resources, local logs or
  a missing query result.

## Synthetic Azure POC telemetry

For the selected isolated synthetic POC, native Foundry/MAF diagnostics
may retain approved synthetic model input/output, tool definitions or
arguments, and request identifiers. This is not permission to enable
additional content capture or process customer data. Application-owned
instrumentation leaves message/content and HTTP header capture disabled;
do not add tokens, credentials, claims, payment details, SQL parameters,
raw tool payloads or exception messages. Protect access to both logs and
traces; publish only sanitized observations. This guidance does not initiate
a wider privacy investigation, establish full exported privacy, or
override the selected [POC policy](../../../../../factory/maturity/poc.yaml).

When telemetry is selected, use an authorized synthetic invocation with a
predeclared outcome and record the source, environment, and affected
deployed revision or image digest when observed or required:

1. Record the authoritative case/decision/effect outcome separately.
   Determine the observed operation/trace ID and a narrow UTC invocation
   window from the response/log or the corresponding trace in the selected
   workspace. Keep diagnostic and business identifiers distinct.
2. Set `operationId`, `windowStart`, and `windowEnd` in
   [workflow-transaction.kql](../verification/queries/workflow-transaction.kql)
   and run it in that Log Analytics workspace. An empty operation ID
   intentionally produces no rows. The scoped union of `AppRequests`
   and `AppDependencies` retains actual `Id`/`ParentId`, `AppRoleName` and
   every matching row; priority sorts workflow markers, useful parents,
   failures (including 4xx/5xx), retries and dependencies at least 1 s.
   It neither samples nor redacts records, and it does not query logs or
   metrics. Check each independent operation ID if a continuation starts
   another trace.
3. Compare the expected API, hosted and downstream signals with what
   actually arrived, including denial/failure when selected. Verify
   exported metrics separately if required. Record missing parents,
   missing signals or incomplete coverage as gaps, not successes. Report
   telemetry separately from functional, evaluation and security evidence
   as `passed`, `failed`, `blocked`, or `unverified`.

Use [testing and verification](../verification/README.md) for repeatable fixture checks.
Historical evidence, another deployed revision, a local test or a synthetic
sample with no observed protected tool call cannot establish current live
coverage.

## Troubleshooting

| Symptom | Inspect first |
| --- | --- |
| Missing request or workflow span | Correct workspace, role, operation ID and UTC bounds; producer/exporter configuration, credentials and actual ingestion. Consider intentional suppression, sampling, quota, and a separate continuation trace. |
| `telemetry.export` / `telemetry.metric_export` failure | Authorized exporter health and ingestion in the affected target. Treat lost data as a gap rather than retrying the workflow. |
| `telemetry.instrumentation` failure | Inspect SDK health and sanitized process logs. The operation can still run once; context or child signals may be missing. |
| HTTP success but no protected result | Look for the Business tool outcome and authoritative case state. A model declining to invoke a tool is not a verified permission denial. |
| Approval, effect, or checkpoint remains unclear | Use the original case and [recovery guidance](data-and-state.md#transactions-concurrency-and-recovery). Do not infer success or repeat writes from telemetry alone. |
