# Operator notes

The infrastructure is an incomplete foundation candidate. Do not deploy it
until the standalone application's runtime contracts and the hosted-agent
probe are available and the selected target, quota, costs, permissions and
what-if are verified. No Cloud resource names, principal IDs, credentials,
connection strings or operational evidence belong in this repository.

Use one authorized cloud-write operator. The operator requires permissions to
create the listed resources and scoped role assignments, plus separately
authorized directory permissions for new application registrations,
federated credentials and delegated grants. Resource-management access does
not establish database, Foundry data-plane or Microsoft Graph access.
Check actual effective permissions rather than assuming a role.

Deployments must use dedicated registrations and identities; never modify
the MAF resource group, its identities, or another existing environment.
Enforce HTTPS, application authentication and authorization on public
endpoints. Configure Toolbox custom MCP and user OBO using the separately
verified Blueprint and least-privilege scopes, and verify both authorized
and denied access. An application or agent endpoint is not ready merely
because infrastructure provisioning succeeded.

For failures, inspect the exact deployment operation and authoritative
resource state before retrying; do not replay an ambiguous create. Preserve
the last known-good image and traffic settings before application changes.
An image rollback does not undo database migrations, identity grants, agent
versions, connections or routing. Any rollback must be separately reviewed
for those boundaries. Never delete resource groups, identities or data as
part of this procedure; teardown needs explicit separate authorization.
