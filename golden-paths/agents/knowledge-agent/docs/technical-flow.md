# Knowledge Agent end-to-end technical and data flow

The application has two separate source paths: administrative ingestion and
employee query. Neither path substitutes for the other. The
[4+1 architecture](architecture.md) shows runtime components; this page
follows data through the boundaries.

## Source preparation and indexing

```mermaid
flowchart LR
    SP["Synthetic SharePoint originals<br/>per-item permissions"]
    Ingest["Dedicated ingestion principal"]
    Extract["Native indexers and Content Understanding<br/>OCR, tables, figure descriptions"]
    Index["Search indexes<br/>content + source URI + permission projection"]
    Source["Foundry IQ knowledge sources"]
    KB["Foundry IQ knowledge base"]
    SP --> Ingest --> Extract --> Index --> Source --> KB
```

1. Synthetic source files remain in their original SharePoint libraries with
   native item permissions.
2. The dedicated ingestion principal and Search managed identity are
   configured for the native ingestion path. This identity is not the
   employee query identity.
3. Native indexing and Content Understanding extract content, including
   supported scans, tables and figures; the generated indexes retain native
   source and permission projections.
4. Foundry IQ knowledge sources and the knowledge base reference these native
   indexes. Generated Search objects are not hand-edited.

The six-file source fixture and its licenses/digests are described in the
[corpus manifest](../corpus/README.md). Component extraction and index
observations do not by themselves prove employee-level retrieval or answer
quality.

## Signed-in question path

1. The browser submits the question to Django in the validated user's
   server-side session.
2. Django selects the actor-bound native conversation and calls the configured
   ordinary Prompt agent using that user's delegated Foundry credential and
   the pinned agent endpoint/version.
3. For corpus facts the agent invokes the native `knowledge_base_retrieve`
   MCP tool. The project managed identity authenticates the Search connection;
   user source authority is a distinct, platform-mediated boundary.
4. The web adapter validates the native response, retrieval/tool completion,
   grounding and citation annotation/document binding. It allows only approved
   SharePoint original links; it does not fetch or reconstruct a citation.
5. Django renders the answer and any supported links. Where no validated
   grounding is available, no source link is rendered; failed or unknown
   retrieval does not become an authorized empty result.
6. History reads the same native conversation without calling the model.
   Reset detaches the current mapping; it is not native deletion.

The direct web-to-native authorization causality remains unverified; see
K05. Do not infer native denial from a model refusal, application substitution
or whitespace tool output.

## Privacy-safe telemetry path

The opt-in client tracing component uses a closed field projection and the
web managed identity to export selected SDK spans, fixed logs and aggregate
metrics. It does not establish server-side Foundry/Search/tool tracing,
content capture, per-person usage, complete causal correlation, or a general
error-path proof. See [observability and troubleshooting](observability.md).

## Data-flow sources

The implementation sources of truth are
[`web/services.py`](../src/knowledge_agent/web/services.py),
[`web/grounding.py`](../src/knowledge_agent/web/grounding.py),
[`agent.py`](../src/knowledge_agent/agent.py), and
[`web/urls.py`](../src/knowledge_agent/web/urls.py). Exact runtime
configuration belongs in the private operator handoff, not this public guide.
