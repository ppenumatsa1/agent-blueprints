# Synthetic evaluation evidence

These are independent copies of the approved in-repository synthetic
`order-resolution-spec/0.1.0` and `order-resolution-evaluation/0.1.0` datasets.
Qualify every ID with its dataset: evaluation v1 `ORS-007` is an authorized
payment read and `ORS-009` is a denied payment read; scenario v1 `ORS-007`
and `ORS-009` are different workflow cases.

Current bounded results and gaps are recorded only in the
[acceptance table](../../docs/parity-matrix.md#acceptance-tracker).
Commands and expected observations here are not a second acceptance tracker.
Historical scores, protected-tool observations and live business outcomes
must retain their separate dataset, source, environment and evidence scope.

`compare.py` compares observations already captured from the selected runtime;
it does not execute a graph, authenticate an actor, invoke a tool, or evaluate
a model. Prepare a private JSON array of case objects with `id`,
`business_outcome`, and `technical_execution` populated from actual observed
boundaries, not the expected fixture. For evaluation v1 read cases also
include a `protected_read` object containing `invoked`, `tool`,
`authorization`, and integer `projection_calls`; a model no-call is not a
denial. Keep the underlying authorized synthetic observation and evidence
separately. This comparison checks the reported observation, not its
provenance. Input and output belong outside Git.

```powershell
python .\verification\evaluations\compare.py --dataset evaluation-v1 --input $PrivateObservations --output $NewPrivateReport --source $SourceRevision
python .\verification\evaluations\test_compare.py
```

The report lists only supplied cases; missing cases are not a pass. It reports
model quality as unverified. For the selected real-model quality cases
evaluation v1 `ORS-007` and `ORS-010`, require relevance and groundedness
at least 4/5, binary task adherence and tool selection pass, plus an actual
matched zero-argument expected tool call.

## Configured Azure model

`model_quality.py` exercises Azure OpenAI's native Responses API with a real
configured model and structured model judge. It advertises both case-bound
read tools, verifies the actual selected call, and only then supplies the
approved synthetic projection as the tool result. It uses no deployed graph,
trusted business identity, or protected transport. Use `compare.py` with
actual protected boundary observations to verify allow and deny separately.
Do not treat this model fixture lane as evidence of hosted runtime behavior.

Use Python 3.12 and install `model-requirements.txt` in an isolated environment.
Only after explicit authorization for inference, set
`ORDER_RESOLUTION_EVAL_ENDPOINT` to the approved resource's
`https://<resource>.openai.azure.com/openai/v1/` endpoint and set
`ORDER_RESOLUTION_EVAL_MODEL` and `ORDER_RESOLUTION_EVAL_JUDGE` to existing
deployments that support Responses tool calls and structured output,
respectively. The runner uses Microsoft Entra authentication through
`DefaultAzureCredential`. It neither creates evaluation jobs nor deploys
resources, but inference incurs cost:

```powershell
python .\verification\evaluations\model_quality.py --case ORS-007 --case ORS-010 --source $SourceRevision --output $NewPrivateReport --confirm-live
```

Keep the output in a restricted directory outside Git. The report retains
per-dimension status, scores, bounded response IDs, usage when returned,
and wall time, not raw provider messages or credentials. The model judge can
vary across runs; calibrate it before comparison and do not claim independent
judgment when using the same deployment. Incomplete or invalid responses do
not pass. Run without HTTP/SDK debug logging or application content capture.
`store=False` requests stateless Responses handling, not a promise about
platform telemetry or retention. The local mock-transport tests verify SDK
request serialization and scoring logic, not cloud inference.

Failed cases retain the exception type, numeric HTTP error status when available,
and explicitly allowlisted provider error codes and parameter names, including
nested error objects. Other codes or parameters are `unclassified`; absent fields
are null. Provider messages, response bodies, request identifiers and credentials
are not retained. These fields support diagnosis, not an inference of missing
permissions or a claim that any model, tool or business check passed.
