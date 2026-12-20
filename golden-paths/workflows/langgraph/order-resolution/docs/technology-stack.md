# Technology stack

These are source declarations, not evidence of deployed versions. Direct
pins and interpreter ranges differ from resolved lock contents and from the
actual image digest or managed-service version.

## Runtime and dependency sources

| Layer | Declared choices | Source and purpose |
| --- | --- | --- |
| API | Python `>=3.12,<3.13`, FastAPI `0.162.7`, Uvicorn `0.54.0`, psycopg `3.3.9` | [Manifest](../backend/pyproject.toml) and [lock](../backend/uv.lock); authenticated API and durable application state. |
| Hosted workflow | Python `>=3.12,<3.14`, LangGraph `1.3.2`, LangGraph PostgreSQL checkpointer `3.3.0`, Foundry Responses server `2.4.0`, MCP `1.30.0` | [Manifest](../hosted-agent/pyproject.toml), [Linux lock](../hosted-agent/requirements-linux.txt) and [local lock](../hosted-agent/requirements.txt); native graph, checkpoint and delegated Toolbox client. |
| Business REST/MCP | Python `>=3.12,<3.13`, Starlette `1.10.0`, FastMCP `4.2.6`, MCP `2.3.0` | [Manifest](../business-service/pyproject.toml) and [lock](../business-service/uv.lock); independently authorized synthetic reads. |
| Identity and browser | API Azure Identity `1.27.0`, MSAL `1.39.0`, PyJWT `2.15.1`; browser MSAL `5.29.1` and MSAL React `5.8.2` | [API manifest](../backend/pyproject.toml) and [frontend manifest](../frontend/package.json); delegated and workload identities have different authorities. |
| Studio | Node 22 build/CI, React `19.3.1`, Vite `8.3.8`, frontend TypeScript `7.0.2` | [Frontend manifest](../frontend/package.json), [workspace lock](../package-lock.json); the root lint tooling separately pins TypeScript `6.0.3`. |
| Persistence | PostgreSQL 17 in Compose and Azure declarations | Durable application records and separate native checkpoints; schema setup and privileges are operator actions. |

The [API Dockerfile](../backend/Dockerfile) exports the locked runtime graph
and installs dependencies by hash; its Python base is a tag. The
[hosted Dockerfile](../hosted-agent/Dockerfile) uses a digest-pinned base and
hash-locked Linux requirements. Neither choice alone proves source-to-image
or deployment provenance. See [development and verification](development.md).

## Azure candidate

The selected standalone path is LangGraph in a Foundry hosted agent using
Responses 2.0 and Toolbox custom MCP with delegated user authorization.
Azure Container Apps Consumption hosts the web/API and Business boundary;
the candidate foundation provides Basic ACR, PostgreSQL Flexible Server 17
(B2s, 32 GiB), Application Insights and Log Analytics in East US 2.
The candidate model is GPT-4.1-mini GlobalStandard, subject to verified
regional availability and quota. Public endpoints require authentication,
authorization and TLS; no private endpoint is included.

Foundation declarations are not evidence of running applications, database
access, OBO, hosted publication, telemetry or end-to-end behavior. Historical
observations and their limits are recorded separately in the
[deployment guide](../deployment/applications.md) and
[observability evidence](observability.md).
