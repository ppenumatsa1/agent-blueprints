# Knowledge Agent — incomplete POC candidate

Standalone ordinary Microsoft Foundry prompt-agent reference using the Python
Azure AI Projects SDK. Native Foundry owns reasoning and short-term
conversations; Foundry IQ is the intended retrieval engine. There is no MAF,
LangGraph, custom RAG loop, custom ACL filter, or Copilot harness.

**Partially deployed; not an accepted Golden Path.** The current POC selects
Daisy, Elvia and Primary/Admin for K01-K05 and K07-K09. K07 is limited to
short-term continuity, recall, reset and owner isolation within the same valid
signed-in session; long-term memory and persistence across sign-out/sign-in are
deferred. Primary/Admin's actual three-department answer, claim-to-source
citations and same-identity original opens remain untested. The current
milestone is the core Entra-authenticated web experience, including native
ingestion, grounded citations, employee ACL enforcement, security,
observability and evaluations. Preserve the existing Teams and Voice
implementations, findings and documented limitations, but defer their delivery
and acceptance until the web Golden Path passes and stabilizes. K06 remains
available for that follow-on; it is not a current web exit criterion. “Memory”
means the selected native same-session conversation continuity, reset and
owner-isolation behavior (K07), not a new persistent memory store. The
[five-column acceptance report](verification/core-acceptance-report.md#result-at-a-glance)
is the sole current case-by-case status tracker. The selected
indexed-SharePoint architecture still has a documented incompatibility with
the target tenant's Conditional Access; do not weaken that policy. See the
[approved delivery plan](docs/delivery-plan.md),
[current evidence and gaps](verification/README.md), and
[operations guide](docs/operations.md), and
[demo/architecture review runbook](docs/demo-runbook.md). The
[architecture diagrams](docs/architecture.md) show the topology and evidence
status; the [core acceptance report](verification/core-acceptance-report.md)
consolidates the actual case results.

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
  digests and complete source licenses: four PDFs and two Operations DOCX
  samples with actual demo hierarchy imagery and ordered instructions.
  Manual source setup now has administrative readback of all six expected
  uploaded filenames and three scoped library ACLs. A scoped native HR
  body-indexing component has administrative source-matching evidence;
  actual persona IQ retrieval and image-grounded answers remain unverified.
- Foundation Bicep for dedicated Foundry/models, Search Serverless, telemetry
  and scoped operator/service roles. A separate connection uses project MI.
  Embedding, definition creation and scoped HR indexing have live observations,
  not healthy grounded per-user answering or general ingestion compatibility.
- Passwordless single-replica container web runtime. Actual administrator
  sign-in and six-file delegated listing were observed on its separately
  pinned deployment. Actual employee source listings were subsequently observed;
  native IQ authorization and end-to-end Q&A remain unverified.
  See the [runtime contract](src/knowledge_agent/web/README.md).
- Pinned native evaluation check/submit/collect harness and metadata-only
  metrics instructions. No native score, guardrail intervention, trace export,
  or current web acceptance is inferred from these tools; Teams/Voice evidence
  remains preserved and deferred.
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
can return unfiltered results if source context is absent: **do not release
for user retrieval** until the exact delegated path has passed
missing/expired/cross-user tests. Authorized synthetic acceptance probes must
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
