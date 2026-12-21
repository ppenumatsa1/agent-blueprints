# Mini e-commerce infrastructure

These are local deployment inputs, **not an authorization or evidence of
deployment**. The intended region is East US 2. Resource creation, app
registration, scoped role assignments, migrations, image publishing and
scheduled execution require applicable target-specific authorization. Reuse
existing owner authorization while its scope and conditions cover the operation;
do not introduce a new approval for every step. Do not bypass policy or change
the target without authorization.

## Components and boundaries

`foundation.bicep` declares ACR, PostgreSQL Flexible Server using Entra-only
authentication, an ACA workload-profile environment with public networking,
Application Insights and four user-assigned identities. It reuses a verified
existing Log Analytics workspace rather than creating another. Each identity
gets ACR pull on this registry; the frontend identity has no database access.
These assignments do **not** create PostgreSQL principals or grant SQL
privileges. No Storage account, image uploader, VNet integration, private
endpoint or private DNS resources are provisioned by this POC.

Product images are bundled frontend assets at `/products/demo-001.svg`
through `/products/demo-020.svg`, not backend image endpoints. The frontend
server must serve these assets and retain the agreed authenticated API
routing; it needs no storage settings, credentials or Blob roles.

The database has public networking with no firewall rules in the foundation.
`workloads.bicep` passes the deduplicated provider-reported
`outboundIpAddresses` of the API, migration job and optional fulfillment job
to `postgres-firewall.bicep`. That nested deployment creates only single-IP
rules with identical start/end addresses; there is no user-supplied range or
Azure-services-wide exception. An empty aggregate fails parameter validation;
unavailable or invalid egress must block database-dependent work, never trigger
a broader rule. Only use this module through `workloads.bicep`, not with
hand-authored IP parameters.

The checked `2025-07-01` ACA schemas expose egress arrays on container apps
and jobs, **not** the environment. The environment's `staticIp` is not used as
an egress substitute. Public outbound addresses can change; reconcile actual
readbacks, firewall rules and connection evidence after changes. Incremental
deployment does not delete obsolete rules: identify stale entries and obtain
specific authorization before removing them. No claim of fixed egress or live
connectivity follows from template compilation. See
[ACA networking](https://learn.microsoft.com/azure/container-apps/networking).
Require certificate and hostname verification (`sslmode=verify-full` and an
installed trusted CA bundle) in every database client. The server requires
TLS and does not permit password authentication.

`workloads.bicep` declares HTTPS-ingress API and frontend apps and a manual
migration job. Fulfillment is omitted by default. Set `deployFulfillment=true`
first to create it as a manual job and discover its egress without executing
business effects. Only set `enableFulfillmentSchedule=true` after verifying
firewall rules, schema, privileges, images, idempotency and execution
authorization: the schedule can run immediately when enabled. Setting
`deployFulfillment` back to false on an incremental deployment does not stop
or delete an existing job. Stopping or changing a job is a separate authorized
operation.

The scheduled job executes `python -m fulfillment` once per UTC minute by
default. Its image must include the `jobs/fulfillment` package on the Python
import path alongside the installed backend package. The template supplies
`FULFILLMENT_INTERVAL_SECONDS=60` and `FULFILLMENT_BATCH_SIZE=1000` by default;
the batch is a query batch size, not a cap on total eligible orders processed.
Supply `DATABASE_URL`, `DB_AUTH_MODE=managed_identity`, and `AZURE_CLIENT_ID`
for the job identity via `jobEnvironment`; do not repeat the two
`FULFILLMENT_*` variables there. Use the template parameters to configure
them instead. The job delegates database operations to the backend and does
not run migrations or expose a public tick endpoint. The exact image,
settings, credentials-free URL and actual database grants still require
integration and live verification.

All deployment parameter files, principal IDs, tenant-specific URLs, and
environment values belong outside Git. Environment arrays contain only
non-secret `{name, value}` entries; never place tokens, passwords, or other
secrets in them. Images and commands must come from the verified application
revision. Image tags alone do not prove source or runtime provenance.

## Entra application configuration

`api-app-manifest.json` is the desired subset of a **new API application's**
manifest, not an instruction to replace an existing application's full
manifest. After explicit authorization, register an API for accounts in any
organizational directory, use an application ID URI valid for that
registration, request v2 access tokens, expose its delegated `access_as_user`
scope, and apply the User-only `Admin` and `Customer` app roles. The Customer
role's stable identifier is `6388f20a-657e-46a4-9084-a185b359eb63`; the manifest
also owns the stable Admin and scope identifiers. Assign Admin only to the
verified designated operator and Customer only to the four specified existing
customer principals. Keep `appRoleAssignmentRequired=false`: other authenticated
organizational users retain default-Customer behavior without an explicit
role assignment. Resolve and check the existing accounts; never create or
enable users as part of app registration.

The SPA uses authorization-code/PKCE, no client secret and no implicit grant.
It requests only this API's delegated `access_as_user` permission, not Graph
permissions. Preauthorize this SPA for that scope on this API to avoid
unnecessary user-consent prompts without granting broader API access. Create
the SPA with no redirect URIs until the frontend's actual HTTPS origin is
verified; the deployment owner then configures the exact redirect and logout
origin. Public docs retain the contract only; actual application IDs, account
mapping, consent and assignment readbacks belong in private execution evidence.

The API must validate signature, issuer, audience, tenant and time claims and
enforce Admin and customer ownership server-side. Only Admin in the designated
home tenant confers administrative access; Customer assignments do not alter
the existing tenant/object ownership checks. The SPA obtains delegated
user tokens for the API, not managed-identity tokens. Multitenancy and issuer
validation require application-specific implementation and live denial tests;
the manifest alone does not provide authorization.

## Authorized deployment sequence

1. Verify the signed-in operator, tenant, subscription, resource group,
   effective policy, regional availability and permissions for every selected
   operation. The resource-creation policy reported during preflight remains
   unresolved. The PostgreSQL regional SKU catalog does not prove subscription
   quota or capacity. Do not proceed on incomplete prerequisites.
2. Resolve policy-created resources before any foundation deployment. The
   coordinator's read-only policy review reports `NewResourceGroupDeploy`
   applies `Action=Do Not Delete`, `Contact`, and `CreatedByPolicy` tags, and
   `NewLogAnalyticsWorkspaceDeploy` may create a prescribed 30-day workspace.
   Preserve those tags and verify the actual workspace's existence, location,
   retention, policy compliance and permitted reuse. Supply `workspaceName`
   and `workspaceResourceGroup`; the template neither creates nor modifies that
   workspace. Verify the deployment principal can read it and retrieve its
   ingestion configuration. Do not assume policy deployment completed or
   create a duplicate if it has not. Storage policies do not justify adding a
   Storage resource to this scope. Effective policy must permit the selected
   public endpoints; never disable a policy or introduce a private-network
   fallback without separate authorization.
3. Within the approved deployment scope, validate parameters and deploy the foundation
   at the approved resource-group scope. Supply `postgresServerName` and the
   other foundation outputs to `workloads.bicep`. There are no storage,
   subnet, private DNS or uploader parameters. Keep environment-specific
   parameter files outside Git. Securely retain outputs and use the exact
   authorized environment, source and image digests.
4. Configure the Entra registrations and role as authorized. Create database
   principals bound to the exact runtime, migration and job managed-identity
   object IDs using supported PostgreSQL Entra administration. Grant only the
   schema/table/sequence privileges their actual operations need: application
   CRUD to runtime, required DDL to migration, and only fulfillment reads and
   updates to the job. Verify effective grants and denied operations separately.
   Neither IaC compilation nor ACR role assignments proves DB access.
5. Publish verified images only when authorized; use immutable digests.
   Supply foundation outputs, exact application configuration, image digests,
   and the application-owned migration command to `workloads.bicep`. Create
   fulfillment in manual mode first if selected. The nested firewall deployment
   consumes actual workload egress outputs; verify nonempty public IPv4
   readbacks, single-IP rules and their exact match to the selected workloads.
   Reject `0.0.0.0`, ranges, unverified IPs or missing egress; do not broaden
   access to make deployment succeed. API health may remain unavailable
   during this bootstrap until firewall and schema prerequisites are satisfied.
   No migration or job is started by preparing these inputs.
6. Execute the manual migration job only within its scoped authorization. Use a
   migration ledger and reconcile job and database state before any retry;
   disabling platform retries is not an exactly-once guarantee. Verify the
   actual schema and runtime/job permissions before enabling the scheduled
   job under the authorized POC execution plan. SQL administration from outside the ACA
   environment needs separately authorized narrow connectivity; no operator
   firewall exception is included.
7. Verify running revisions and image digests, HTTPS health, signed-in API
   access and denials, DB access, bundled static images, an actual scheduled
   transition, and privacy-safe correlated telemetry. Record
   source/environment and actual outcomes; local compilation proves none of
   these live behaviors. No resources were deployed by preparing these files.

## Local checks

After command consent, run `pwsh -NoProfile -File infra\Test-Infrastructure.ps1`
from the project root. It compiles and lints the three local Bicep templates
and checks the public endpoint, no-storage/no-private-network, Entra/TLS and
single-IP egress-source contracts. It makes no Azure resource requests.
These are static checks, not deployment validation, security acceptance or
live proof of policy, quota, identity, migration, job or connectivity outcomes.

## Recovery

An application rollback requires a separately authorized deployment of a known
compatible image and settings. It does not roll back migrations, data, role
assignments, configuration, or scheduled effects. Reconcile any unknown job,
deployment, or database write outcome before retrying; do not delete data or
automatically reverse migrations. Diagnose resource policy, SKU/quota,
network and authorization failures without broadening access.
