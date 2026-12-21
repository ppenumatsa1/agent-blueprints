# Mini E-commerce backend

Standalone Python 3.12 FastAPI application. The checked-in `uv.lock` pins resolved
versions; `pyproject.toml` defines supported ranges. No Factory runtime imports.
See [the shared contract](API-CONTRACT.md) and generated [OpenAPI](openapi.json).

## Run and integrate

From this directory:

```powershell
python -m uv sync --locked
# Supply approved runtime configuration through environment variables.
python -m uv run uvicorn mini_ecommerce.main:app --host 0.0.0.0 --port 8000 --no-access-log
```

| Environment variable | Purpose |
|---|---|
| `DATABASE_URL` | `postgresql+psycopg://<database-role>@<database-host>:5432/<database>`; no password for managed identity |
| `DB_AUTH_MODE` | `managed_identity` default; explicit `local` only for isolated development PostgreSQL |
| `AZURE_CLIENT_ID` | User-assigned managed identity client ID for this process (runtime, migration or job identity, never a personal identity) |
| `ENTRA_AUDIENCE` | This API app's access-token audience; configure Entra to issue v2 access tokens |
| `ENTRA_ADMIN_TENANT_ID` | Tenant allowed to supply the app's explicitly assigned Admin role |
| `ENTRA_SCOPE` | Delegated API scope, default `access_as_user` |
| `CORS_ORIGINS` | JSON array of approved frontend origins; defaults to no cross-origin access |
| `APPLICATIONINSIGHTS_CONNECTION_STRING` | Optional Application Insights exporter configuration |

`GET /me` creates/reuses the local profile from validated tenant/object IDs.
Do not post customer IDs, email addresses, roles, prices or totals from the UI.
The normal browser sign-in obtains a delegated access token; the backend checks
RS256 signature against Entra's fixed common JWKS endpoint, key issuer binding
when supplied by Entra, token issuer/audience/expiry/not-before/version,
organizational tenant, UUID tenant/object identifiers and delegated scope.
Admin additionally needs a signed `Admin` role from the configured admin tenant.
There is no local authentication-bypass switch. Tests substitute only a test
JWKS signing key; they still execute signature and claim validation.

All `/api/v1` business APIs, including the catalog, require the bearer token. Product
images are not served by the API: `image_url` is the static path
`/products/demo-001.svg` through `/products/demo-020.svg`, derived from the
`image_filename` column (a database check limits it to a lowercase `.svg` name, never a
path or URL). The frontend bundles and publicly serves those synthetic files, so no image
endpoint, storage account, storage identity or private-network dependency exists.

## Container image

`Dockerfile` and its allowlist `.dockerignore` are in this directory. Build context is this
directory (`golden-paths/apps/mini-ecommerce/backend`); only `pyproject.toml`, `uv.lock` and
`src/` enter the build. There are no build arguments or secrets. The build stage runs
`uv sync --locked --no-dev --no-editable` (uv 0.13.13, Python 3.12.12 slim); the final image
carries only the resulting `.venv` (no uv, tests, dev dependencies or sources), a non-root
`10001:10001` user and Debian's CA bundle (`SSL_CERT_FILE`), so PostgreSQL keeps
`verify-full`/system-CA TLS with Entra managed-identity authentication. The resolved
package index and sources come from the lock file; a build host needs access to them.

```powershell
docker build --file Dockerfile --platform linux/amd64 --tag <registry>/mini-ecommerce-backend:<tag> .
```

Run inputs: container port `8000`; the environment variables above (no database password;
never `DB_AUTH_MODE=local` outside isolated development); ingress probes `GET /health/live`
(liveness) and `GET /health/ready` (database connectivity). The default command is
`uvicorn mini_ecommerce.main:app --host 0.0.0.0 --port 8000 --no-access-log`. The same image
runs `mini-ecommerce migrate` and `mini-ecommerce seed` by command override with the migration
identity's `AZURE_CLIENT_ID`/`DATABASE_URL`. The scheduled-job executable is not in this image:
the job image can start `FROM` this image (its `.venv` provides `mini_ecommerce.fulfillment`),
add the separately owned job package and run `python -m fulfillment`.

## Schema and operational boundaries

Backend alone owns `models.py` and packaged Alembic migrations. API startup
never creates or migrates schema. Use the authorized migration identity, not
the application CRUD identity:

```powershell
python -m uv run mini-ecommerce migrate
python -m uv run mini-ecommerce seed
python -m uv run mini-ecommerce openapi --output openapi.json
```

Migration invocation obtains a transaction advisory lock and applies the Alembic
head only when missing. Twenty synthetic product inserts are repeat-safe and
never reset existing stock. No credentials or real user profiles are seeded.
Products reference `demo-001.svg` through `demo-020.svg` by filename only; the frontend
owns those static asset files.
The `User` model intentionally does not store a display name/email.

The runtime identity needs connect, schema usage and CRUD on business tables;
it needs no schema DDL, role management or Alembic-version writes. The migration
identity owns DDL and seeding. The separate job identity needs select access to
eligible order/payment fields, update on orders' status/updated_at, and insert
on status events/notifications, plus necessary FK/reference access. Grants and
their live verification are infrastructure-owner responsibilities, not implied
by successful local superuser tests.

`FulfillmentRepository(session_factory(engine))` implements the separately owned
job adapter in `mini_ecommerce.fulfillment`. It rechecks paid-success, expected
status and cutoff under a row lock; the update, unique status event and unique
recipient notification commit together. Legal transitions are Accepted ->
Processing -> Scheduled -> Delivered. There is no HTTP fulfillment endpoint.
The job owns scheduling/clock configuration and its executable; backend CLI
contains migrate/seed and offline OpenAPI generation. The job can use
`repository_from_environment()` as a context manager; only `DATABASE_URL`,
`DB_AUTH_MODE` and `AZURE_CLIENT_ID` are read for that factory and migrations.

Checkout and cart writes serialize on a user row, while multi-product stock rows
lock in UUID order across customers. All successful checkout effects share one
transaction. The durable per-user/key payment row holds the scenario, original
cart/price fingerprint, total and outcome, including a declined attempt with no
order. Replay rules are in the shared contract. A connection loss around commit
is ambiguous: retry with the **original key and scenario**, never invent a new
key until the original result is reconciled.

Unexpected database errors return 503 with correlation ID; exception text, SQL
parameters and credentials are not exposed. PostgreSQL connect timeout is 10s,
statement/lock waits are bounded by a 15s statement timeout, and pool waits are
10s. Managed identity fetches a current token for each new connection and forces
verify-full/system-CA TLS. The container image supplies the system CA bundle.

## Local verification

Use an isolated PostgreSQL 17 database whose name ends `_test`. The tests delete
all business records in that test database; never target deployed/shared data.
For example, start a disposable **loopback-only, synthetic** PostgreSQL container
with local trust authentication and an ephemeral host port:

```powershell
docker run --name mini-ecommerce-test --detach --publish 127.0.0.1::5432 --env POSTGRES_HOST_AUTH_METHOD=trust --env POSTGRES_DB=mini_ecommerce_test postgres:17-alpine
docker port mini-ecommerce-test 5432
$env:TEST_DATABASE_URL = 'postgresql+psycopg://postgres@127.0.0.1:<reported-port>/mini_ecommerce_test'
python -m uv run ruff check src tests
python -m uv run ruff format --check src tests
python -m uv run mypy
python -m uv run pytest -q
python -m uv build
python -m uv run bandit -r src -q
python -m uv export --locked --no-dev --no-emit-project --format requirements-txt --output-file <private-runtime-requirements.txt>
python -m uv run pip-audit -r <private-runtime-requirements.txt> --disable-pip --no-deps
docker stop mini-ecommerce-test
docker rm mini-ecommerce-test
```

Tests use real PostgreSQL, the checked-in Alembic migration, twenty seeded
products and locally signed synthetic access tokens (not Entra sign-in).
They exercise server totals, success/decline effects, durable replay/conflict,
concurrent replay and last-stock contention, tenant/object ownership, Admin
denials/audit, signature/issuer/audience/time/scope denials, fulfillment and
privacy-safe application logs. No SQLite replacement is used.

Application logs contain outcome codes/correlation, not tokens, claims, request
bodies or customer text. Disable default web-server access logs as above.
Optional Azure Monitor exports API/SQLAlchemy traces; live exported privacy and
end-to-end correlation, real Entra sign-ins, managed identities/TLS/grants
and deployed E2E remain separately **unverified** until
the coordinator's authorized deployment and acceptance work. CI/Factory
documentation and scan-policy aggregation are coordinator-owned. No AI or model
evaluation applies.
