# Setup and configuration

## Prerequisites

For the local Compose stack, install Docker with Compose and use existing,
authorized Entra SPA and API registrations. Register the SPA's exact loopback
origin, normally `http://localhost:8080`. Use Entra v2 tokens and see
[runtime permissions](order-resolution.md#decisions-and-recovery) for
reviewer scopes, roles, and case policy. Compose startup does not register
apps, assign roles, or verify deployed sign-in or OBO.

For direct local development, use Python 3.12, uv 0.9.26, Node.js 22, and a
disposable PostgreSQL database. From `backend`, run:

```text
uv sync --locked
```

Use the [workspace install and checks](development.md#static-checks) for
frontend dependencies. The API validates the schema on startup and does
not migrate it. The commands below target local Compose; use the [Azure
deployment guide](../deployment/README.md) for approved Azure migrations.

## Compose inputs

Set these in the invoking environment before running Compose from the project
root. Values must be application-owned; never commit secrets.

| Name | Default / purpose | Sensitivity |
| --- | --- | --- |
| `ENTRA_TENANT_ID` | Required tenant UUID | Configuration |
| `ENTRA_API_CLIENT_ID` | Required API client UUID and token audience | Configuration |
| `ENTRA_SPA_CLIENT_ID` | Required SPA client UUID | Public browser configuration |
| `ENTRA_API_APP_ID_URI` | Required API application ID URI, e.g. `api://<api-client-id>` | Public browser configuration |
| `POSTGRES_PASSWORD` | Required URL-safe password; retain securely for existing volumes | Secret |
| `BLUEPRINT_APPLICATION` | Defaults to `app.order_resolution.application:build_application` | Configuration |
| `BLUEPRINT_PORT` | `8080`, bound to loopback | Configuration |
| `NPM_REGISTRY`, `PYTHON_PACKAGE_INDEX` | Public default registries; optional approved build-time alternatives | No credentials in URLs |
| `OBO_ENABLED` | `false`; optional server-side delegation | Configuration |
| `OBO_ALLOWED_SCOPES` | Empty by default; comma-separated resource-qualified scopes required when OBO is enabled | Configuration |
| `OBO_MANAGED_IDENTITY_CLIENT_ID` | Preferred OBO credential: attached user-assigned identity federated to the API app; requires an Azure MI endpoint | Server configuration |
| `ENTRA_API_CLIENT_SECRET` | Existing OBO credential alternative; configure exactly one credential when enabled | Secret; never send to browser |

See [`compose.yaml`](../compose.yaml) for the full input list.

## Local Compose startup

Set the [Compose inputs](#compose-inputs) in the invoking environment. From
the Golden Path directory, build and migrate the disposable stack explicitly:

```text
docker compose build
docker compose run --rm api python -m app.order_resolution.migrations upgrade
docker compose up --wait
```

Open `http://localhost:8080` (or the selected loopback port). An anonymous
request to a protected API route should return `401`. This exercises the
local MAF lane, not Foundry or native Toolbox. The web build embeds only
public SPA configuration; rebuild after changes. Compose supplies the API
database URL and checkpoint path. `docker compose down` stops services but
preserves database and checkpoint volumes; changing the password input does
not rotate an existing database password.

## Direct backend and frontend inputs

For Azure hosted configuration and identity, follow the
[operator procedure](../deployment/README.md) and
[application security boundaries](azure-foundry/application-security.md),
not the local Compose configuration.

For API-owned Azure PostgreSQL, set `DATABASE_TLS_MODE=verify-full`,
`DATABASE_TLS_ROOT_CERT=system` or libpq-compatible `PGSSLROOTCERT=system` (or
the generated container CA bundle at
`/etc/ssl/certs/ca-certificates.crt`), and choose exactly one authentication
mode. `DATABASE_AUTH_MODE=managed-identity` forbids a password and obtains the
PostgreSQL scope only when opening a connection, using
`DATABASE_MANAGED_IDENTITY_CLIENT_ID` or the API UAMI. Password mode accepts
`DATABASE_PASSWORD` from a secret manager. Keep `DATABASE_URL` restricted to
runtime privileges and use `MIGRATION_DATABASE_URL` for explicit schema-owner
migrations. Configure bounded use with `DATABASE_POOL_MIN_SIZE`,
`DATABASE_POOL_MAX_SIZE`, `DATABASE_POOL_TIMEOUT_SECONDS`, and
`DATABASE_CONNECTION_MAX_LIFETIME_SECONDS`.

For direct local runs, supply `ENTRA_TENANT_ID`, `ENTRA_API_CLIENT_ID`,
`DATABASE_URL`, and a private `CHECKPOINT_ROOT`. Select
`BLUEPRINT_APPLICATION=app.order_resolution.application:build_application`
and `WORKFLOW_HOST=local` (the default). `CORS_ORIGINS` is an optional
comma-separated list of explicit origins; HTTP is accepted only for loopback.
OBO settings above also apply. The frontend reads the public
`VITE_ENTRA_TENANT_ID`, `VITE_ENTRA_SPA_CLIENT_ID`, and
`VITE_ENTRA_API_APP_ID_URI` at build/dev-server time. Compose maps these
from the corresponding non-`VITE_` inputs. Use separate authorized
registrations and never store a secret in a Vite variable.

See [development](development.md), [testing](testing.md), and
[troubleshooting](operations.md). The separate [offline infrastructure
guide](../infra/README.md) describes staged azd/IaC inputs; these do not
configure the local application or establish a working Azure deployment.
