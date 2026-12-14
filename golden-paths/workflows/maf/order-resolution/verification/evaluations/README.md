# Order Resolution POC evaluation v1

[`golden-cases-v1.jsonl`](golden-cases-v1.jsonl) declares ten cases. From the
Golden Path, use the backend Python environment with the Business service
package installed, put `backend`, `verification`, and `hosted-agent/src` on
`PYTHONPATH`, and set `MAF_TEST_DATABASE_URL` to a **disposable** PostgreSQL
database. Run:

```text
python verification/evaluations/run.py --source <revision> --output <private-report.json>
```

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
The [development checks](../../docs/development.md#static-checks) lint, format
and analyze this runner separately from the evaluation outcomes.
