# Local development

Use synthetic data and authorized development identities. Compose is the
simplest integrated path: it publishes only the loopback web port and runs
the local MAF workflow, not Foundry or native Toolbox. For Azure use the
[deployment procedure](../deployment/README.md), not these settings.

## Local Compose startup

Install Docker with Compose. Use existing authorized Entra SPA and API
registrations with v2 tokens. Register the exact SPA redirect origin, normally
`http://localhost:8080`; if you change the web port, register the new origin.
Compose does not create registrations, grant consent, assign roles, or prove
deployed OBO. See [identity flow](identity-flow.md) for scopes and roles.

Set these inputs in the launching environment. Keep credentials and
tenant-specific configuration out of Git, images and browser bundles.

| Input | Purpose |
| --- | --- |
| `ENTRA_TENANT_ID`, `ENTRA_API_CLIENT_ID` | Required tenant and API client UUIDs; the API client ID is the token audience. |
| `ENTRA_SPA_CLIENT_ID`, `ENTRA_API_APP_ID_URI` | Required public SPA client UUID and API URI such as `api://<api-client-id>`. |
| `POSTGRES_PASSWORD` | Required URL-safe secret for the local disposable database. Keep the original securely if reusing the volume. |
| `BLUEPRINT_PORT` | Optional loopback port; defaults to `8080`. |
| `BLUEPRINT_APPLICATION` | Defaults to `app.order_resolution.application:build_application`. |
| `NPM_REGISTRY`, `PYTHON_PACKAGE_INDEX` | Optional approved build indexes; no credentials in URLs. |
| `OBO_ENABLED`, `OBO_ALLOWED_SCOPES` | OBO defaults to off. If selected, supply explicit comma-separated resource-qualified scopes. |
| `OBO_MANAGED_IDENTITY_CLIENT_ID`, `ENTRA_API_CLIENT_SECRET` | If enabling OBO, select exactly one server-side credential. The preferred federated managed identity needs an Azure identity endpoint; a secret from an approved store is an alternative, never a browser input. |

See [Compose configuration](../compose.yaml) for the full list and mappings.
From the Golden Path root:

```powershell
docker compose build
docker compose run --rm api python -m app.order_resolution.migrations upgrade
docker compose up --wait
```

Open the selected loopback web origin. An anonymous request to a protected
API route should return `401`. The web image embeds only the public SPA
configuration; rebuild after changes. Compose supplies the API database URL
and private checkpoint volume. To stop while keeping both volumes:

```powershell
docker compose down
```

Changing `POSTGRES_PASSWORD` does not rotate the password in an existing
database volume. Volume deletion is destructive; see
[operations](../deployment/operations.md).

## Direct development

Use Python 3.12, uv 0.9.26, Node.js 22 and an accessible disposable PostgreSQL
database. Hosted-agent checks use Python 3.13 independently. From the Golden
Path root, install from the checked-in locks:

```powershell
uv sync --locked --project backend
npm ci
```

Supply `ENTRA_TENANT_ID`, `ENTRA_API_CLIENT_ID`, `DATABASE_URL` and a private
`CHECKPOINT_ROOT` to the API process. Use the application factory above and
`WORKFLOW_HOST=local` (the default). `CORS_ORIGINS` is an optional explicit
comma-separated allowlist; HTTP is accepted only for loopback. The optional
OBO settings above also apply. The API validates schema on startup; it does
not migrate it. For this disposable database only, initialize the schema
explicitly, then start the backend from `backend`:

```powershell
uv run --locked python -m app.order_resolution.migrations upgrade
uv run --locked uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload --no-access-log
```

On Windows, when developing the asynchronous PostgreSQL activity stream, add
`--loop asyncio:SelectorEventLoop`, including when omitting `--reload`.
Psycopg async connections do not support the default Proactor loop. An
embedded ASGI host also needs a compatible running loop. This does not replace
the process-wide policy. Windows Selector socket and async subprocess/pipe
limitations still apply; this is not production capacity evidence or a
change to Linux container startup.

In another shell, set public `VITE_ENTRA_TENANT_ID`,
`VITE_ENTRA_SPA_CLIENT_ID` and `VITE_ENTRA_API_APP_ID_URI` and run from the
Golden Path root:

```powershell
npm run dev --workspace frontend
```

Vite prints its loopback URL and proxies `/api` to port 8000. Register that
exact Vite origin as a development SPA redirect. Interactive sign-in needs
valid Entra configuration even though the synthetic workflow does not need
a model. Do not expose reload servers publicly or put secrets in `VITE_`
variables.

## Hosted-agent environment

Use an isolated Python 3.13 environment with `python` resolving to that
environment. From the Golden Path root, install the hashed hosted dependencies
for the publisher and independent hosted verification:

```powershell
python -m pip install --require-hashes -r .\hosted-agent\requirements.txt
```

This installs dependencies, not a deployed host. See
[deployment](../deployment/README.md#selected-hosted-publication) for
publication or [verification](../verification/README.md#isolated-checks) for
credential-free tests.

## Debug and verify

- Use [operations](../deployment/operations.md#troubleshooting) for logs
  and startup/recovery failures, and [observability](observability.md) for
  the meaning of signals. Do not log tokens, payloads or credentials.
- Use the [engineering standards](engineering-standards.md) for exact
  format, lint and type commands and the enforcing versus diagnostic CI scope.
- Use [verification](../verification/README.md) for isolated regressions.
  Tests use synthetic identities, not an interactive login bypass.
  See [data and state](data-and-state.md) for state boundaries.
