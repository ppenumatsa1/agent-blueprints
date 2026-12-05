# MAF maturity mapping

This repository-only map connects the [central maturity catalog](../../factory/maturity/README.md)
to the [MAF workflow blueprint](workflow/README.md) and, where selected, the
[Order Resolution overlay](../../profiles/order-resolution/README.md). The
catalog owns the requirements and applicability rules; the task plan records
the selected scope, revision, authorization, and actual evidence. A missing
required capability or observation is not inapplicable.

The linked tests are candidate checks, not claims that they passed for a
particular revision. Local fixtures do not establish live model, identity,
deployment, independent-human, or production-readiness evidence.

## POC milestones

Use the applicable IDs from [`poc.yaml`](../../factory/maturity/poc.yaml)
for either milestone. Approval and tool controls apply when the capability is
in scope or required by policy; POC 2 is not automatically passed when no
additional capability applies.

| ID | MAF implementation and candidate checks | Evidence boundary or gap |
| --- | --- | --- |
| POC-01 | Select a task-specific plan and applicable gates; the [Order Resolution plan](../../.azure/deployment-plan.md) is one scoped example. | Record the exact candidate, operations and authorizations. A plan or prior approval does not authorize unrelated cloud operations. |
| POC-02 | The blueprint has a [frontend](workflow/frontend/) and [case API](workflow/backend/app/api/routes/cases.py); the [local browser check](workflow/frontend/e2e/local.spec.ts) exercises the signed-out UI. | The signed-out check does not demonstrate an authenticated workflow. Observe the intended interface, outcomes, errors, and applicable accessibility checks. |
| POC-03 | The [native workflow](workflow/backend/app/workflows/workflow.py), [Order Resolution scenarios](../../scenarios/order-resolution/), and [API integration tests](../../profiles/order-resolution/overlay/backend/tests/test_order_resolution_api.py) provide candidate coverage. | Record actual expected-versus-observed results and the exercised application, framework, model, and deployment boundaries; fixture models are not live inference. |
| POC-04 | [Identity validation](workflow/backend/app/infrastructure/identity.py), [case policy](workflow/backend/app/domain/policy.py), and [security tests](workflow/backend/tests/test_security.py) cover protected API boundaries. | Synthetic tokens and local denials do not prove live identity or authorization. Capture the applicable positive and negative boundary observations. |
| POC-05 | Order Resolution's [approval policy](../../profiles/order-resolution/overlay/backend/app/order_resolution/approval_policy.py) and [configuration tests](../../profiles/order-resolution/overlay/backend/tests/test_poc_configuration.py) cover the optional shared mode. | `assigned_reviewer` remains the default. `app_users` requires an explicitly authorized isolated synthetic target, server-side admission, and the legacy self-decision flag disabled. Capture decision, audit, and denial evidence; local tests are not live proof. |
| POC-06 | The [case policy](workflow/backend/app/domain/policy.py), [Order Resolution policy](../../profiles/order-resolution/overlay/backend/app/order_resolution/approval_policy.py), and [security tests](workflow/backend/tests/test_security.py) support strict assigned-reviewer decisions. | Observe separate authenticated actors, an authorized decision, and denied self/unauthorized decisions. Separate accounts alone do not prove separate people or independent oversight. |
| POC-07 | The optional Order Resolution [MAF middleware](../../profiles/order-resolution/overlay/backend/app/order_resolution/tool_middleware.py), [hosted tool authority](../../profiles/order-resolution/overlay/backend/app/order_resolution/hosted_tools.py), and [authority tests](../../profiles/order-resolution/overlay/backend/tests/test_hosted_tool_authority.py) address tool boundaries. | Tool access is opt-in and requires independently verified principal, case, and resource bindings. Actual allowed and denied hosted calls remain separate evidence. |
| POC-08 | The [tool policy](../../profiles/order-resolution/overlay/backend/app/order_resolution/tool_policy.py) and [policy tests](../../profiles/order-resolution/overlay/backend/tests/test_tool_policy.py) define and exercise tool-role decisions. | The policy checks roles only; it does not authenticate the actor or authorize the case or resource. A model no-call is not evidence of an authorization denial. |
| POC-09 | The local [workflow host](workflow/backend/app/workflows/host.py) and [business store](workflow/backend/app/infrastructure/store.py) separate checkpoints from business state; [core tests](workflow/backend/tests/test_core.py) exercise approval, recovery, and replay. | Local synthetic effects do not prove hosted recovery or real downstream idempotency. Verify the selected state, audit, rejection, and effect boundaries. |
| POC-10 | [Telemetry](workflow/backend/app/infrastructure/telemetry.py), [privacy tests](workflow/backend/tests/test_telemetry.py), and the [workflow query](../../profiles/order-resolution/verification/queries/workflow-transaction.kql) support scoped observation. | Local tests and a query do not establish exported trace coverage or privacy. Inspect actual sanitized signals and retain unresolved SDK privacy follow-up [#66](https://github.com/ppenumatsa1/agent-blueprints/issues/66). |
| POC-11 | The [Order Resolution evidence runner](../../profiles/order-resolution/backend/tests/order_resolution_evidence_runner.py) compares observations with canonical cases; the separate [readiness validator](../../readiness/validator.py) handles supported formal targets. | Record the verifier and its independence limits. Local comparisons do not establish trusted provenance or human review; the validator has no `poc` target and does not automatically assess this catalog. |

## Later profiles and generated projects

For Prototype and Production, use the existing
[readiness contract](../../docs/readiness-contract.md) and its
`prototype` and `production_candidate` targets. `customer_validated` remains a
separate human acceptance outcome. The high-level catalog does not replace
those rules or automatically establish any readiness result.

This mapping is outside `workflow/` and is not copied into generated projects.
The [generator](../../scripts/instantiate_maf.py) copies the blueprint and
verification assets into an independent project; it does not import this map or
the maturity catalog at runtime. Select and record the applicable mapping and
evidence in the project or task plan. Automatic catalog enforcement, generated
snapshots, and a `poc` validator target remain separate decisions.
