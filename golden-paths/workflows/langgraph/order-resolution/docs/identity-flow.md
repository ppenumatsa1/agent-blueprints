# Identity boundaries

The intended path is an authenticated user to the web/API, then a Foundry
hosted LangGraph agent and Toolbox custom MCP using delegated on-behalf-of
authorization. The API must validate the user and authorize each operation;
model output and request-body identity claims are not authorization.
The Toolbox connection must use the dedicated Blueprint and exact reviewed
delegated scopes. User consent and denied access need live verification.

API, Business database reader, web and hosted runtime identities have
separate purposes. PostgreSQL uses Entra authentication, independently
provisioned least-privilege roles and verified TLS. Managed identities do not
automatically create PostgreSQL roles, app registrations, federated
credentials, Toolbox connections or grants. No live identity flow has been
verified by the infrastructure template alone.
