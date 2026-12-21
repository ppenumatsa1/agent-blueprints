# Knowledge Agent observability and troubleshooting

## Signals and evidence

The web path has an opt-in native SDK client telemetry component. A closed
projection exports selected spans, fixed operation logs and aggregate metrics
through the existing telemetry destination using the web managed identity.
Prompts, answers, tokens as credentials, source values, URLs, identities,
native conversation identifiers, exception bodies and arbitrary attributes
are not part of the approved projection.

The bounded POC stored-read evidence covers 14 question windows: 14 traces,
32 client spans, 32 correlated fixed completed logs, 14 located metric sets
and zero checked privacy/content counters. This is evidence for those
windows, not proof of a server-side Foundry/Search trace, direct UI/native
trace-ID join, actor or deployed-version stamp, per-person/billing usage,
continuous ingestion, retention/access audit, or real error-path behavior.
See K09 in the [acceptance report](../verification/core-acceptance-report.md#result-at-a-glance)
for the exact observation and boundaries.

## Troubleshooting boundaries

| Symptom | Safe interpretation and response |
|---|---|
| Sign-in/consent required | Use the intended target account and approved delegated setup. Do not substitute an app token or broaden grants automatically. |
| Source listing unavailable | Treat as a separate Graph/listing failure. It does not prove Foundry retrieval is denied or unavailable. |
| Agent unavailable | The web path reports a bounded failure and does not automatically retry. Reconcile any uncertain operation before a separately authorized retry. |
| No citation appears | Do not invent a URL or infer that retrieval was denied. Only a validated native annotation/document binding is renderable; the Finance initial-page observation remains unverified. |
| Restricted topic gets a fallback/refusal | This is not by itself proof of native IQ denial. A model refusal, application suppression and unknown whitespace MCP result are not equivalent to a native authorization decision. |
| No telemetry row appears | Absence in a bounded query is not proof that no request occurred or that ingestion is complete. Check the exact query scope/window and report missing evidence as unverified. |
| Health endpoint succeeds | `204` proves liveness only; it does not verify dependencies, identity, model, retrieval or authorization. |

Do not turn troubleshooting into a new acceptance sweep. The December 20
owner closeout stopped runtime implementation and repeated verification.
Preserve existing evidence and use the accepted
[Prototype backlog](delivery-plan.md#prototype-backlog) for any separately
selected future work.

## Operational diagnostics

Diagnostics and the native read probe are separately opt-in and must remain
scoped to an explicitly authorized candidate. Fixed logs may report operation
class/status and bounded categories; they must not contain prompt, response,
token, source or upstream body content. Keep real query results and
resource-specific receipts in the access-controlled handoff, not in this
public repository.

See the [operations guide](operations.md) for configuration and safe recovery,
and [data and state](data-and-state.md) for retention and conversation limits.
