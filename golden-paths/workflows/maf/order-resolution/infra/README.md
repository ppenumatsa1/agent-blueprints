# Order Resolution Azure infrastructure

[`main.bicep`](main.bicep) describes provisioning: public Container Apps and
Foundry, ACR, Entra-only PostgreSQL, managed identities, Key Vault, and Azure
Monitor. It does not build application images, publish a hosted agent, migrate
the database, reconcile directory objects, or switch a Foundry route.

The template requires an explicit resource group name. Omit `appDeployment` to
create the foundation without app images or a hosted endpoint. The foundation
includes the Container Apps environment, not the apps. The `*_PLANNED_FQDN`
outputs are derived names, not observed ingress; the ordinary FQDN outputs are
empty until app deployment. Verify actual ingress afterward. Supplying `appDeployment`
deploys both apps and requires `apiImage`, `webImage`,
`hostedWorkflowEndpoint`, `hostedConversationEndpoint`,
`hostedServicePrincipalId`, `businessAllowedClientIds`, `oboAllowedScopes`,
and `reviewBlueprintScope`. Set `reviewBlueprintScope` to the verified
Blueprint's `api://<client-id>/access_agent` scope and include that exact
value in the comma-separated `oboAllowedScopes` list. Set the top-level
`approvalMode` to `app_users` only for an authorized isolated synthetic POC,
including on redeploy; the default is `assigned_reviewer`.
For a selected hosted summary rollout, set `appDeployment.hostedToolsEnabled`
to `true` after migrations 0010-0012 and their runtime grants are verified.
It enables the existing summary admission and authenticated order-tools mount
together; the default is `false`.
Use reviewed immutable images, verified Foundry endpoints and identity, and
exact approved Business client IDs and OBO scopes. Configure and verify the
API identity's federated credential and the separate Business reader role
before deployment. The Bicep type checks presence, not their meaning.
The azd parameters file provisions only the foundation; it does not deploy apps.

Use the [deployment procedure](../deployment/README.md) and the currently
authorized plan for the selected target. Do not apply subscription provisioning
or teardown against an existing POC as part of an image roll.

## Validate from the Golden Path root

```powershell
.\deployment\azure\validate.ps1
```

Use `deployment\azure\preflight.ps1` to verify the selected Azure CLI context
and resource availability without changing the active subscription. For a
separately authorized provisioning operation, `deployment\azure\what-if.ps1`
previews a reviewed parameter file. Use a new isolated resource group and fresh
Entra application identifiers, never inherited values from another POC. Inspect
the preview for all creates and role assignments before any authorized write.
Application deployment requires concrete images and a real hosted endpoint,
not invented placeholders.

The reverse proxy uses the API's HTTPS ingress in Azure. Database access uses
verified TLS, Entra identities, and explicit runtime grants. The optional
cohosted Business REST/MCP service also needs its own read-only database login;
configure it using the deployment procedure rather than sharing the API login.
Review recovery separately before any rollout: the rollback command restores
images, not routes, database state, or other application settings.
