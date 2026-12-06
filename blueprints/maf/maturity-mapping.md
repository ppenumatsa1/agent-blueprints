# MAF maturity mapping

This repository-only map connects the [central maturity catalog](../../factory/maturity/README.md)
to the [MAF workflow blueprint](workflow/README.md). It maps generic
requirements to MAF implementation boundaries and candidate checks; it does
not add requirements to the catalog. An application overlay owns its own
business policy, protected resources, authorization, approval mode, and
project-specific evidence.

The linked code and tests are candidates, not claims that they passed for a
particular revision. Local fixtures do not establish live model, identity,
deployment, independent-human, or production-readiness evidence.

## POC milestones

POC 1 is the minimum functional end-to-end workflow and includes every control
required by its scoped application scenario. POC 2 builds on that result and
demonstrates additional capabilities required by the project. Apply relevant
catalog conditions at either milestone; a required capability or observation
cannot be deferred or marked inapplicable just to pass POC 1. See the selected
application overlay for its scenario and policy.

| ID | MAF implementation and candidate checks | Evidence boundary |
| --- | --- | --- |
| POC-01 | Record the selected task scope and checks outside the generated runtime. | A plan or existing authorization is limited to its recorded scope; neither the catalog nor this map grants authority. |
| POC-02 | The [frontend](workflow/frontend/) and [case API](workflow/backend/app/api/routes/cases.py) provide user and service entry points. | Exercise the in-scope interface and its success and failure behavior; a backend fixture does not establish UI behavior. |
| POC-03 | The [native workflow](workflow/backend/app/workflows/workflow.py) and [core tests](workflow/backend/tests/test_core.py) provide candidate execution coverage. | Record the selected scenario's expected and observed outcome, environment, and omitted boundaries. A fixture model is not live inference. |
| POC-04 | [Identity validation](workflow/backend/app/infrastructure/identity.py), [case policy](workflow/backend/app/domain/policy.py), and [security tests](workflow/backend/tests/test_security.py) cover blueprint protected boundaries. | Establish allowed and denied access at each relevant application boundary; synthetic tokens and local denials are not live identity evidence. |
| POC-05 | The native workflow and [core tests](workflow/backend/tests/test_core.py) can exercise workflow pause and decision handling. | The application owns the approval policy and trusted decision authorization. Demonstrate that denied decisions have no protected effect. |
| POC-06 | The blueprint API and [security tests](workflow/backend/tests/test_security.py) support application-specific actor authorization. | Separate actors are required only when the scenario or policy requires them. Distinct accounts alone do not prove separate people or independent oversight. |
| POC-07 | The [tool extension](workflow/backend/app/extensions/tools.py) declares an application-supplied authorization interface; it does not itself authenticate or authorize a tool call. | Implement and test identity controls according to the tool's protected data access and effects. A harmless computation need not have its own identity layer. |
| POC-08 | Tool-specific role policy is supplied by the application; the MAF blueprint does not provide generic role-based tool enforcement. | Where required, add project-level checks for an actual invocation and denial at the boundary; a model no-call is not a denied invocation. |
| POC-09 | The [workflow host](workflow/backend/app/workflows/host.py) and [business store](workflow/backend/app/infrastructure/store.py) separate execution handling from application data. | Verify the application's authoritative state, audit, replay, and effect boundaries where present; local synthetic effects are not hosted recovery evidence. |
| POC-10 | [Telemetry](workflow/backend/app/infrastructure/telemetry.py) and [privacy tests](workflow/backend/tests/test_telemetry.py) provide candidate local checks. | Inspect actual exported signals and state their correlation and privacy coverage; a query or local test does not prove export. |
| POC-11 | The [evidence runner](workflow/backend/tests/evidence_runner.py) compares observations against declared expectations. | Record revision, environment, verifier, results, and independence limits. The readiness validator does not automatically assess the POC catalog. |

## Generated projects and readiness

This mapping is outside `workflow/` and is not copied into generated projects.
The [generator](../../scripts/instantiate_maf.py) creates an independently
buildable project; it does not import this map or the maturity catalog at
runtime.

For MAF blueprint or generator changes, instantiate the default and applicable
profiles outside this checkout. Verify independent builds and applicable
full-stack checks using [CI](../../.github/workflows/ci.yml),
[development](workflow/docs/development.md), and the selected profile guide.

For Prototype and Production, use the existing
[readiness contract](../../docs/readiness-contract.md) and its `prototype` and
`production_candidate` targets. `customer_validated` remains a separate
human-acceptance outcome. The validator has no `poc` target, so this map and
catalog do not establish a formal readiness result. Automatic catalog
enforcement, generated snapshots, and a `poc` validator target remain separate
decisions.
