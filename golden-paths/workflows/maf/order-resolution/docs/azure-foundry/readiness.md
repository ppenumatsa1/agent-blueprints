# Order Resolution verification and readiness

The approved task plan selects synthetic POC scenarios, operations, and
evidence. The [deployment record](../../deployment/plan.md) retains historical
results but does not select new work. Follow the
[deployment procedure](../../deployment/README.md) for the existing Azure
environment. The POC policy applies; a formal production assessment or
Prototype-only controls are not automatically selected.

## Local and CI verification

From the Golden Path root, follow the
[independent build and frontend checks](../../README.md#verify-changes).
The repository's [CI workflow](../../../../../../.github/workflows/ci.yml)
defines locked backend and Business dependencies, isolated PostgreSQL,
application regressions, frontend checks, and browser fixtures.
Run the [ten-case POC evaluation](../../verification/evaluations/README.md)
only against a disposable database. None of these fixtures proves live Entra,
Foundry, delegated authorization, or model behavior.

## Azure evidence

For selected live cases, record the exact source, environment, running
revisions, identities and expected versus observed outcomes. Verify
authorization and business effects at their real boundaries. A model no-call
is not an authorization denial; a completed case alone does not establish
checkpoint recovery or idempotency. Do not replay ambiguous operations.

Use the [transaction query](../../verification/queries/workflow-transaction.kql)
to correlate selected request, workflow and dependency spans. Record missing
correlation and telemetry privacy limitations. Keep tokens, synthetic case
details and other private evidence outside Git.

The [Factory readiness contract](../../../../../../factory/docs/readiness-contract.md)
applies when a formal readiness assessment is selected or otherwise required;
it does not itself authorize a deployment. Historical workstream results and
local fixtures do not qualify the current Azure revision.
