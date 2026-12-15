# Observability evidence

Use native Foundry, LangChain and Azure OpenTelemetry instrumentation for the
selected runtime; these queries do not configure exporters. API, Responses,
graph, protected tool and effect signals must be verified in the target after
an authorized synthetic invocation. Configuration and local fixtures are not
proof of cloud export. Keep the authoritative case, approval and effect records
separate: successful HTTP or a span is not proof of a business effect.

## Correlation contract

Propagate valid W3C trace context from API through Responses to graph, tool and
effect where supported. Do not propagate untrusted baggage or credentials.
Preserve actual `OperationId`, `Id`, and `ParentId`; use an opaque
`order_resolution.case_id` separately from the trace ID. Independently
invoked resume can use another trace and a real OTel link where available;
never invent parentage. A missing span, broken parent or absent link is an
evidence gap, not an inferred success.

The proposed application span markers are `order_resolution.graph`,
`order_resolution.tool`, and `order_resolution.effect`. Tool spans use bounded
`order_resolution.tool.name` and `order_resolution.tool.outcome` (`allowed`,
`denied`, `failed`); effect spans use
`order_resolution.effect.outcome` (`applied`, `not_applied`, `failed`,
`unknown`). These are an interface for runtime owners, not a claim that the
markers have been implemented or exported.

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
