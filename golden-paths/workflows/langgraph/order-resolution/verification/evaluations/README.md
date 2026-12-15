# Synthetic evaluation evidence

These are independent copies of the approved in-repository synthetic
`order-resolution-spec/0.1.0` and `order-resolution-evaluation/0.1.0` datasets.
Qualify every ID with its dataset: evaluation v1 `ORS-007` is an authorized
payment read and `ORS-009` is a denied payment read; scenario v1 `ORS-007`
and `ORS-009` are different workflow cases.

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
matched zero-argument expected tool call. Grading fixtures is not model
evaluation. A configured-model graph capture and native evaluator entry point
remain unimplemented until the actual LangGraph runtime and tool interface are
available; do not claim model or hosted coverage from this comparator.
