# Order Resolution business service

This independently buildable sibling is included by Order Resolution generation
alongside the frontend, backend and hosted agent. Its cohosted mount is
**disabled by default** and has not been deployed.
The existing backend DTOs, policies, projections and controls remain canonical
until native identity, case authority and HITL behavior are verified for cutover.
Only the two existing read operations are exposed.
There is no new database/schema, seed action, migration, workflow, grant broker,
OBO exchange, approval endpoint or effect implementation here.

## Boundaries

`REST/MCP -> native resource-token validation -> BusinessAPI -> database`.
MCP has no database/query imports. Both adapters share the exact business
audience and deterministic operation/case checks. In the cohosted application,
this is the existing Application API Entra resource, not a second audience or
an application-generated workflow token. `Order.Support` plus
`Orders.Read` permits orders; `Order.Supervisor` plus the corresponding scope
permits each operation. IDs, arbitrary headers and run IDs convey no authority.
The existing `order_demo_case_orders` association constrains both projections.
DTO field names, bounds and synthetic projections match the current backend.

Native independent `fastmcp-slim[server]==4.2.6` (not `mcp.server.fastmcp`) and
`mcp==2.3.0` provide HTTP/MCP transport, JWT signature verification, remote
resource metadata and challenges. Additional checks require Entra v2 tenant,
exact issuer/audience, delegated `scp`, `oid`, allowlisted `azp`, resource roles,
and mandatory `exp`/`iat`/`nbf`. The documented native OBO actor facet
`xms_act_fct=11` retains the human `oid`; authorization still requires the
exact agent application `azp`, not its parent blueprint ID. Autonomous agent
subjects and agent user accounts (subject facets 11 and 13), application-only
tokens and unsupported actor representations are rejected. Live Toolbox
token and resource-role issuance remain **unverified**.

### Case-bound resource reads

The shared BusinessAPI validates the operation's delegated read scope and
native resource role before accessing the database. It then loads the current
case and applies its persisted policy:

- `assigned_reviewer`: same tenant, case owner or reviewer, policy version 1
  and a configured reviewer.
- `app_users`: same tenant, policy version 1, no assigned reviewer,
  and the native resource role `Workflow.User`.

Missing, invalid, expired or mismatched identity/case authority denies access
before any projection. Token expiry is checked again after database work.
Read tokens need neither `workflow.write` nor `workflow.approve`; those
operations retain their existing workflow-route policies. Workflow scopes
alone never authorize business reads. No second workflow JWT, role-copying
callback or persisted permission snapshot is used for these resource reads.

PostgreSQL uses workload managed identity (not delegated user login),
`sslmode=verify-full`, `sslrootcert=system`, bounded connection/statement/lock
timeouts and parameterized reads inside a repeatable-read/read-only transaction.
Actual database role privileges and MI/TLS connectivity are unverified. A
read-only module/transaction does not establish a least-privilege DB role or
process isolation.

## Local commands

Use Python 3.12 and keep environments, caches, builds and evidence outside the
checkout, in the assigned private scratch directory. From this project:

```powershell
$env:PYTHONDONTWRITEBYTECODE = "1"
$env:TEMP = $scratch
$env:TMP = $scratch
$env:RUFF_CACHE_DIR = "$scratch\ruff-cache"
$env:UV_CACHE_DIR = "$scratch\uv-cache"
python -m venv "$scratch\venv"
& "$scratch\venv\Scripts\python.exe" -m pip install -e ".[dev]"
& "$scratch\venv\Scripts\python.exe" -m unittest discover -s tests -v
& "$scratch\venv\Scripts\python.exe" -m ruff check . --no-cache
& "$scratch\venv\Scripts\python.exe" -m ruff format --check --no-cache .
& "$scratch\venv\Scripts\python.exe" -m mypy --cache-dir "$scratch\mypy-cache"
& "$scratch\venv\Scripts\python.exe" -m build --wheel --outdir "$scratch\dist"
```

`.env.example` contains only synthetic configuration. Environment variables must
be supplied explicitly; this package does not automatically load `.env` files.
The standalone ASGI factory is `business_service.app:create_app`. Once separately
authorized and configured, `python -m uvicorn business_service.app:create_app
--factory --host 127.0.0.1 --port 8000 --no-access-log` serves it without backend
imports. Constructing it performs no token/DB request. Reads require a current
native resource token and matching operation/case authority.

REST: `GET /cases/{case_id}/orders/{order_id}/summary?run_id=...` and
`GET /cases/{case_id}/orders/{order_id}/payment-summary?run_id=...`.
MCP: `/mcp`, tools `get_order_summary` and `get_payment_summary`, each accepting
`{"request":{"case_id":"...","order_id":"...","run_id":"..."}}`.
Native resource metadata is at `/.well-known/oauth-protected-resource/mcp`
for a root resource URL. The profile's opt-in cohost uses
`ORDER_RESOLUTION_NATIVE_BUSINESS_ENABLED=true`, mounts at `/api/business`,
and requires `BUSINESS_RESOURCE_URL` to match that external HTTPS resource.
It advertises origin-root resource metadata at
`/.well-known/oauth-protected-resource/api/business/mcp`.
External metadata and live identity behavior must be verified before cutover.

Tests use ephemeral RSA keys, synthetic JWTs, fake existing-table rows and the
real native MCP client/protocol adapter over in-process HTTP. They do **not**
establish live Entra/OBO/Toolbox behavior, consent, delegated agent roles,
cross-user HITL continuation, durable credential exclusion or PostgreSQL access.
Existing hosted workflow and approval controls are untouched.
