# Knowledge Agent — bounded POC

Standalone ordinary Microsoft Foundry prompt-agent reference using the Python
Azure AI Projects SDK. Native Foundry owns reasoning and short-term
conversations; Foundry IQ is the intended retrieval engine. There is no MAF,
LangGraph, custom RAG loop, custom ACL filter, or Copilot harness.

**Owner-accepted as a bounded POC with documented exceptions on December 20,
2026; not a fully accepted Golden Path.** The review baseline is
[`60f786b`](https://github.com/ppenumatsa1/agent-blueprints/commit/60f786be83164cc61325638f5505e0bacd8edd6a).
The unchanged K01-K09 table in the
[core acceptance report](verification/core-acceptance-report.md#result-at-a-glance)
is the sole current case-by-case tracker. Partial, Failed, Unverified and
Deferred assertions remain as recorded. In particular, the strict
zero-citation assertion for unsupported questions remains **Failed**; the
owner accepted the narrower behavior of abstention without fabricated facts
or citations.

## Start here

| Goal | Read |
|---|---|
| Understand user needs and bounded POC scope | [Business specification](docs/business-specification.md) · [Acceptance report](verification/core-acceptance-report.md#result-at-a-glance) |
| Understand components and boundaries | [4+1 architecture](docs/architecture.md) · [Identity flow](docs/identity-flow.md) · [End-to-end flow](docs/technical-flow.md) |
| Read browser contracts and pinned packages | [Technical specification](docs/technical-specification.md) · [Technology stack](docs/technology-stack.md) |
| Follow the user journey or state lifecycle | [User flow](docs/user-flow.md) · [Data, memory and conversation state](docs/data-and-state.md) |
| Build and verify offline | [Development](docs/development.md) · [Verification index](verification/README.md) |
| Troubleshoot or operate | [Observability](docs/observability.md) · [Operations](docs/operations.md) |
| Apply Factory practices | [Engineering standards applicability](docs/engineering-standards.md) · [Authoring guide](../../../factory/docs/creating-a-golden-path.md) |
| Review documented evidence or prepare the demo | [Core acceptance report](verification/core-acceptance-report.md) · [Demo runbook](docs/demo-runbook.md) · [Prototype backlog](docs/delivery-plan.md#prototype-backlog) |

The [`delivery plan`](docs/delivery-plan.md) preserves the approved scope,
source compatibility limits and deferred Prototype work. The
[architecture](docs/architecture.md) distinguishes design from evidence.
Teams and Voice work remains preserved and deferred; K06 is not claimed as
passed.

## What exists

- Read-only, explicit-tenant licensing/isolation/CA/publishing preflight.
- Actual pinned SDK `PromptAgentDefinition` with the native IQ MCP tool.
- MSAL authorization-code flow and server-side Django
  sessions; delegated-only agent invocation and Graph file listing. Browsers
  cannot choose actors or native conversation IDs. Missing/expired source
  authority has no app-identity fallback.
- Operator-only SharePoint library/upload/ACL automation with durable intents,
  configuration binding and no replay after an uncertain write. This has
  **offline tests only**, not live permission acceptance.
- Six immutable first-party source fixtures with a reproducible builder,
  digests and source licenses: four PDFs and two Operations DOCX samples.
  Selected employee answers, original opens and nine direct-native
  persona-by-department controls were observed; these are bounded slices,
  not full-case acceptance or proof of direct web-to-native denial causality.
  See the unchanged acceptance table for exact evidence and limits.
- Foundation Bicep for dedicated Foundry/models, Search Serverless, telemetry
  and scoped operator/service roles. A separate connection uses project MI.
  Embedding, definition creation and scoped HR indexing have live observations.
  Selected employee answers and original opens are described in the acceptance
  table; this is not general ingestion compatibility or full-case acceptance.
- Passwordless single-replica container web runtime. Selected Daisy, Elvia
  and Primary/Admin flows, same-persona original opens, short-term recall and
  history were observed on the isolated candidate. Full original-case
  acceptance, direct web/native authorization causality and several citations
  remain unverified. See the [runtime contract](src/knowledge_agent/web/README.md)
  and [acceptance report](verification/core-acceptance-report.md).
- Pinned native evaluation check/submit/collect harness and metadata-only
  metrics instructions. A selected safety score is not a guardrail
  intervention, and the complete model/tool/agentic/business evaluation
  coverage remains incomplete. Teams/Voice evidence remains preserved and
  deferred.
- Default-off [native SDK telemetry](src/knowledge_agent/telemetry.py)
  with pinned exporter/tracer dependencies and a closed metadata projection.
  It exports the SDK agent-version GET probe and, separately named, the SDK's
  native conversation/response spans for the question path. It does not trace
  server-side Foundry, tool, web or cross-channel work. Offline privacy tests
  are not K09 acceptance.

## Standalone development

Use Python **3.12** and uv **0.13.13**. Copy this directory outside the Factory;
there are no Factory runtime imports. Restore from the checked-in lock:

```powershell
uv sync --locked
uv run --no-sync ruff check src tests tools
uv run --no-sync ruff format --check src tests tools
uv run --no-sync mypy
uv run --no-sync python -m django test tests --settings=tests.settings -v 1
uv build --wheel
az bicep build --file infra\foundation.bicep --stdout > $null
```

The lock uses the public Microsoft package-feed proxy because direct PyPI
downloads were unavailable on the development machine. It contains no access
tokens or customer feed credentials. Do not silently regenerate it against
different versions. Production includes neither the corpus-rendering tools
nor their dev dependencies; PyMuPDF is an AGPL/commercial-licensed **dev-only**
PDF inspection/rendering dependency, not an MIT dependency.

`tests.settings` is explicitly offline and synthetic. It cannot authenticate
to a tenant or prove end-to-end delegation. Never deploy with it. Native agent
definition tests serialize the **installed SDK**, not a hand-written mock SDK.

## Read-only preflight

Put real configuration outside the checkout. The `knowledge-agent --config`
command reads the explicit tenant/subscription/persona mapping and preserved
deployment targets described in the operations guide. It does not sign in,
change CLI defaults, grant consent, or mutate resources. Exit `2` means one or
more observations failed, were blocked, or remain unverified; it is not an
authorization to change policy.

## Security boundaries

Source ACLs must be enforced by native Search using the actual end user's
source authorization. A project managed identity authenticating the IQ
connection is not that authorization. Some ACL-enabled source configurations
can return unfiltered results if source context is absent. The bounded POC
acceptance is not a general production release claim; any broader release
requires evidence for the exact delegated path and applicable
missing/expired/cross-user cases. Authorized synthetic acceptance probes must
preserve native permission filtering and their scoped authorization.
There is deliberately no token-in-structured-input workaround.

The web UI is text-first, autoescapes model/source text, accepts source links
only from the configured SharePoint HTTPS host, uses CSRF and no-store
responses, and exposes no arbitrary tool endpoint. Model instructions are
defense-in-depth, not the authorization mechanism. Native citation usability,
accessibility, production hosting and privacy-safe telemetry export all
require their own live observations.

## Optional SDK readback telemetry

`configure_native_tracing` is disabled unless explicitly selected by the
runtime owner. It accepts the dedicated component's private connection string
and the web managed-identity credential, never the signed-in user's delegated
credential. It grants no permissions and connects no Foundry server-side
stream. The exact component-scoped publisher role and separate verifier query
access must be established through the approved operating procedure.
The WSGI worker starts it only with `KNOWLEDGE_TELEMETRY_ENABLED=1`.
The authenticated fixed-target read probe additionally requires
`KNOWLEDGE_NATIVE_READ_PROBE=1`; turn it off after the bounded check.
Its private receipt separates delegated SDK status from MI export/flush status
and never returns native IDs or agent metadata to the browser.

The native Azure Core tracer, the SDK's own conversation/response instrumentation
and the Azure Monitor exporter retain trace/span IDs, timing and status for two
separately named groups. The agent-version GET probe is exported as
`native.agent.get_version`. The question path is exported only as
`native.conversation.create` and `native.response.create`, with a fixed
operation name and, on failure, an OpenAI SDK exception class name from a closed
list. A probe is never labelled as question-path tracing, and question spans
never update the probe's trace/result fields. The exporter drops every other
span; it removes unapproved values (including prompts, answers, conversation and
response IDs, model, host and token counts), URLs, identities, events, links,
trace state, status descriptions and host-derived resources.
SDK content capture, trace-context and baggage propagation, statsbeat, SDK
statistics, resource metrics, control-plane collection and offline storage are
disabled. The SDK's experimental GenAI tracing gate is enabled only so its native
spans exist. No Distro or incoming HTTP/log/metric auto-instrumentation is
installed. A denied or failed SDK call still exports a failure span with no
provider text; there is no HTTP status attribute on these spans.

An accepted export must still be correlated with the actual stored operation
and privacy-query evidence. Successful initialization, mocked transmission,
an HTTP ingestion response or a force-flush result alone is insufficient.
The [native privacy protocol](verification/native-acceptance.md#verify-privacy-before-enabling-trace-export)
continues to govern verification. These spans cover only the SDK client calls.
They do not establish agent-server, tool, source-authorization, web, Teams or
voice tracing, or K09 acceptance, and offline tests are not stored telemetry.
