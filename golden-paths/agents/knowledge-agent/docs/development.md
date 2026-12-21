# Knowledge Agent development and reproducibility

## Requirements and standalone boundary

Use Python **3.12** and **uv 0.13.13**. Build and test from this directory;
the application has no runtime import from the Software Factory or MAF
Order Resolution. The Python lock is authoritative and should not be
regenerated as an incidental documentation change.

```powershell
uv sync --locked
uv run --no-sync ruff check src tests tools
uv run --no-sync ruff format --check src tests tools
uv run --no-sync mypy
uv run --no-sync python -m django test tests --settings=tests.settings -v 1
uv build --wheel
az bicep build --file infra\foundation.bicep --stdout > $null
```

CI additionally compiles `infra/iq-connection.bicep` and audits the locked
runtime dependency export on Linux; its exact commands are in
[the Knowledge Agent workflow](../../../../.github/workflows/knowledge-agent.yml).

## Independent-copy check

To confirm the project has no dependency on its checkout path, copy this
directory to a clean temporary location outside the repository and run the
same lock restore, lint, formatting, type, offline Django test, wheel-build
and Bicep-compile commands there. The offline test settings use synthetic
responses and no cloud credentials. They do not prove live Entra, Foundry IQ,
SharePoint authorization, citations or deployment.

## Development safeguards

- Keep all credentials and tenant-specific configuration outside the checkout.
- Do not use `tests.settings`, Django's development server or mocked
  integrations for deployment.
- Modify dependency manifests only for a scoped dependency change, then
  update and review the lock intentionally.
- Keep dev-only PDF tooling and its license separate from the production image.
- For cloud operations, use the authorized operator procedure in
  [operations](operations.md); local build success does not authorize or
  prove a deployment.

## Project map

| Area | Purpose |
|---|---|
| `src/knowledge_agent/agent.py` | Native Prompt agent definition and IQ tool. |
| `src/knowledge_agent/web/` | Django views, delegated identity, native client, history, grounding and telemetry. |
| `infra/` | Foundry/Search/telemetry infrastructure definitions. |
| `corpus/` | Synthetic sample source manifest and license records. |
| `tests/` | Offline synthetic application and boundary tests. |
| `verification/` | K01-K09 cases, acceptance evidence and operator verification procedures. |

See the [technology stack](technology-stack.md) for direct dependency pins
and [engineering standards](engineering-standards.md) for applicable
repository practices.
