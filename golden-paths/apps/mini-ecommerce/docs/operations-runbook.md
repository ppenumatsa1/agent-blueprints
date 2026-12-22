# Deployment and operations runbook

## Scope and authorization

- **Environment:** Owner-specified Azure subscription and Entra tenant; application resources stay in East US 2. After an actual East US 2 PostgreSQL allocation failure, the owner authorizes a cost-comparable approved US database-only fallback with an equivalent development SKU. Exact IDs and account identifiers are provided through approved operator configuration, not committed.
- **Operator:** The owner’s authenticated operator account and app Admin role. Verify active Azure CLI account, tenant, subscription, and effective role before deployment.
- **Authorization:** Use only the target and scope in the approved POC plan and verify the required permission/policy for each operation. Do not extend the scope, change tenant-wide policy, impersonate users, or self-assign roles; no additional project-specific approval gate is introduced.
- **Prerequisites:** Actual provisioning capacity in the approved database region; permitted resource types; public-endpoint TLS and the approved PostgreSQL firewall mode; Entra app registration and current Alice/Bob/Charlie Customer plus operator Admin bindings; registry and resource-group access. Dana is intentionally disabled and excluded, not a prerequisite.
- **Credentials:** Use Entra/managed identity or the approved interactive delegated test flow. Never store passwords, tokens, private evidence, or account mapping in Git.
- **Identity flow:** Follow the single canonical flow in [`technical-design.md`](technical-design.md).

## Current deployment checkpoint

The application is live with actual managed-identity DB readiness, migration
and seed verification, genuine business/negative/Admin journeys and scheduled
delivery. The migration job is restored to Manual/default command with no
temporary secrets; fulfillment intentionally remains scheduled each minute.
Temporary own-scope CLI preauthorization is removed, preserving SPA access
and the four existing assignments. Do not replay historical parameter files
that would restore the original frontend image or disable the recovered
schedule. Exact runtime sources, coverage, human sign-in dependencies and
remaining limits belong in the [canonical acceptance record](../verification/acceptance-results.md);
environment-specific commands and resource IDs remain in the private handoff.

## CI/CD and infrastructure

- **Quality/security:** Use existing repository CI and security workflows, project lockfiles, tests, and `python factory/verification/scripts/validate_project_compliance.py golden-paths/apps/mini-ecommerce`.
- **IaC:** Project-local Bicep under `infra/`; review exact target parameters and changes before executing. The repo’s Azure POC deployment skill and its documented scripts govern selected operations.
- **Product images:** Bundle the synthetic SVGs in the frontend image and serve them at `/products/demo-001.svg` through `/products/demo-020.svg`. No Blob storage, upload role, shared key, private endpoint, or image bearer token is needed. Protected API access remains unchanged.
- **Resource group policies:** Account for policy-applied tags and any policy-managed diagnostics resources; do not remove or overwrite governance-managed settings.
- **Database:** Runtime CRUD, migrations, and scheduled-job identities are separate; use Entra-only authentication and TLS. Default firewall mode permits provider-reported ACA single IPs. The owner's explicit POC alternative permits the Azure-services zero pair plus one validated public operator IP, never all IP addresses. Azure-services access includes other subscriptions/tenants and is not an authentication grant. Migrations run exactly once per release; API startup never runs migrations.
- **Evidence:** Record source commit, configuration reference (not secrets), command outcomes, actual resource state, deployed revision/digest, and sanitized correlation IDs.

## Deploy

1. Verify the approved source revision and clean build artifact.
2. Verify active operator/subscription/tenant and applicable policy, service, network, and capacity prerequisites. Preserve the actual East US 2 allocation failure before using the authorized US database-only fallback. Resolve failed or ambiguous queries without changing permissions.
3. Review the project Bicep parameters and the effects of applicable policy assignments. Use only a dedicated project resource group; never reuse or modify another Golden Path’s resources without authorization.
4. Deploy the approved Bicep candidate using the repository procedure and authorized CLI context.
5. Publish immutable images and deploy the API/frontend plus manual migration and fulfillment jobs. The default firewall mode derives actual API/job `outboundIpAddresses`, not the environment's `staticIp`. Under the explicit POC authorization, set `postgresAllowAzureServices=true` and supply the observed, validated `postgresOperatorIpAddress`; verify the zero pair and exact client rule instead of creating hundreds of possible egress rules. Neither mode permits an all-IP range. Reconcile obsolete rules separately without replaying in-flight job templates. API readiness may be unavailable until bootstrap completes.
6. Bootstrap exact database principals using the authorized Entra administrator from the approved network path, then apply backend-owned migrations once using the distinct migration identity. Verify the migration record, synthetic seed and effective application/job grants. Do not overwrite another owner's in-flight migration job or temporary bootstrap configuration.
7. Configure the exact SPA redirect/logout from the actual frontend HTTPS origin, verify running images and health, then enable the one-minute fulfillment schedule after its prerequisites. Synthetic images ship with the frontend. Deployment metadata alone is not proof of the running image.

## Smoke and verify

- Check frontend availability and backend `/health/live` and `/health/ready`.
- Use a genuine authorized user sign-in; verify Customer and Admin routes, ownership isolation, payment success/decline/replay, inventory, and notifications.
- Observe the scheduled job advance one eligible order by one state and verify its event/notification; rerun once to establish idempotency.
- Verify database access using the intended managed identities, TLS, and the explicitly selected firewall mode. Verify N7 SVG responses from the frontend HTTPS origin, rendered images, and 404 for a missing asset rather than an HTML SPA fallback.
- Check correlation-linked sanitized checkout/job telemetry in App Insights. Record missing signals and privacy review outcome.
- Use the acceptance matrix to record every case as `passed`, `failed`, `blocked`, or `unverified`.
- Keep API tracing separate from worker console export: the observed worker does not initialize native AppInsights or propagate checkout OperationId. Bind actual job execution/tick timing to authoritative order history; do not label it a distributed parent-child trace.
- Close temporary delegated test-client preauthorization after all operator reads, using a guarded diff and independent Graph readback that preserve SPA scope/assignments. Already-issued tokens may remain valid until expiry; do not probe a token as proof of configuration removal.

## Rollback and recovery

- Stop only the affected dependent operation on failure; continue safe independent work.
- Reconcile deployment, migration, and database state before retry. Do not blindly replay a migration or ambiguous write.
- Roll back only through the project procedure and after compatibility/data-loss assessment. Do not delete the resource group or policy-managed resources as cleanup.

## Troubleshooting and escalation

| Symptom | Diagnostic evidence | Safe action / stop condition | Escalation owner |
| --- | --- | --- | --- |
| Azure MCP principal receives 403 while CLI principal has Owner | Record each tool’s principal context and exact scope/error | Do not self-grant or switch identities; use only the approved CLI identity for operations that it demonstrably authorizes | Project owner / tenant administrator if a required scope is denied |
| PostgreSQL quota lookup returns `BadRequest` or no usable result | Preserve the CLI error separately from subscription capability listings and actual provisioning results | Do not interpret unsupported output as zero or unlimited capacity; use the owner's conditional US database-only fallback only after actual East US 2 failure | Infrastructure owner; project owner only for uncovered changes |
| Failed database name returns `InvalidResourceLocation` despite provider GET 404 | Retain both responses and the attempted target | Set only `postgresServerName` and `postgresLocation` for a new approved regional database; preserve the application prefix/region and do not delete unrelated resources | Infrastructure owner |
| Hundreds of provider egress rules delay bootstrap | Record actual rule/operation counts, server state and workload-origin connectivity | Use only the already approved firewall mode; never fall back automatically to all IPs. Preserve completed resources, reconcile pending orchestration, and deploy only the affected firewall module rather than overwriting another owner's job | Infrastructure owner |
| Guest Admin gets `AADSTS500011` through `organizations` | Compare actual authority/scope with the API app/SP and resource tenant; preserve the observed error | Set the validated optional `VITE_ENTRA_TENANT_ID` for this build to the existing resource tenant, preserving the generic organizations default and API authorization. Rebuild only the frontend and verify genuine sign-in | Frontend/identity owner |
| Bootstrap guard disagrees with installed `pgaadauth` | Inspect installed function arguments/defaults and returned column names before SQL changes; the observed PG17 function has seven arguments with defaults and listing uses `rolname` | Correct only the verified compatibility assumption; preserve exact identity mapping and principal validation. A safe refusal is not migration or grant success | Backend owner |
| ACA job logs appear absent through nominal job-name filters | Query the exact execution in `ContainerAppConsoleLogs_CL.ContainerGroupName_s`; nominal job/app columns were empty in this deployment and ingestion lag was observed | Reconcile successful execution and delayed exported records before retrying a business job; never replay solely to obtain logs | Fulfillment/backend owner |
| Resource-list CLI unexpectedly reports no resources | Preserve the exact response, confirm target and compare a direct scoped ARM resource collection including pagination | Do not treat an empty projection as absence or reprovision resources that exist; use the authoritative scoped readback | Infrastructure owner |
| A current Alice/Bob/Charlie or operator sign-in requires human action | Actual app/Entra response and private identity binding | Do not create, enable, impersonate or substitute users; keep the genuine sign-in tab open, report the exact human-only step and continue unaffected work. Dana is excluded, not blocked | Account owner for actual sign-in/MFA |
| Product SVG is missing or renders as HTML | Frontend path, response status/content type, image render state and container asset listing | Repair the bundled synthetic asset or static route; retain 404 for missing assets and keep API authentication unchanged | Frontend owner |

## Operations ownership

- The infrastructure/identity owner verifies platform and identity outcomes; the backend owner verifies API/data/migration outcomes; the frontend owner verifies deployed UI flows; the fulfillment/acceptance owner verifies job and deployed cases. The coordinator batches final evidence and project records.
- Monitor ACA health, API readiness, PostgreSQL connectivity, job failures, App Insights errors, and static-asset responses. Use privacy-safe diagnostics.
- No Production formal readiness or Prototype operational gate is selected.
