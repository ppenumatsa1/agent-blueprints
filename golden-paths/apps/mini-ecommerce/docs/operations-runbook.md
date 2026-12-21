# Deployment and operations runbook

## Scope and authorization

- **Environment:** Owner-specified Azure subscription and Entra tenant; East US 2, subject to service/policy/quota confirmation. Exact IDs and account identifiers are provided through approved operator configuration, not committed.
- **Operator:** The owner’s authenticated operator account and app Admin role. Verify active Azure CLI account, tenant, subscription, and effective role before deployment.
- **Authorization:** Use only the target and scope in the approved POC plan and verify the required permission/policy for each operation. Do not extend the scope, change tenant-wide policy, impersonate users, or self-assign roles; no additional project-specific approval gate is introduced.
- **Prerequisites:** Supported East US 2 SKUs and actual provisioning capacity; permitted resource types; public-endpoint TLS and narrow ACA-to-PostgreSQL firewall access; Entra app registration and actual user principals; registry and resource-group access.
- **Credentials:** Use Entra/managed identity or the approved interactive delegated test flow. Never store passwords, tokens, private evidence, or account mapping in Git.
- **Identity flow:** Follow the single canonical flow in [`technical-design.md`](technical-design.md).

## CI/CD and infrastructure

- **Quality/security:** Use existing repository CI and security workflows, project lockfiles, tests, and `python factory/verification/scripts/validate_project_compliance.py golden-paths/apps/mini-ecommerce`.
- **IaC:** Project-local Bicep under `infra/`; review exact target parameters and changes before executing. The repo’s Azure POC deployment skill and its documented scripts govern selected operations.
- **Product images:** Bundle the synthetic SVGs in the frontend image and serve them at `/products/demo-001.svg` through `/products/demo-020.svg`. No Blob storage, upload role, shared key, private endpoint, or image bearer token is needed. Protected API access remains unchanged.
- **Resource group policies:** Account for policy-applied tags and any policy-managed diagnostics resources; do not remove or overwrite governance-managed settings.
- **Database:** Runtime CRUD, migrations, and scheduled-job identities are separate; use Entra-only authentication and TLS. Allow only approved ACA egress addresses at the public database firewall, never all IPs or all Azure services. Migrations run exactly once per release; API startup never runs migrations.
- **Evidence:** Record source commit, configuration reference (not secrets), command outcomes, actual resource state, deployed revision/digest, and sanitized correlation IDs.

## Deploy

1. Verify the approved source revision and clean build artifact.
2. Verify active operator/subscription/tenant and actual East US 2 policy, service, network, and quota prerequisites. Resolve a failed or ambiguous authorization/resource query without changing permissions.
3. Review the project Bicep parameters and the effects of applicable policy assignments. Use only a dedicated project resource group; never reuse or modify another Golden Path’s resources without authorization.
4. Deploy the approved Bicep candidate using the repository procedure and authorized CLI context.
5. Establish the managed environment's approved outbound addresses and apply only those database firewall rules before starting database-dependent workloads. Keep the firewall closed if a narrow safe path cannot be established.
6. Apply backend-owned migrations once using the distinct migration identity from the approved network path. Verify the migration record and application-role grants.
7. Publish and start the frontend/API and scheduled job; synthetic images ship with the frontend. Record observed image digests and revision; deployment metadata alone is not proof of the running image.

## Smoke and verify

- Check frontend availability and backend `/health/live` and `/health/ready`.
- Use a genuine authorized user sign-in; verify Customer and Admin routes, ownership isolation, payment success/decline/replay, inventory, and notifications.
- Observe the scheduled job advance one eligible order by one state and verify its event/notification; rerun once to establish idempotency.
- Verify database access using the intended managed identities, TLS, and narrow firewall rules. Verify N7 SVG responses from the frontend HTTPS origin, rendered images, and 404 for a missing asset rather than an HTML SPA fallback.
- Check correlation-linked sanitized checkout/job telemetry in App Insights. Record missing signals and privacy review outcome.
- Use the acceptance matrix to record every case as `passed`, `failed`, `blocked`, or `unverified`.

## Rollback and recovery

- Stop only the affected dependent operation on failure; continue safe independent work.
- Reconcile deployment, migration, and database state before retry. Do not blindly replay a migration or ambiguous write.
- Roll back only through the project procedure and after compatibility/data-loss assessment. Do not delete the resource group or policy-managed resources as cleanup.

## Troubleshooting and escalation

| Symptom | Diagnostic evidence | Safe action / stop condition | Escalation owner |
| --- | --- | --- | --- |
| Azure MCP principal receives 403 while CLI principal has Owner | Record each tool’s principal context and exact scope/error | Do not self-grant or switch identities; use only the approved CLI identity for operations that it demonstrably authorizes | Project owner / tenant administrator if a required scope is denied |
| PostgreSQL quota lookup returns `BadRequest` or no usable result | Preserve the CLI error separately from subscription capability listings and actual provisioning results | Do not interpret unsupported quota output as zero or unlimited capacity; check regional restrictions/capabilities and obtain approval before changing region/SKU | Infrastructure owner; project owner for target changes |
| Charlie or Dana cannot be bound to the approved Entra object ID | Read-only directory evidence and private identity configuration | Do not create/reuse a substitute; continue tests with verified users and mark affected cases unverified | Project owner |
| Product SVG is missing or renders as HTML | Frontend path, response status/content type, image render state and container asset listing | Repair the bundled synthetic asset or static route; retain 404 for missing assets and keep API authentication unchanged | Frontend owner |

## Operations ownership

- The infrastructure/identity owner verifies platform and identity outcomes; the backend owner verifies API/data/migration outcomes; the frontend owner verifies deployed UI flows; the fulfillment/acceptance owner verifies job and deployed cases. The coordinator batches final evidence and project records.
- Monitor ACA health, API readiness, PostgreSQL connectivity, job failures, App Insights errors, and static-asset responses. Use privacy-safe diagnostics.
- No Production formal readiness or Prototype operational gate is selected.
