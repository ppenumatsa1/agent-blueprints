# Technology stack

These are source declarations, not evidence of deployed versions. Direct
pins and interpreter ranges differ from resolved lock contents and from the
actual image digest or managed-service version.

## Runtime and dependency sources

| Layer | Declared choices | Source and purpose |
| --- | --- | --- |
| API | Python `>=3.12,<3.13`, FastAPI `0.162.7`, Uvicorn `0.54.0`, psycopg `3.3.9` | [Manifest](../backend/pyproject.toml) and [lock](../backend/uv.lock); authenticated API and durable application state. |
| Hosted workflow | Python `>=3.12,<3.14`, LangGraph `1.3.2`, LangGraph PostgreSQL checkpointer `3.3.0`, Foundry Responses server `2.4.0`, MCP `1.30.0` | [Manifest](../hosted-agent/pyproject.toml), [Linux lock](../hosted-agent/requirements-linux.txt) and [local lock](../hosted-agent/requirements.txt); native graph, checkpoint and delegated Toolbox client. |
| Hosted SDKs | AgentServer Core `2.3.1b1`, Azure AI Projects `2.11.0`, Azure Core `1.41.0`, LangChain OpenAI `1.8.0`, Pydantic `2.14.4`, psycopg `3.3.2` | Hosted manifest pins; Python 3.13 is the Linux build/CI target, not an API interpreter upgrade. |
| Business REST/MCP | Python `>=3.12,<3.13`, Starlette `1.10.0`, FastMCP slim `4.2.6`, MCP `2.3.0` | [Manifest](../business-service/pyproject.toml) and [lock](../business-service/uv.lock); independently authorized synthetic reads. |
| Identity and browser | API Azure Identity `1.27.0`, MSAL `1.39.0`, PyJWT `2.15.1`; browser MSAL `5.29.1` and MSAL React `5.8.2` | [API manifest](../backend/pyproject.toml) and [frontend manifest](../frontend/package.json); delegated and workload identities have different authorities. |
| Studio | Node 22 build/CI, React `19.3.1`, Vite `8.3.8`, frontend TypeScript `7.0.2` | [Frontend manifest](../frontend/package.json), [workspace lock](../package-lock.json); the root lint tooling separately pins TypeScript `6.0.3`. |
| Persistence | PostgreSQL 17 in Compose and Azure declarations | Durable application records and separate native checkpoints; schema setup and privileges are operator actions. |
| Telemetry | OTel API/SDK `1.45.2` in API/hosted; Azure Monitor exporter `1.0.0b59`; hosted HTTPX instrumentation `0.66b2` and Azure tracing bridge `1.0.0b13` | Component manifests. Business permits OTel API `>=1.45.2,<1.45.4` and resolves `1.45.3`; do not confuse its lock with the API lock. |
| Build tooling | `uv 0.9.26`, Dockerfile pip bootstrap `26.2`, Ruff `0.14.13` | [CI](../../../../../.github/workflows/ci.yml), component manifests and Dockerfiles. These are tooling pins, not a runtime or release attestation. |

Both hosted locks resolve LangGraph Checkpoint `4.3.2`, LangGraph SDK
`0.4.16`, LangChain Core `1.9.2` and LangSmith `0.16.11`. The API and
Business locks resolve Pydantic `2.14.3`; the hosted runtime separately pins
`2.14.4`. The native Toolbox client uses MCP `1.30.0` while the Business
server uses MCP `2.3.0`; these are independent protocol participants and
packages, not a shared environment to force into one version.

Python `uv.lock` registry sources are `https://pypi.org/simple`; the npm
lock records tarballs from `https://registry.npmjs.org/`. Dockerfiles expose
`PYTHON_PACKAGE_INDEX` for an approved HTTPS mirror, defaulting to PyPI.
On restricted networks the approved public package mirrors are
`https://packagefeedproxy.microsoft.io/pypi/simple` and
`https://packagefeedproxy.microsoft.io/npm/`. Preserve the checked-in locks,
integrity hashes and scanner inputs when selecting a mirror; never disable
certificate verification or regenerate a lock merely to make a download work.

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

LangGraph supplies the native state, interrupt and checkpoint primitives;
FastAPI keeps explicit authenticated commands and authoritative synthetic
effects outside model output. PostgreSQL supports durable records and
independent native continuation, while the shared Studio wire contract does
not require an MAF runtime dependency. Foundry Responses and Toolbox retain
the selected managed-host and delegated-tool boundaries. Consumption
Container Apps and public HTTPS are the selected isolated POC deployment
choices, not a Production network or capacity claim.

The current hosted workflow selects summary tools from the declared intent
and evaluates deterministic rules. It does not use the quality runner's
GPT-4.1-mini helper as a runtime model stage. A declared model deployment or
fixture score must not be presented as live model-mediated workflow evidence.

Foundation declarations are not evidence of running applications, database
access, OBO, hosted publication, telemetry or end-to-end behavior. Historical
observations and their limits are recorded separately in the
[deployment guide](../deployment/applications.md) and
[observability evidence](observability.md).
