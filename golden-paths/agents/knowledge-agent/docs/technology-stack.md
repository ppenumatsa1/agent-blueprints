# Knowledge Agent technology stack

These are checked-in source choices, not a live resource inventory. Direct
Python dependencies are pinned in
[`pyproject.toml`](../pyproject.toml); [`uv.lock`](../uv.lock) resolves the
complete Python dependency graph. The exact deployed image and native agent
version are private deployment evidence, not inferred from these pins.

## Runtime and direct dependencies

| Layer | Declared choice |
|---|---|
| Runtime | Python `>=3.12,<3.13`; container base `python:3.12.12-slim-bookworm`; one non-root Gunicorn worker. |
| Web | Django `6.1.4`; server-rendered HTML and same-origin forms. |
| Foundry client | `azure-ai-projects==2.12.0`; ordinary Prompt agent via named-agent endpoint. |
| Identity | `azure-identity==1.27.1`; `msal==1.40.0`; Entra delegated sign-in and server-side token cache. |
| Telemetry | `azure-core-tracing-opentelemetry==1.0.0b13`; `azure-monitor-opentelemetry-exporter==1.0.0b61`; `opentelemetry-sdk==1.45.3`. |
| Production server | `gunicorn==27.0.1` on non-Windows platforms. |
| Build | `hatchling==1.29.0`; Docker build copies the binary from `ghcr.io/astral-sh/uv:0.13.13`. |
| Development and verification | `mypy==2.4.1`, `django-stubs==6.1.3`, `ruff==0.17.6`, `pip-audit==2.10.1`, `pymupdf==1.26.7`, `defusedxml==0.7.1`. PyMuPDF is dev-only and carries AGPL/commercial licensing; it is not included in the production image. |

The project is a normal Python/Django application, not a React SPA, MAF
workflow or custom orchestration runtime. `uv==0.13.13` is the documented
standalone tool pin. The project uses the public Microsoft PyPI proxy in
`pyproject.toml`; do not regenerate the lock against different packages
without an explicit dependency change.

## Azure composition

The source IaC in [`infra/`](../infra/README.md) defines the dedicated
Foundry/Search/telemetry components. The architecture and
[operations guide](operations.md) explain the intended identities, source
authorization and configuration. IaC declarations and SDK pins do not prove
regional availability, deployed configuration, effective permissions or
runtime behavior.

## Source of truth

Use the direct version pins and lockfile, not this summary, to restore
dependencies. Use the container [Dockerfile](../Dockerfile) and the
[standalone development instructions](development.md) for reproducible
commands. CI's offline checks are defined in
[`.github/workflows/knowledge-agent.yml`](../../../../.github/workflows/knowledge-agent.yml).
