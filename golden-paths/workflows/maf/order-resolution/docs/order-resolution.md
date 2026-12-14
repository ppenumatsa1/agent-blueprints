# Order Resolution runtime and permissions

The [Golden Path](../README.md) owns the API, SPA, hosted runtime, and Business
service. The [deployment plan](../deployment/plan.md) selects the current POC
lane; this document explains its boundaries without selecting more operations.

| Boundary | Responsibility |
| --- | --- |
| FastAPI | Entra admission, case access, deterministic policy, approval and effect state |
| Foundry hosted MAF | Workflow execution and continuation; bounded model and delegated tool calls |
| Business REST/MCP | Shared authorization and case-bound order and payment projections |
| PostgreSQL | Durable cases, decisions, audit, idempotency and checkpoint state |

## Permissioned read-tool increment

Users can request an order or payment summary. That choice is input, not a
grant, and does not change refund, replacement, approval, or recovery rules.
The workload and the authenticated human are different authorities. The
selected native Toolbox lane uses a delegated token for the Business resource;
the Business service independently checks tenant, audience, app, scopes, roles,
and the case-to-order binding. The model cannot choose credentials or expand
resource access. See the [Business service](../business-service/README.md) for
the REST and MCP contract.

| Synthetic actor | Workflow admission | Order summary | Payment summary |
| --- | --- | --- | --- |
| Alice (`Order.Support`) | `Workflow.User` | Allow when case-bound | Deny |
| Bob (`Order.Supervisor`) | `Workflow.User` | Allow when case-bound | Allow when case-bound |
| Admitted user without a tool role | `Workflow.User` | Deny | Deny |

Tool roles do not grant approval. A refused or absent tool invocation is not a
verified denial. A protected denial must disclose no projection and have no
protected effect. Use synthetic data only, with no real payment details.
For `app_users` cases, an admitted same-tenant user with `Workflow.User` and
the required read scope and role can access the associated projection even
when they are not the case owner; the case-to-order association is still
enforced. Payment reads require `Payments.Read` and `Order.Supervisor`.

The Business service uses a separate passwordless database login in the same
database, limited to named read tables and read-only transactions. It neither
owns the schema nor shares the workflow writer's credentials. The
[deployment procedure](../deployment/README.md) describes scoped grants.

## Decisions and recovery

The selected `app_users` lane lets an authorized user submit and review when
the case and server-side policy permit it. The assigned-reviewer lane instead
checks the assigned actor. Do not switch lanes to bypass a decision failure.
`app_users` does not require the reviewer to differ from the submitter: both
same-user and separately authorized cross-user decisions are permitted. A
successful cross-user case does not prove separation is enforced.
Hosted approval verifies fresh delegated authority before restoring the exact
checkpoint; a lost response is not permission to repeat the business effect.
The approval and rejection regression cases verify one and zero effects,
respectively. Preserve the running route and decision bindings during updates.

For checkpoint-backed review, enable `OBO_ENABLED`, configure
`OBO_MANAGED_IDENTITY_CLIENT_ID`, and include the exact Foundry scope in
`OBO_ALLOWED_SCOPES`. The Foundry endpoint's `AgentBlueprint` scheme must
validate the tenant, blueprint audience, exact API caller, and `access_agent`
scope; retain the separate `Entra` scheme for the workload path. For the
shared synthetic POC, remove the temporary single-user `allowed_principals`
key entirely; setting it to an empty list denies all principals. API admission
and case-level authorization remain required.

Assign roles under the Order Resolution API enterprise application's **Users
and groups** in Entra. In `app_users` mode, admission requires `Workflow.User`
and the delegated `workflow.read`, `workflow.write`, and `workflow.approve`
scopes. Review requires two separate delegated grants covering the reviewer:

| Delegated client | Resource | Required scope |
| --- | --- | --- |
| Order Resolution API | Foundry agent blueprint | `access_agent` |
| Toolbox agent identity | Order Resolution Business API | `workflow.approve`; also `Payments.Read` for approval |

Consent for one client/resource pair does not cover the other or assign app
roles. High-risk approval also requires `Order.Supervisor` at the Business
API. The order-summary start uses the workload identity, so successful
submission does not establish a reviewer's delegated access.

Payment-summary starts instead use the authenticated submitter's Blueprint
OBO token so the `AgentOnBehalfOfUser` Business connection receives a human
authority. The API prebinds the case and business conversation before dispatch.
The native response is fresh, synchronous and stored, without attaching a
workload-owned Responses conversation; storage is required for native pause
and checkpoint publication. Approval continues through the existing fresh
delegated checkpoint-review path. Credentials remain request-local, and the
existing durable start operation prevents a second submission after an
acknowledged start. Ordinary and order-summary submissions retain their
existing start paths.

The declarative [Business Toolbox](../azure.yaml) exposes the exact review
and payment tools. Its immutable version must be pinned explicitly by a
dependent hosted publication; updating a Toolbox default does not update
an existing hosted version. The [deployment procedure](../deployment/README.md#delegated-business-toolbox)
describes the reproducible update.

### Optional generic development reviewer

The current shared-user POC does not need a new reviewer. For a plan that
selects the assigned-reviewer lane, prefer an existing authorized synthetic
identity and assign only the API's existing `Workflow.Approver` role. The
[reviewer tool](../deployment/identity/reconcile_reviewer.py) provides a
credential-free preview (`--enable`), connected inspection, and an explicit
apply mode; use `--help` and verify its scope before any authorized change.
Keep existing sign-in, MFA and consent boundaries. Two accounts operated by
one person do not demonstrate independent human oversight.

## Verification and telemetry

Use the [ten-case evaluation](../verification/evaluations/README.md) for
deterministic local business and technical facts. Use
[verification scenarios](../verification/scenarios/order-resolution/)
for functional regression; do not count those as extra evaluation cases.
Live Entra, Toolbox, Foundry model behavior and telemetry export need separate
evidence from the selected deployed revision.

Use the [transaction query](../verification/queries/workflow-transaction.kql)
and versioned event contract to correlate sanitized API, workflow, and
dependency evidence. Do not capture tokens, SQL parameters, raw payment data
or tool payloads in reports. For prior decisions and observations, consult
the [Factory change history](../../../../../factory/docs/issues-fixes-changes.md);
historical evidence does not qualify the current deployment.
