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
