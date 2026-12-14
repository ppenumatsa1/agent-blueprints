# Deploy Order Resolution

The [active plan](plan.md) selects the components, authority, and evidence for
the existing POC. [`../azure.yaml`](../azure.yaml) and [`../infra`](../infra)
describe provisioning for a new environment; do not provision or reconcile
the infrastructure template against the existing POC as part of an image roll.

1. Select and verify the existing subscription, resource group, apps, registry
   and Foundry project with `azure/preflight.ps1` and Azure CLI. Record each
   affected starting revision and image digest and the fixed Foundry route.
   Assess unresolved cases and mixed revisions before changing traffic.
2. Build only affected images from the Golden Path root. API uses
   `backend/Dockerfile`; SPA uses `frontend/Dockerfile` with the approved public
   Entra build inputs. Set `API_UPSTREAM_SCHEME=https` and `API_UPSTREAM_HOST`
   to the existing API ingress hostname when rolling the SPA. Nginx uses
   that hostname for TLS verification and preserves the API request path.
   Verify the images, push to the approved registry, and record the digests.
3. Check that PostgreSQL is running. Confirm the two passwordless runtime
   logins and their effective permissions. Attach a separately authorized
   reader managed identity and create its Entra-mapped role if missing. Run
   `azure/migrate.ps1 -Apply` only when selected, with the schema owner and a
   private values file containing `AZURE_BUSINESS_DATABASE_READER_ROLE`.
   [`azure/database-grants.sql`](azure/database-grants.sql) grants only named
   tables; it does not revoke permissions from existing workloads. Resolve
   broader legacy grants separately after identifying their consumers. Set
   `BUSINESS_DATABASE_DSN` and `BUSINESS_DATABASE_MI_CLIENT_ID` using the verified
   reader role and identity; do not substitute the API writer.
4. Publish a hosted update only if selected, using
   `foundry/publish_order_resolution_hosted.py --help`. Use a stable operation
   ID and a digest-pinned candidate with the expected fixed route. Publication
   is not a route change. Reconcile an ambiguous create with `--reconcile-only`
   and the same original inputs; never repeat the create to poll it.
5. Update only the selected Container App's image and authorized settings
   using Azure CLI; verify the active revision and image before accepting it.
   Do not pass secrets or private evidence through build args or tracked files.
   Smoke and verify approved synthetic scenarios with their intended identities.

For recovery, `azure/rollback.ps1` restores images only, not routes, settings, or
schema. Reconcile uncertain writes, verify compatibility, and never replay a
business effect just because its acknowledgment was lost.

## Delegated Business Toolbox

The `order-resolution-delegated-review` service in `../azure.yaml` owns the
exact review/payment tool allowlist. It uses an existing project connection;
it does not grant users Business roles or consent. Set the selected project's
Foundry endpoint, `ORDER_RESOLUTION_BUSINESS_MCP_ENDPOINT` and
`ORDER_RESOLUTION_BUSINESS_CONNECTION` in the private azd environment.
Verify that connection uses `AgentOnBehalfOfUser` and the selected Business
MCP endpoint before deploying.

From the Golden Path root, deploy only that service with
`azd deploy order-resolution-delegated-review --no-prompt`. Do not run
`azd provision` against an existing POC. Read back the resulting immutable
version and its exact allowlist before updating a dependent hosted version's
`TOOLBOX_ENDPOINT`; promotion of a default does not change pinned consumers.
An interrupted create must be reconciled against the remote version list
before another deployment. Keep the old pinned versions for rollback.

If azd and Azure CLI resolve different signed-in principals, verify the CLI
principal has the existing scoped access before using the supported
`azd config set auth.useAzCliAuth true` setting. Preserve its previous value
and restore it after the selected command (or unset it if previously absent).
This selects credentials; it does not grant access. Do not add roles merely
to make a different cached identity work. See the
[azd authentication reference](https://github.com/Azure/azure-dev/blob/main/cli/azd/docs/authentication.md).
