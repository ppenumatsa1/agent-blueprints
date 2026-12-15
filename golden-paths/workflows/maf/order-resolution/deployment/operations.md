# Order Resolution operations and recovery

This guide explains troubleshooting and recovery. Use the
[deployment procedures](README.md) for changes and
[observability](../docs/observability.md) for signals, queries, coverage and
privacy limits. Check [identity flow](../docs/identity-flow.md) for caller
and service authority and [data and state](../docs/data-and-state.md) for the
authoritative stores. A runbook or successful test does not authorize a write.

## Troubleshooting

For local Compose, inspect only the affected service's sanitized output from
the Golden Path root:

```powershell
docker compose logs api
docker compose logs web
```

For a direct run, use its process output. In Azure, inspect only approved
operational readbacks and telemetry. Keep tokens, secrets, prompts, payloads,
SQL parameters and private identifiers out of reports.

| Symptom | Inspect before changing anything |
| --- | --- |
| Compose reports a missing input, or API fails on startup | Check the [development inputs](../docs/development.md#local-compose-startup), database reachability, private checkpoint location and application factory. An existing volume needs its original database password; changing the variable is not rotation. |
| PostgreSQL is unavailable, schema validation fails, or TLS fails | Confirm the connection target, hostname, trusted CA, server state, expected migration manifests and effective runtime grants. Do not weaken verified TLS or stamp/drop unknown schema. Use the [database procedure](README.md#selected-database-preparation-or-migration) only if the required migration or grant is separately authorized. Point local tests at an isolated database. |
| Foundation reports `ServerIsBusy` for a PostgreSQL configuration write | Inspect the terminal deployment operations instead of replaying provisioning. Verify the server is `Ready`, with the intended Entra administrator, `require_secure_transport=on`, and `ssl_min_protocol_version=TLSv1.2`. Do not rewrite settings already effective. Recover only a confirmed missing database, with its original charset and collation and separate authorization; read it back. The original deployment still failed. |
| Browser sign-in/configuration fails, or protected request returns `401` or `403` | Check the exact SPA origin, public UUID/URI configuration, scopes, consent, audience, tenant, roles and case binding. Rebuild only if public build inputs changed. Never paste tokens into logs. Do not grant roles or bypass a boundary to make a negative test pass. |
| Telemetry startup, instrumentation or export reports failure | Inspect the selected telemetry mode and configuration privately. Local export is off by default. An instrumentation/export failure can lose evidence without rerunning or failing the business operation; verify actual ingestion before claiming coverage. |
| Hosted, Toolbox, Azure or database write status is unknown | Read the authoritative version, configuration, operation journal, grant/rule or database state before any possible retry. Do not infer missing permissions from an unclassified error or replay a write to poll it. |
| Live or readiness evidence is missing | Track it as unverified, failed or blocked as appropriate. A fixture, prior revision, HTTP response, or report marked pass cannot fill another evidence lane. |

## Return the original result or reconcile

If a duplicate case submission with the same server-recognized request
identity returns `200`, use the **same** case and original outcome (or read
that case to completion); do not submit another operation. A `503` or lost
acknowledgment is **not** proof that the initial start, decision, action or
effect did not happen. Do not automatically retry, send the same POST as a
probe, mint a replacement idempotency key, or clear state. Use the exact
tenant, actor, request identity and case binding to reconcile via authorized,
read-only case, hosted-operation, decision, effect and terminal audit
records. If these records do not establish authoritative state, stop and
escalate to the owner for manual resolution. Never execute an already
confirmed effect again. See the
[live evidence limits](../verification/README.md#live-evidence-and-current-gaps).

## Rollback and cleanup

Assess mixed binaries, schema, outstanding approvals, cases, sessions and
queued effects before changing service state. If needed and authorized,
coordinate drain or quiescence. For a separately authorized rollback of
**both** Container App images, use the two previously verified revision
names and the private [values file](README.md#scope-and-preflight), with the
resource group and `AZURE_API_CONTAINER_APP_NAME` and
`AZURE_WEB_CONTAINER_APP_NAME`:

```powershell
.\deployment\azure\rollback.ps1 -Apply -DeploymentMode AzureCli `
  -ValuesFile $ValuesFile -ApiRevision $ApiRevision -WebRevision $WebRevision
```

This reads historical images and applies them; it does not reactivate
revision settings, move a Foundry route, change Toolbox pins or restore
database/checkpoint state. For only one app, use the scoped
[image update procedure](README.md#selected-container-apps-image-update)
with a verified compatible prior digest. Check actual traffic and state
after either operation. If restoring both stops partway through, read back
both before any further write. A separately approved route rollback follows the
[route procedure](README.md#selected-hosted-route-change), with the current
and prior versions as the expected and target values.

There is no automatic downgrade. Restore database and checkpoint state only
from verified backups with scoped approval and a data-loss assessment.
Do not delete volumes, state, directory objects or resource groups as
routine rollback. [Azure teardown](azure/teardown.ps1) requires exact
environment confirmation and verifies the group tag; [Entra
teardown](azure/teardown-entra.ps1) checks exact display names and client IDs.
They are independent destructive operations, not deployment steps. Reconcile
any unknown deletion rather than replaying it.
