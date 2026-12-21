# Identity boundaries

The intended path is an authenticated user to the web/API, then a Foundry
hosted LangGraph agent and Toolbox custom MCP using delegated on-behalf-of
authorization. The API must validate the user and authorize each operation;
model output and request-body identity claims are not authorization.
The Toolbox connection must use the dedicated Blueprint and exact reviewed
delegated scopes. User consent and denial are actor-, resource- and
environment-specific and need separate evidence.

Studio uses the selected single-tenant SPA registration and MSAL to acquire
an API-audience delegated token. Alice and Bob sign in independently; the
API derives tenant, actor, roles and scopes from the validated JWT, not the
request JSON or a saved checkpoint. The configured `app_users` API admission
requires `Workflow.User` and all three API scopes. The current source denies
Alice's approved decision without `Order.Supervisor` before binding an
intent. A separate live ORS-009 attempt produced an API 403 and denial audit;
its exact role or scope cause was not captured. The delegated
Azure CLI test-client pre-authorization supplies API test authentication,
not persona enrollment, downstream scope grants or tenant-wide consent.

| Boundary | Caller and authority | Verification |
| --- | --- | --- |
| Studio to API | Signed-in user's API-audience token | API validates identity and authorizes the case operation. |
| API to Foundry summary start | Current submitter's OBO token for the exact Blueprint scope | Protected summary start uses that delegated authority, not the workload identity as a substitute. |
| Review and continuation | Current reviewer's fresh delegated API identity; admitted decision intent, then OBO and app-only hosted callback | The API checks current proposal/handle and shared approved-decision `Order.Supervisor` before intent insertion; Toolbox verifies the reviewer for continuation; internal callbacks separately check workload role and exact case/invocation. |
| Runtime to Toolbox and API | Hosted workload identity for its assigned resource | The runtime's token is not itself a human decision; platform caller/session bindings are checked. |
| Application and runtime to PostgreSQL | Independently provisioned database identities | Verified TLS and effective database grants are required separately from Azure identity. |

For either protected summary intent, the initial API-to-Foundry request uses
the authenticated submitter's fresh OBO token for the exact Blueprint
`access_agent` scope. Conversation creation and no-summary starts retain
workload authentication. A later review uses the authenticated reviewer's
fresh OBO token, never the submitter's authority. The hosted container uses
its own MI only to reach Toolbox, retaining the native platform call ID;
Toolbox obtains the downstream delegated Business token.

An order-only source label on a shared Toolbox does not isolate discovery.
After successful `tools/call`, the pinned MCP client validates structured
output by calling `tools/list` in a fresh session; discovery enumerates all
sources on that endpoint. It can therefore require payment/review consent
after an otherwise authorized Business order read.

The Alice/Bob release isolates orders in a separate immutable Toolbox and
pins `TOOLBOX_ORDER_ENDPOINT` with `TOOLBOX_ORDER_SERVER_LABEL=orders`.
That endpoint contains only the order source and its `Orders.Read`
connection, so Alice's order read needs no payment/review consent. The
existing `TOOLBOX_ENDPOINT` and `TOOLBOX_BUSINESS_SERVER_LABEL=business`
retain payment/review delegation. Do not broaden Alice's grants or replace
native SDK result validation with a schema-cache workaround. See the
[order-only provisioning pattern](../deployment/protected-summary-provisioning.md#isolate-order-discovery-without-changing-consent).

Business independently validates the human,
Agent Identity client, tenant, scope, role and case/order association.
Alice retains `Order.Support` and downstream `Orders.Read`; Bob retains
`Order.Supervisor` and the selected order/payment/review scopes. Alice's
observed POC payment denial is at the Toolbox consent boundary: the
[documented `CONSENT_REQUIRED` code `-32006`](https://learn.microsoft.com/azure/foundry/agents/how-to/tools/toolbox#troubleshoot),
not an observed Business role denial. Correlated platform error and
authoritative no-disclosure/zero-projection/decision/effect evidence are
required; absence of a Business span alone is not proof. Separate Entra
`nonInteractiveUser` error `65001` (`AADSTS65001`,
`DelegationDoesNotExist`) corroborated the exact actor, agent client and
Business resource shortly after the Toolbox call. This is temporal
identity/application/resource correlation, not a request-ID match; nested
platform error text and authoritative database counts are separate evidence.

The current UI still shows an unknown-outcome warning and the case remains
created with decision unavailable. Do not replay it. Specific typed,
terminal denial handling and Business-level role-denial testing are
Prototype follow-ups, not additional POC gates. See the
[payment evidence and UX limits](../deployment/protected-summary-provisioning.md#interpret-the-poc-payment-denial-without-broadening-access)
and the exact
[configuration prerequisites](../deployment/applications.md#enable-protected-summaries-without-broadening-persona-access).

API, Business database reader, web and hosted runtime identities have
separate purposes. PostgreSQL uses Entra authentication, independently
provisioned least-privilege roles and verified TLS. Managed identities do not
automatically create PostgreSQL roles, app registrations, federated
credentials, Toolbox connections or grants. Infrastructure declarations alone
do not verify a live identity flow; bounded historical observations and their
limits are in [observability](observability.md).
