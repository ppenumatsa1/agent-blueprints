# Identity boundaries

The intended path is an authenticated user to the web/API, then a Foundry
hosted LangGraph agent and Toolbox custom MCP using delegated on-behalf-of
authorization. The API must validate the user and authorize each operation;
model output and request-body identity claims are not authorization.
The Toolbox connection must use the dedicated Blueprint and exact reviewed
delegated scopes. User consent and denied access need live verification.

For either protected summary intent, the initial API-to-Foundry request uses
the authenticated submitter's fresh OBO token for the exact Blueprint
`access_agent` scope. Conversation creation and no-summary starts retain
workload authentication. A later review uses the authenticated reviewer's
fresh OBO token, never the submitter's authority. The hosted container uses
its own MI only to reach Toolbox, retaining the native platform call ID;
Toolbox obtains the downstream delegated Business token.

The Alice/Bob release uses an order-only Toolbox source and
`TOOLBOX_ORDER_SERVER_LABEL` so Alice's `Orders.Read` grant does not need
payment/review scopes. The existing `TOOLBOX_BUSINESS_SERVER_LABEL` retains
the payment/review source. Business independently validates the human,
Agent Identity client, tenant, scope, role and case/order association.
Alice retains `Order.Support` (order allowed, payment denied); Bob retains
`Order.Supervisor` (both allowed). See the exact
[configuration prerequisites](../deployment/applications.md#enable-protected-summaries-without-broadening-persona-access).

API, Business database reader, web and hosted runtime identities have
separate purposes. PostgreSQL uses Entra authentication, independently
provisioned least-privilege roles and verified TLS. Managed identities do not
automatically create PostgreSQL roles, app registrations, federated
credentials, Toolbox connections or grants. No live identity flow has been
verified by the infrastructure template alone.
