# LangGraph Order Resolution verification

The selected plan and maturity policy determine cases, checks and evidence.
This index describes existing checks, not authorization or a new gate. A
local or CI pass does not establish a deployed revision's behavior.

## Owner-led manual acceptance

Use the [manual testing guide](manual-testing.md) only for separately
authorized synthetic cases and identities. The guide is a procedure, not
proof that a case ran. The [single acceptance tracker](../docs/parity-matrix.md#acceptance-tracker)
records the nine scenario outcomes, evidence limits and Prototype deferrals.
The owner has closed the current testing window; do not replay unknown cases.

## Evidence boundaries

| Area | Isolated or CI | Selected live evidence |
| --- | --- | --- |
| Business | Fixtures compare application behavior with synthetic scenarios. | Observe the actual decision, authoritative effect or absence of effect. |
| Technical and security | Synthetic API, role, native checkpoint, process-recovery and browser fixtures test bounded interfaces. | Observe the actual authorization boundary and durable state. An absent tool call is not a denial; a success response is not an effect. |
| Model and tools | [Evaluation fixtures](evaluations/README.md) compare supplied observations and can exercise a configured model with synthetic tool results. | Deployed model, tool and authorization claims require their own observed evidence; a fixture judge is not an independent hosted proof. |
| Deployment and telemetry | Bicep, image builds and [telemetry tooling](telemetry/) check structure and local behavior. | Record the serving revision, observed routing and actual exported signals; disclose missing correlation, identity and provenance. |

## Scenario and evaluation namespaces

The [scenario-v1 dataset](evaluations/scenario-cases-v1.json) and
[evaluation-v1 dataset](evaluations/golden-cases-v1.jsonl) are distinct.
Scenario `ORS-007` is conflicting policy evidence and scenario `ORS-009`
is reviewer denial. Evaluation `ORS-007` is an authorized payment read and
evaluation `ORS-009` is a denied payment read. Qualify IDs by dataset and
never infer a live denial from a fixture or a model no-call.

## Isolated checks

Use a project copy, synthetic inputs and a disposable PostgreSQL 17 database,
not shared or production data. The [offline guide](../docs/offline-synthetic-tests.md)
and [development guide](../docs/development.md#local-checks) own runnable
commands and prerequisites. The [hosted fixture guide](tests/hosted/README.md)
explains seeded delegation and the hard-kill recovery boundary. Separate
[Studio browser fixtures](../docs/development.md#ci-coverage-and-evidence)
from live signed-in checks. See [engineering practices](../docs/engineering-standards.md#check-ownership)
for the exact enforcing CI jobs and their diagnostic limitations.

## Live evidence and gaps

Use the [deployment index](../deployment/README.md) and
[operations guide](../deployment/operations.md) for selected, authorized
operations. Report functional, protected-boundary, evaluation and telemetry
results separately, with source, environment and observed revision or digest
where known. The [acceptance tracker](../docs/parity-matrix.md#acceptance-tracker)
distinguishes local recovery from the deferred exact live fault window,
authorization denial from its unproven cause, and partial telemetry from a
complete trace. Private case IDs, raw evidence, credentials and tokens stay
outside Git.
