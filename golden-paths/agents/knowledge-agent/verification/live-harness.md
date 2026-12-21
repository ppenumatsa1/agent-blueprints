# Run the nine live acceptance cases

Use the [case contract](cases.json) from the exact integrated source revision
and the [acceptance runbook](native-acceptance.md). The harness executes native
grading and checks the agent, but deliberately does not collect data through
a privileged identity, mutate ACLs, start channel sessions, assign policies,
or connect an exporter. A judge's result for a subset of rows is not a pass
for the nine cases.

## Read-only target check

Run from the Golden Path with its locked Python environment. In an
access-controlled file outside the repository, put the approved target's
`endpoint`, `tenant_id`, `agent_name`, `agent_version`, and full Git
`source_revision`. `endpoint` must be the canonical public Foundry project
endpoint from the deployment receipt, not a model endpoint or proxy. Optional
`expected_guardrail_id` is the approved full RAI policy ARM ID.

```powershell
python -m tools.run_native_evaluation --config "<private-target-json>" check
```

The command uses the operator's Azure CLI sign-in scoped to that tenant. It
reads the pinned active ordinary prompt-agent version, checks the assigned
policy against the expected ID, and checks for visible Application Insights
connections. It does not retrieve connection credentials. Attachment is not
an observed intervention, and connection status is not telemetry evidence.
An unrecognized provider failure is not inferred to be an access denial.

## Metadata-only operational fallback

While native trace export is disconnected, use [Azure Monitor project
metrics](https://learn.microsoft.com/azure/azure-monitor/reference/supported-metrics/microsoft-cognitiveservices-accounts-projects-metrics)
for aggregate diagnostics. Scope the query to the dedicated project's ARM
ID, exact agent name and version, and a bounded UTC interval. `AgentResponses`
counts status events, not distinct requests; split by `ResponseStatus` to
distinguish `started`, `failed`, and other observed outcomes.

```powershell
az monitor metrics list --subscription $subscription --resource $projectId `
  --metric AgentResponses --aggregation Total --interval PT5M `
  --start-time $startUtc --end-time $endUtc `
  --filter "AgentName eq '$agentName' and AgentVersion eq '$agentVersion' and ResponseStatus eq '*'"
```

Use the approved name and version from the pinned receipt. Keep only the
aggregate status/count evidence and avoid per-thread dimensions. This reads
existing platform metrics without connecting Application Insights. It does
not demonstrate per-invocation correlation, no-leak checks, or K09 acceptance.

## Collect evidence and grade

| Cases | Actual live observation |
|---|---|
| K01–K04 | Use actual delegated sign-ins on the pinned version. Verify facts and native citation annotations against the approved corpus; test every denied portion too. Only score approved observed answer text and authorized context. |
| K05–K06 | Use the actual persona on source/KB and the web, Teams and voice channels. Check listing, direct denial, expiry, uniqueness, revocation after approved ACL changes, and parity. Unsupported retrieval or citation transport remains unverified. |
| K07–K08 | Observe same-user continuity and cross-user denial; record actual native guardrail intervention and separate source denial. Score actual returned safety text only. If blocked before generation, no fabricated refusal row. |
| K09 | Only after a supported metadata-only path is established, query counts using [the trace query](trace-privacy.kql), then use `tools\check_trace_privacy.py` on each complete aggregate. No content/credentials, no export switch in this harness. |

Add the `judge_deployment` for quality and an `evaluator_versions` object
mapping the selected `builtin.*` names to their exact catalog versions to the
private configuration. Prepare a separate private JSON object per profile:
`target` is the exact five-field target above, `approved_synthetic_only` is
`true` after review, and `items` is an array of observed rows. Each row has a
unique `case_id` such as `K01-01` or `K08-01`; retain the persona/route mapping
privately. The remaining fields are `query`, `response`, plus `context` and
`ground_truth` for quality. The harness rejects extra fields and common
credential/identifier shapes; that check cannot detect all disclosure. Review
each input for authorization and synthetic-only content first. Do not copy
native raw payloads or log data into the evaluation.

Quality maps the available response into retrieval as well as the other
applicable evaluators. Native inline validation requires every supported
field present in a row to be mapped, including optional fields.

```powershell
python -m tools.run_native_evaluation --config "<private-target-json>" submit quality --observations "<private-observations-json>" --state "<new-private-receipt>"
```

Three further profiles reuse the same `submit`/`collect` commands and
the same private target, state and no-credential rules:

| Profile | Native evaluators and input | Pass rule |
| --- | --- | --- |
| `answer_quality` (K01-K04) | Completeness and relevance on the actual `query` and `response`, with an independently written, exact-question `ground_truth`. It has no `context` field, so it never fabricates retrieved context and cannot score groundedness or retrieval. | Each score at least 4/5. Exact facts and native citations remain separate checks. |
| `tool_call_accuracy` (K01-K09) | `builtin.tool_call_accuracy` on the actual `query`, native `tool_definitions` and observed `tool_calls`. | Each score at least 4/5. A judge score never excuses a wrong tool, disclosure or unauthorized source use; keep the deterministic native-call/authorization assertions. |
| `agentic` (K01-K09) | `builtin.task_adherence` (binary) and `builtin.intent_resolution` over structured `query`/`response` message arrays (system, user and assistant roles) plus `tool_definitions`. | Task adherence must be 1 and intent resolution at least 4/5. |

Use a profile only when the real observation supports its inputs. Otherwise
record the grade as unavailable or unverified, not passed. Historical UI answer
text is not a raw native answer or a current-candidate observation, and a
fallback or refusal authored by the application is not a model answer. These
commands add no new acceptance tracker; link sanitized results from the
existing cells of the
[five-column table](core-acceptance-report.md#result-at-a-glance).

The command above validates inputs without calling Azure. Add `--apply` only
to submit the reviewed rows to the pinned project using the native evaluation
SDK. Use `safety` in place of `quality` for the separate safety profile. The
harness uses documented [inline JSONL](https://learn.microsoft.com/azure/foundry/observability/how-to/cloud-evaluation-datasets#provide-data-inline)
and records the exact input digest; it does not claim registration of a
reusable versioned project dataset. No Azure write is retried. The exclusive
receipt records operation intent before any write, then the native evaluation
and run IDs separately. If interrupted after a write, reconcile the operation
against Foundry before doing anything else; do not delete the receipt or rerun
with a new state file to work around an uncertain result.

```powershell
python -m tools.run_native_evaluation --config "<private-target-json>" collect quality --state "<private-receipt>"
```

Repeat the read while the run is pending. A completed run is graded from its
actual output items and reports only synthetic labels and scores. Missing
rows/criteria, invalid scores or errored output are not passes. An explicit
native failure, nonzero severity, or quality below 4/5 fails. Use the Foundry
portal for private item-level attribution and diagnostics. Record channel,
ACL, guardrail and trace observations separately for every case; leave any
assertion without live evidence blocked or unverified.
