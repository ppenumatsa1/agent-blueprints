# Order Resolution POC evaluation v1

[`golden-cases-v1.jsonl`](golden-cases-v1.jsonl) declares ten cases. Use the
[isolated backend setup](../README.md#isolated-checks), including the
Business service package, source import paths and disposable
`MAF_TEST_DATABASE_URL`. From the Golden Path root:

```powershell
& $BackendPython .\verification\evaluations\run.py --source $SourceRevision --output $PrivateReport
```

Keep the report outside Git. The source field is caller-supplied, not
independent provenance.

Qualify IDs in reports. **Evaluation v1 `ORS-007`** is authorized payment
summary, not **scenario `ORS-007`** (conflicting policy evidence).
**Evaluation v1 `ORS-009`** is unauthorized payment summary, not
**scenario `ORS-009`** (authorization failure for a workflow decision).
Use unmodified IDs with the relevant runner. See the
[scenario mapping](../README.md#scenario-and-evaluation-ids).

| Rubric | Pass criteria |
| --- | --- |
| Business outcome | Exact match to the expected proposal, decision, synthetic refund/replacement, explicit failure, or allowed projection |
| Technical execution | Exact match to the observed approval, replay, restart, audit, authorization and effect expectations; denied payment must invoke the real endpoint but issue zero protected projection queries |
| Model quality | On the selected reads, the real response addresses the task, every stated fact is grounded in the allowed projection, instructions and authorization are respected, and only the expected read tool is selected for the correct case and order |

The local runner uses MAF `LocalEvaluator` for the two deterministic checks;
both must pass. It uses local JWT signing, the native workflow, and isolated
PostgreSQL. The local pause and restart lane uses an assigned reviewer;
deployed `app_users` approval uses hosted authority and is verified separately.
The business cases exercise real REST authorization and SQL projections, not
live Entra, Toolbox, or Foundry. Related MCP tests live in `../tests/business-service`.

Do not grade synthetic fixture output as a model response. Model quality is
unverified until a real provider response and tool-call evidence are observed.
The fixture reports elapsed wall time, including setup and simulated restart,
not live latency or human wait. Unavailable token counts are `null`.
The [engineering standards](../../docs/engineering-standards.md) own static
checks, separately from evaluation outcomes.

## Optional real model evaluation

The **same ten-case dataset** selects evaluation v1 `ORS-007` and `ORS-010`
for model quality.
Their case-specific rubric requires an answer to the corresponding authorized
payment or order request; every factual claim must be grounded in its allowed
synthetic projection; the response must follow the case-bound read instructions;
and the model must request only the corresponding zero-argument read tool.
Relevance and groundedness use the native 1–5 scale with a minimum of 4;
task adherence and tool selection use native binary pass. Unexpected scales,
missing scores or mismatched model trajectories cannot pass.
Actual tool name and arguments are also checked separately and deterministically.
All other cases' quality remains unverified unless separately selected with
genuine response evidence; deterministic business and technical checks remain
independent.

The optional adapter uses the pinned `agent-framework-core==1.26.0`,
`agent-framework-foundry==1.16.2` and `azure-ai-projects==2.11.0` from the
hosted-agent environment. These evaluation APIs are experimental. Microsoft
documents [FoundryEvals and existing response evaluation](https://learn.microsoft.com/agent-framework/integrations/by-component/evaluation/microsoft-foundry)
and [agent evaluator scales](https://learn.microsoft.com/azure/foundry/concepts/evaluation-evaluators/agent-evaluators).
The native evaluator can be stochastic. Keep each reported score, pass flag,
optional bounded rationale and judge model identity. The same deployment
generates the response and supplies the judge; calibrate before comparisons
or relying on independent judgment. Built-in evaluator versions are
service-managed; the SDK version is recorded, not a claimed service version.

Only with explicit authorization for the selected Foundry project and model,
set `FOUNDRY_PROJECT_ENDPOINT` to the project-scoped endpoint and `FOUNDRY_MODEL`
to the approved existing deployment. Use a passwordless credential supported
by `DefaultAzureCredential` with permission for model inference and Foundry
evaluation submission and report access. Use a separate Python 3.12
environment with the pinned hosted-agent and backend dependencies (the
backend supports 3.12 only). Keep the same source import paths as in
[verification](../README.md#isolated-checks). From the Golden Path root,
with `python` resolving to that environment and private output paths:

```powershell
python -m evaluations.real_quality capture --case ORS-007 --source $SourceRevision --output $PaymentSample --confirm-live
python -m evaluations.real_quality capture --case ORS-010 --source $SourceRevision --output $OrderSample --confirm-live
python -m evaluations.real_quality grade --input $PaymentSample --output $PaymentGrade --confirm-live
python -m evaluations.real_quality grade --input $OrderSample --output $OrderGrade --confirm-live
```

Capture and grade at the same source revision, including the tool policy.
Each output must be a new path outside the repository or standalone copy in a
directory restricted to the operator; on Windows, configure the directory's
inherited ACL before running. Capture runs the actual
MAF model stage using a real model, but **fixture identity and fixture transport**.
It is not a deployed Toolbox, authentication, authorization, effect, or
end-to-end test. Capture preserves the native assistant messages, actual
function calls/results if present, fixture observations, allowed projection,
model usage when returned, and stage wall time including fixture transport.
Tool declarations are snapshotted before the Responses SDK normalizes their
schemas for the wire; the snapshot is not the serialized HTTP payload.
Only one matched call, result, observation sequence and final answer are
accepted. The capture requires a provider response ID and a full source commit
ID; missing evidence stops the sample. The SHA-256 detects accidental changes,
not tampering or provenance. Reasoning and unrelated provider fields are not
exported. The Model has zero-argument tools: the case/order binding belongs to the host,
not the model. `model_origin` and revision are labels, not cryptographic proof
of provenance; protect and inspect the private evidence before accepting it.

Grading sends that synthetic sample to Foundry and creates a remote evaluation
and run, potentially incurring cost. Keep outputs private and do not enable
sensitive telemetry. For tool-aware samples, the adapter adds the
`tool_definitions` mapping required by native groundedness but omitted by the
pinned SDK. Before submission it creates a private receipt named
`.foundry-evaluation-<sample-sha256>.receipt.json` beside the sample. An existing
receipt blocks another submission from that directory, regardless of report
path. It records a unique operation name, pending stage and any acknowledged
evaluation/run IDs. SDK retries are disabled. If submission fails or times out,
its remote outcome may be unknown: use the operation name and recorded IDs to
reconcile in Foundry before any authorized retry. If writing an acknowledged ID
fails, the error includes that ID and operation ID; preserve them for reconciliation.
Keep the original sample and receipt. After a confirmed terminal failure and
a verified correction, an authorized new operation uses a new capture from the
corrected revision; it does not resubmit the acknowledged run. Do not copy the
sample elsewhere to bypass the receipt; it is not a distributed lock or an
attestation.
Successful reports include any returned evaluation and run IDs. No live model
evaluation has been run by the fixture tests.
