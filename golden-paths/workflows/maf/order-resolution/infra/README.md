# Order Resolution Azure infrastructure

[`main.bicep`](main.bicep) describes provisioning: public Container Apps and
Foundry, ACR, Entra-only PostgreSQL, managed identities, Key Vault, and Azure
Monitor. It does not build application images, publish a hosted agent, migrate
the database, reconcile directory objects, or switch a Foundry route.

For the existing POC, follow the [deployment procedure](../deployment/README.md)
and [selected plan](../deployment/plan.md). Do not run subscription provisioning
or teardown to roll an existing app.

## Validate from the Golden Path root

```powershell
.\deployment\azure\validate.ps1
```

Use `deployment\azure\preflight.ps1` to verify the selected Azure CLI context
and resource availability without changing the active subscription. For a
separately authorized provisioning operation, `deployment\azure\what-if.ps1`
previews a reviewed parameter file. See each command's parameters; use concrete
images and a real hosted endpoint, not invented placeholders.

The reverse proxy uses the API's HTTPS ingress in Azure. Database access uses
verified TLS, Entra identities, and explicit runtime grants. The optional
cohosted Business REST/MCP service also needs its own read-only database login;
configure it using the deployment procedure rather than sharing the API login.
Review recovery separately before any rollout: the rollback command restores
images, not routes, database state, or other application settings.
