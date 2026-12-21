# Isolated hosted identity and publication contract

The inert bootstrap mode described here was integrated at `4a8a57f`. Use the
[isolated deployment runbook](../deployment/README.md) for foundation and image
operations. This contract does not authorize Azure or directory writes. The
authorized Azure operator owns those operations. Keep actual IDs, endpoints,
credentials and evidence in the private operator record. The accepted MAF
flow establishes the two-hop pattern, not consent or permission for these new
LangGraph principals.

This is a provisioning/publication contract, not a current deployment or
acceptance report. The dated pilot configuration and unverified first-create
properties below retain their original scope. Later application/hosted
releases and bounded runtime observations are in the
[release record](../deployment/applications.md#december-20-evidence-boundary)
and [single acceptance table](parity-matrix.md#acceptance-tracker).
The reviewed API correction was later released and a fresh ORS-009 attempt
produced a live API denial; the precise cause remains unverified.
No new publication or live test is authorized by this documentation alignment.

## 1. Prepare the isolated app and database boundary

1. Register a single-tenant SPA and API. Put only the exact deployed redirect
   URI on the SPA (`spa.redirectUris`, no secret). Use a v2 API access token
   resource with identifier `api://<api-client-id>`; expose delegated
   `workflow.read`, `workflow.write`, and `workflow.approve`. Declare only
   those permissions on the SPA for the selected operations. Build with
   `VITE_ENTRA_TENANT_ID`, `VITE_ENTRA_SPA_CLIENT_ID` and
   `VITE_ENTRA_API_APP_ID_URI`; route API traffic to its explicit HTTPS origin.
   Set API `CORS_ORIGINS` to
   the exact SPA origin. The application, not Container Apps Easy Auth, owns
   API JWT checks. Verify issuer, audience, tenant, human actor and policy
   using the actual token type expected by each service without collecting tokens.
2. Attach the foundation API UAMI to the API app. On the **API app
   registration**, configure a
   [federated identity credential](https://learn.microsoft.com/en-us/entra/workload-id/workload-identity-federation-config-app-trust-managed-identity):
   issuer `https://login.microsoftonline.com/<tenant-id>/v2.0`,
   subject = API UAMI **principal/object ID**, audiences =
   `["api://AzureADTokenExchange"]`. Set the UAMI **client ID** in
   `API_MANAGED_IDENTITY_CLIENT_ID` and `OBO_MANAGED_IDENTITY_CLIENT_ID`.
   The API requests `api://AzureADTokenExchange/.default` for its client
   assertion; no `ENTRA_API_CLIENT_SECRET` in this lane.
3. Use the Business resource matching the selected deployment. For standalone
   Business, register a separate single-tenant v2 API with
   `api://<business-client-id>`, set `BUSINESS_AUDIENCE` to its client UUID and
   `BUSINESS_RESOURCE_URL` to the Business HTTPS origin; Toolbox target is
   `<business-origin>/mcp`. The supported cohosted composition instead uses
   the API registration and token audience, `BUSINESS_RESOURCE_URL` =
   `<api-origin>/api/business`, MCP target = `<api-origin>/api/business/mcp`,
   and `ORDER_RESOLUTION_NATIVE_BUSINESS_ENABLED=true`. Do not mix the
   standalone audience with the cohosted route. In either case verify exact
   `BUSINESS_ALLOWED_HOSTS`, intended origins and dedicated reader UAMI
   (`BUSINESS_DATABASE_MI_CLIENT_ID`). At hosted activation, set
   `BUSINESS_ALLOWED_CLIENT_IDS` to the authorized AgentIdentity client UUID
   independently matched across authoritative identity readbacks as the exact
   expected delegated `azp`, not a principal object ID, Blueprint app ID or
   guessed runtime UAMI client ID. This is a configuration candidate; it does
   not establish what a live delegated token contains.
4. Read back the running PostgreSQL server, approved egress and actual FQDN.
   The Entra administrator maps API writer and Business reader independently
   to database roles by their verified principal IDs. In the current isolated
   pilot, the actual Foundry agent instance `AgentIdentity` has been mapped
   directly to a PostgreSQL `service` principal by object ID; the operator
   verified the mapping and least-privilege catalog grants. This does not
   establish hosted token issuance, TLS, checkpoint CRUD or denial of Business
   data access. These remain separate live checks. The group mapping below is
   a documented alternative, not the current pilot configuration.
   Use TLS `verify-full` and refreshing Entra tokens for
   `https://ossrdbms-aad.database.windows.net/.default`. The API owner applies
   the integrated application migrations through `0014` with a separate
   migration principal. Grant the Business role only `CONNECT`, schema
   `USAGE`, and `SELECT` for selected
   [queries](../business-service/src/business_service/database.py): `wf_cases`,
   `order_resolution_proposals`, `order_resolution_hosted_decision_intents`,
   `order_resolution_hosted_bindings`, `order_demo_case_orders`,
   `order_demo_payments`, and for order reads `order_demo_orders` and
   `order_demo_customers`. No writes. Verify SQL privilege with the deployed
   reader identity; a successful login is not enough.
   Give the writer only application-operation privileges.
5. In a separate checkpoint database (no application-table access), use
  the exact image's `AsyncPostgresSaver.setup()` with a migration principal
  on an autocommit connection. Bind the runtime's mapped login to the schema
  search path where setup created the tables. Grant `CONNECT`, schema
  `USAGE`, and the saver reads and upserts: `SELECT` on `checkpoints`,
  `checkpoint_blobs`, and `checkpoint_writes`; `INSERT` on all three;
  `UPDATE` on `checkpoints` and `checkpoint_writes`. Keep migration-table
  access with the migration principal. Do not grant runtime DDL, ownership,
  checkpoint deletion or application-table access.
   Verify these operations with the actual agent instance identity. The runtime
   does not run setup. Every replica must use the same checkpoint database
   for the case advisory lock. If the agent identity is not yet materialized,
   prepare schema first and bind the actual identity after step 2 below.

   As an alternative, [Microsoft's PostgreSQL Agent ID guide](https://learn.microsoft.com/en-us/entra/agent-id/govern-agent-access-azure-postgresql)
   uses a dedicated Entra security group with assigned membership. An authorized
   administrator directly assigns the actual agent identity to the group's
   access package. Verify the group's object ID and effective membership.
   Do not add the Blueprint,
   project managed identity, human reviewer, or unrelated workload. The
   Entra database administrator can
   [map the group by object ID](https://learn.microsoft.com/en-us/azure/postgresql/security/security-manage-entra-users#create-a-role-by-using-the-microsoft-entra-id-object-identifier)
   with `pgaadauth_create_principal_with_oid('<exact-group-name>', '<group-object-id>', 'group', false, false)`.
   Set `ORDER_RESOLUTION_CHECKPOINT_USER` to that exact, case-sensitive group
   role with group-name login enabled. Grant only the checkpoint privileges
   above to this role.

   The sample uses an autonomous token exchange; the hosted runtime uses
   `ManagedIdentityCredential` and the Foundry token service instead. Request
   `https://ossrdbms-aad.database.windows.net/.default` and use the fresh token
   only as the PostgreSQL password over `verify-full` TLS. The documented
   group-login path expects the PostgreSQL audience
   `https://ossrdbms-aad.database.windows.net` and the mapped group membership
   in `groups`. Verify that the real hosted token is for the expected tenant,
   agent identity and group. Confirm login as the mapped role with a read-only
   probe before testing checkpoint operations. Record only pass/fail for claim
   checks, never the token or claim values. Membership readback alone does not
   establish token issuance or DB login. If the expected claim is missing or
   the server rejects the login, escalate with sanitized evidence; do not add a
   Blueprint secret, change token audiences or broaden permissions.

## 2. Establish the first-create boundary

Foundry [activates the endpoint on create](https://learn.microsoft.com/en-us/azure/foundry/agents/how-to/configure-agent)
and serves the latest version by default. Check effective
`Microsoft.CognitiveServices/accounts/AIServices/endpoints/interact/action`
including inherited project, account, group, subscription and management
group access. A fresh resource group, fixed route or a `404` does not prove
isolation. Verify platform-only ingress and that direct clients cannot supply
trusted user/session/call headers. Stop before create if any unauthorized
principal can invoke or immediate activation is not approved.

The [create-agent REST schema](https://learn.microsoft.com/en-us/azure/foundry/reference/rest/agents-create-agent-agents-create-agent-from-code)
lists `state=disabled` alongside a hosted container definition. It does not
establish that a first hosted agent is atomically isolated from creation, that
its identity is provisioned while disabled, or that all direct and project
Responses routes deny invocation. Those behaviors remain unverified. A draft
can be invoked directly, and if draft creation is not enabled for the
subscription, `draft=true` creates a normal release instead. Neither draft
nor disabling immediately after creation establishes a first-create boundary.

The documented delegated-connection flow requires an **existing agent with
the AgentBlueprint scheme** before creating its connection. Conversely the
live workflow needs the verified versioned Toolbox and the platform-issued
hosted identity. This is a staged bootstrap, not one atomic deployment. If
the approved plan only allows first create with the final bound Toolbox, or
the required first-create boundary cannot be established, stop:
reconcile the supported bootstrap path with the Azure operator before writing.
Do not use a synthetic host, direct Business bypass, or test workflow traffic
to discover missing permissions.

The runtime has an explicit `ORDER_RESOLUTION_HOST_MODE=bootstrap` for a
separately authorized no-workflow bootstrap. In this mode the native SDK serves
only `GET /readiness`; an outer middleware returns a constant HTTP 503 for
every other HTTP method/path without reading its body, and rejects WebSockets.
It does not install the recovery worker or initialize workflow credentials,
callbacks, Toolbox or checkpoints. Omit those workflow settings rather than
supplying placeholders. Existing SDK privacy and observability setup remains
enabled. Health proves only that this inert process is running.

This is an application execution boundary, not a platform authorization scheme.
It does not prevent the Foundry gateway from accepting or storing requests,
sessions or other platform state. Effective invocation access and approved
first-create exposure remain separate prerequisites; neither this mode nor
local tests establish platform header provenance, disabled-on-create behavior,
or live denial.

Use the reviewed image containing this mode, not a prior image digest, and
record/read back `ORDER_RESOLUTION_HOST_MODE=bootstrap` on its immutable version.
Do not route workflow callers to it. For the selected isolated POC, the
owner approved sharing the same Foundry agent instance identity between
bootstrap v1 and the later workflow version. The API callback role and
PostgreSQL checkpoint access attach to the shared principal, not the version.
Once granted for workflow, they are also available to code running under v1.
Neither the FastAPI callback verifier nor PostgreSQL principal authentication
distinguishes versions. The reviewed bootstrap process still returns 503 for
non-readiness HTTP requests and starts no workflow,
recovery worker or workflow clients. That behavior does not contain a
compromised workload or replace the first-create authorization boundary.
Verify the shared principal and grant scope by authoritative readback.
If version-level privilege isolation is required, use a separately
authorized distinct identity, not a version pin or mode setting.

Once the real identity, permissions and Toolbox are bound,
publish a new immutable version with `ORDER_RESOLUTION_HOST_MODE=workflow`
and all real inputs below. The default is `workflow`; an empty or unknown
mode fails startup. A running bootstrap process cannot be activated by
changing its environment; its execution mode was fixed at construction.
Bootstrap versions remain inert even if explicitly selected. Verify bootstrap
denial after authorized grants are in place, and verify final workflow
behavior independently before selecting the final version for authorized
traffic. This contract does not authorize either publication or routing changes.

Confirm the Foundry **project managed identity**
has `AcrPull` (or repository reader for an ABAC registry), scoped as
[required by publication](https://learn.microsoft.com/en-us/azure/foundry/agents/how-to/deploy-hosted-agent).
This image-pull principal is not the container runtime agent identity.
The [hosted-agent token service](https://learn.microsoft.com/en-us/azure/foundry/agents/concepts/hosted-agent-token-service#identity-selection)
uses the current agent instance identity by default when code requests a token
through `ManagedIdentityCredential`; it does not expose the project managed
identity or an arbitrary UAMI. In this general hosted agent, the current and
default instance identities are the same. After the agent exists, read
`GET <project-endpoint>/agents/<agent-name>?api-version=v1`. Record the
Blueprint client ID, managed Blueprint reference, and Foundry-issued Agent
Identity client and service-principal object IDs from authoritative readbacks.
Omit `AZURE_CLIENT_ID` to select the current instance identity. If explicitly
set, it must be a client ID permitted by the token service, not an arbitrary
UAMI, Blueprint ID, or object ID. Verify the actual callback, Toolbox, model
and database identities and supported PostgreSQL principal mapping before
granting access.
After creation and before enabling workflow traffic, verify an unauthorized
but authenticated isolated principal is denied by the real endpoint, that an
unauthenticated or wrong-audience request is denied, and that there was no
runtime callback, disclosure or state transition. This live negative evidence
complements, not replaces, the pre-create effective-permission check.

Expose API app role `Hosted.Workflow.Invoke` with `allowedMemberTypes` =
`["Application"]`. Confirm that the actual agent instance supports the
assignment and issues the required app-only claims; neither has been verified
live. If supported and separately authorized, grant the role **only** to the
verified agent instance service principal via Graph
`POST /v1.0/servicePrincipals/<agent-instance-sp-oid>/appRoleAssignments`
with `principalId` = agent instance SP object ID, `resourceId` = API SP object ID,
and `appRoleId` = the API app role ID. Read the assignment before writing and
reconcile it afterward. Configure the API's `HOSTED_SERVICE_PRINCIPAL_ID` to
that same agent instance object ID and `HOSTED_SERVICE_APP_ROLE` to the role value.
The callback token must have the API audience, exact workload `oid`, that
role and no `scp`. The API UAMI separately uses scoped Foundry Agent Consumer
for workload Responses and conversations. If the role assignment or token
claims do not work, stop; do not weaken the API verifier.

## 3. Wire Blueprint delegation and Toolbox

1. Follow [endpoint authorization](https://learn.microsoft.com/en-us/azure/foundry/agents/how-to/configure-agent-endpoint-authorization).
   Read the complete authorization array; PATCH the agent with
   `application/merge-patch+json`, retaining the existing `AzureRbac` or
   `Entra` entry for the API workload. Add `AgentBlueprint` with
   `isolation_key_source.kind=Entra`, explicit allowed Blueprint audience,
   tenant, API **application client ID**, selected principals and
   `required_scopes=["access_agent"]`. Read back effective rules. Declare the
   Blueprint `access_agent` scope on the API client registration. Set
   `OBO_ENABLED=true`, `ORDER_RESOLUTION_NATIVE_RESUME_REVIEW_ENABLED=true`,
   and `ORDER_RESOLUTION_REVIEW_BLUEPRINT_SCOPE` and `OBO_ALLOWED_SCOPES` to
   include the exact `api://<blueprint-client-id>/access_agent`. The API
   uses a fresh human OBO token; it never sends its incoming API bearer to Foundry.
   For the isolated `app_users` cross-account lane, include the authorized
   supervisor's Entra user object ID in `allowed_principals` and retain the
   existing approved reviewer IDs. A consent grant is not an allowlist
   entry. Preserve the other schemes and the tenant, audience, API client
   and scope restrictions. Do not copy the MAF shared environment's omission
   of the principal filter into this isolated POC.
2. Follow [custom MCP user delegation](https://learn.microsoft.com/en-us/azure/foundry/agents/how-to/configure-user-delegation).
   Create the project connection with `properties.category=RemoteTool`,
   `target` = exact Business MCP URL, `authType=AgentOnBehalfOfUser`,
   `metadata.type=generic_mcp`, and `scopes` = the exact array of
   `<Business-app-id-uri>/workflow.approve` and
   `<Business-app-id-uri>/Payments.Read` for shared review/payment. Include
   `<Business-app-id-uri>/Orders.Read` only if the selected lane uses order
   summary. For the selected Alice/Bob least-privilege lane, use a separate
   order-only connection with just `Orders.Read`; do not add payment/review
   scopes to Alice's consent. Use the supported connection/Toolbox payloads in
   [protected-summary provisioning](../deployment/protected-summary-provisioning.md);
   preserve existing connections and immutable versions. The
   [protected-summary release](../deployment/applications.md#enable-protected-summaries-without-broadening-persona-access)
   specifies the separate source labels and exact grants.
   Do not set `audience`, `/.default`, a secret, `UserEntraToken`,
   or an app-only connection as a substitute.
3. On the Blueprint resolve each Business `oauth2PermissionScopes[].id`.
   Use the documented Graph Blueprint PATCH or Foundry
   `PATCH <project-endpoint>/managedAgentIdentityBlueprints/<blueprint-reference>?api-version=2025-05-01`
   to record Business `requiredResourceAccess` (`resourceAppId` = Business
   app client ID, `resourceAccess[].type=Scope`) and delegated
   `inheritablePermissions` for the same resource. For the selected summary
   lane, use enumerated `workflow.approve`, `Payments.Read`, `Orders.Read`
   and keep `inheritableRoles.kind=none`, not `allAllowedScopes`. Preserve
   unrelated reviewed declarations; inspect unexpected broader access
   separately. Read the separate Graph inheritance navigation collection,
   not an unexpanded or null application-object property. The
   [operator examples](../deployment/protected-summary-provisioning.md#3-record-both-blueprint-permission-collections)
   distinguish the application PATCH, existing-entry inheritance PATCH and
   absent-entry POST. Foundry managed Blueprint reads omit both collections.
   Declarations and inheritance are not grants.
4. Verify three separate consent relationships for the actual user: SPA SP
   to API SP, API SP to Blueprint SP (`access_agent`), and the downstream
   Business permissions for the Blueprint/Agent Identity as supported by
   Foundry's documented consent/inheritance flow. For separately authorized
   direct per-user grants inspect Graph `GET /v1.0/oauth2PermissionGrants`
   filtered by exact client SP, resource SP, `consentType=Principal` and user
   object ID. `POST` only if absent; `PATCH /v1.0/oauth2PermissionGrants/<id>`
   only with the verified existing/new scope union. Do not use blanket
   `AllPrincipals`, overwrite other users' grants, or infer LangGraph consent
   from MAF. A permission declaration is not a grant. For the existing pilot,
   any downstream interactive consent prompt requires the configured workflow
   agent; do not direct the user to consent on inert bootstrap v1. If consent
   is necessary, the affected user completes it on the trusted platform; tenant
   restrictions require separate authorization.
   The current hosted code sanitizes Toolbox errors; it does not forward
   consent URLs. Do not retry the same workflow action to obtain consent.
5. Create the Toolbox version with that connection, the exact server label
   and an allowlist of `verify_resume_review`, `get_payment_summary` and only
   when selected `get_order_summary`. For the split-scope configuration,
   expose `get_order_summary` only under `TOOLBOX_ORDER_SERVER_LABEL` using
   the order-only connection; payment/review retain
   `TOOLBOX_BUSINESS_SERVER_LABEL` and their existing connection. The optional
   order label defaults to the common business label for existing versions.
   Read before use; `tools/list` alone
   does not prove authority. The runtime calls `<label>___<tool>` over MCP
   with `https://ai.azure.com/.default` and the platform-bound call ID.
   After hosted activation, observe delegation and caller context during the
   normal synthetic review without summaries; record the actual outcome
   separately from the candidate allowlist. Business authentication remains
   fail-closed: it requires its v2 audience, the original human `oid`, the
   allowed Agent Identity `azp`, delegated `scp`, and applicable roles. Review
   needs `workflow.approve` and the case's `Workflow.User` or `Workflow.Approver`;
   approval additionally needs `Payments.Read` and `Order.Supervisor`, as
   does payment read. Order read requires `Orders.Read` and `Order.Support`
   or `Order.Supervisor`. Consent does not grant these roles or case access.

## 4. Publish and verify the final version

Use the [native SDK image publication](https://learn.microsoft.com/en-us/azure/foundry/agents/how-to/deploy-hosted-agent)
with the reviewed CPU/memory, authorized operator credential, and verified
`<registry>/<repository>@sha256:<manifest>` (not a local image ID or tag).
In `azure-ai-projects==2.11.0`, the definition is
`HostedAgentDefinition(container_configuration=ContainerConfiguration(image=...),
protocol_versions=[ProtocolVersionRecord(protocol="responses", version="2.0.0")],
environment_variables=...)`. Keep the Docker entry point
`python -m order_resolution_langgraph`, port `8088`, UID/GID `10001`.

For a Responses version, do not declare platform-reserved keys in
`environment_variables`: all `FOUNDRY_*` and `AGENT_*` names, `PORT`, `HOME`,
`SSE_KEEPALIVE_INTERVAL`, `WS_KEEPALIVE_INTERVAL`,
`APPLICATIONINSIGHTS_CONNECTION_STRING`, and `APPLICATIONINSIGHTS_AUTH_MODE`.
Foundry injects `FOUNDRY_PROJECT_ENDPOINT`; the runtime reads it rather than
setting it in the version definition. Verify at runtime that the injected
endpoint identifies the selected project and agrees with the configured
Toolbox target; stop if it does not. See the [platform environment variable
contract](https://learn.microsoft.com/azure/foundry/agents/how-to/configure-hosted-agent-env-variables#review-platform-environment-variables).

| Version environment input | Exact input |
| --- | --- |
| `ORDER_RESOLUTION_HOST_MODE` | `workflow` for the final configured version (default); explicitly `bootstrap` only for the inert version described above |
| `ORDER_RESOLUTION_API_ENDPOINT` | `<api-origin>/api/internal/hosted/v1` (not bare origin) |
| `ORDER_RESOLUTION_API_SCOPE` | `api://<api-client-id>/.default` |
| `ORDER_RESOLUTION_CHECKPOINT_HOST`, `ORDER_RESOLUTION_CHECKPOINT_DATABASE`, `ORDER_RESOLUTION_CHECKPOINT_USER` | Actual FQDN, checkpoint database, and exact case-sensitive mapped runtime role; the current pilot uses the directly mapped AgentIdentity principal |
| `ORDER_RESOLUTION_CHECKPOINT_CA_FILE`, optional `ORDER_RESOLUTION_CHECKPOINT_PORT` | `/etc/ssl/certs/ca-certificates.crt` or verified absolute bundle; default port 5432 |
| `TOOLBOX_ENDPOINT`, `TOOLBOX_BUSINESS_SERVER_LABEL` | `<project-endpoint>/toolboxes/<name>/versions/<version>/mcp?api-version=v1`, exact configured label |
| `TOOLBOX_ORDER_SERVER_LABEL` | `orders` for the selected split-scope summary version, with `business` retained for payment/review; omission uses the common label, not the selected least-privilege setup |
| Optional `AZURE_CLIENT_ID` | Omit for the current agent instance identity; an explicit value must be an identity client ID permitted by the hosted token service, never an arbitrary UAMI or object ID. The same setting selects the checkpoint, callback, Toolbox and model credential. Verify actual principals and downstream support. |

Use a single writer. Before `project.agents.create_version(agent_name=...,
definition=..., metadata=...)`, record the target, expected route, source,
digest and fresh operation ID; store the ID and input digest in version
metadata. On a lost response use `list_versions` and `get_version` to match
that original operation, image and protocol. Missing, duplicate or
conflicting readback is not proof of no write; stop, never replay blindly.
Inspect the version's status and configured image, then separately pin and
read back 100% routing to the verified active version. Do not invoke via
`@latest`. On December 16, 2026, the operator verified that workflow v2 was
active with the expected metadata, image, and configuration. A separate
routing update and readback confirmed 100% of the stable route selects v2,
with authorization schemes and protocols unchanged. Inert v1 was retained.
This is control-plane evidence only. A pin is routing configuration, not
access control: verify project-level and explicit-version override routes
separately.
The API uses the verified Foundry HTTPS `/responses` and
`/conversations` routes (`HOSTED_WORKFLOW_ENDPOINT` and
`HOSTED_CONVERSATION_ENDPOINT`, each with the service's exact `api-version`),
with `WORKFLOW_HOST=hosted` and
`HOSTED_WORKFLOW_SCOPE=https://ai.azure.com/.default`; do not derive these
routes from the container port.

`/readiness` confirms process health only; startup starts recovery. Before
workflow traffic verify effective invocation and header isolation, positive
and denied app-only callbacks, and PostgreSQL grants/TLS from the actual
runtime. After activation, observe delegated Business behavior during the
normal synthetic review; record success and denial separately when exercised.
Then verify native interrupt,
typed approval and rejection, protected projection, and bounded recovery
with the selected isolated synthetic cases. Record source, manifest, running
version, verified route and actual outcomes separately. No live identity,
consent, activation, TLS, or recovery claim follows from this contract.
