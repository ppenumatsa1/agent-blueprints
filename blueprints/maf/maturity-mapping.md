# MAF maturity mapping

This repository-only map connects the
[POC](../../factory/maturity/poc.yaml) and
[Prototype](../../factory/maturity/prototype.yaml) policies to the
[MAF workflow blueprint](workflow/README.md). Those policies own the
maturity-specific flows and gates; this map only identifies implementation
boundaries and candidate evidence. An application overlay owns its business
policy, protected resources, authorization, approval mode, and project-specific
acceptance.

The linked code and tests are candidates, not claims that they passed for a
particular revision. Local fixtures do not establish live model, identity,
deployment, independent-human, or production-readiness evidence.

## MAF implementation references

| Area | MAF implementation and candidate checks | Evidence boundary |
| --- | --- | --- |
| Entry and execution | The [frontend](workflow/frontend/), [case API](workflow/backend/app/api/routes/cases.py), [native workflow](workflow/backend/app/workflows/workflow.py), and [core tests](workflow/backend/tests/test_core.py) cover candidate entry, execution, and pause paths. | Backend fixtures do not establish UI behavior or live inference. |
| Identity and decisions | [Identity validation](workflow/backend/app/infrastructure/identity.py), [case policy](workflow/backend/app/domain/policy.py), and [security tests](workflow/backend/tests/test_security.py) cover protected boundaries. The application owns approval and decision authorization. | Denied decisions have no protected effect. Synthetic tokens do not establish live identity evidence. Distinct accounts alone do not prove separate people or independent oversight. |
| Tools | The [tool extension](workflow/backend/app/extensions/tools.py) declares an application-supplied authorization interface; it does not authenticate or authorize a call. | The application enforces applicable identity, access, and effect policy. A model no-call is not a denied invocation. |
| State and effects | The [workflow host](workflow/backend/app/workflows/host.py) and [business store](workflow/backend/app/infrastructure/store.py) separate execution handling from application data. | Local synthetic effects are not hosted recovery evidence. |
| Telemetry | [Telemetry](workflow/backend/app/infrastructure/telemetry.py) and [privacy tests](workflow/backend/tests/test_telemetry.py) provide candidate local checks. | A query or local test does not prove export. |
| Evaluation | The [evidence runner](workflow/backend/tests/evidence_runner.py) compares observations against declared expectations. | Local results are not live or independent-human evidence. |

## Generated projects and readiness

This mapping is outside `workflow/` and is not copied into generated projects.
The [generator](../../scripts/instantiate_maf.py) creates an independently
buildable project; it does not import this map or the maturity catalog at
runtime.

The [contributor workflow](../../AGENTS.md#implement-and-verify),
[CI](../../.github/workflows/ci.yml),
[development guide](workflow/docs/development.md), and selected profile
describe applicable independent build and verification procedures.

The [readiness contract](../../docs/readiness-contract.md) and its validator
retain their formal `prototype`, `production_candidate`, and
`customer_validated` semantics for explicitly applicable scopes. The
validator has no `poc` target; neither this map nor the catalog establishes a
formal readiness result.
