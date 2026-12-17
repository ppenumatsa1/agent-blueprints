# Container web runtime

The Dockerfile builds the locked Linux application and runs one non-root
Gunicorn worker. Use one replica and one active revision: SQLite is not a
multi-instance session backend. The image contains no private configuration,
client certificates, client secrets, corpus files, or test fixtures.

Set `KNOWLEDGE_MANAGED_IDENTITY_CLIENT_ID` to the dedicated user-assigned
managed identity attached to the container. Configure the single-tenant web
registration to trust that identity using an Entra federated identity
credential with audience `api://AzureADTokenExchange`. MSAL uses its assertion
only to authenticate the confidential web client. Protected Graph and Foundry
requests still use the signed-in user's delegated tokens, never the managed
identity's resource access token.
The authenticated page displays the name and account from the validated
sign-in session; if unavailable, it displays the validated tenant/object
identity rather than inventing an account name.

Configure the exact HTTPS callback, allowed host, tenant and client IDs,
SharePoint host, and fixed drive IDs privately. No drive IDs means an explicit
listing failure unless `KNOWLEDGE_SITE_PATH` and fixed `KNOWLEDGE_LIST_IDS`
are configured instead. In that case the same delegated user resolves each
list's actual drive through Graph's native path-addressed sites interface;
inaccessible lists are omitted without their metadata. IDs are never derived
from GUIDs or accepted from the browser. The Foundry project endpoint,
agent name and exact version must all be configured before Q&A runs; missing
configuration fails without a model call or fabricated response.
The pinned Projects SDK creates a native named-agent OpenAI client with
`allow_preview=True` and `get_openai_client(agent_name=...)`. Native conversations
and responses use that agent endpoint with the same delegated user credential;
responses pin `x-agent-version-override` to the configured version. This avoids
the project-wide authoring permission required by project conversation creation.
The endpoint must authorize the user with native Entra isolation and endpoint
invocation permissions. No user-identity impersonation header is supplied.
The server stores native IDs under `agent_conversation_id`, separate from
legacy project conversations; reset starts a new native conversation.

For a minimal single-replica ACA POC, explicitly select
`KNOWLEDGE_EPHEMERAL_SESSIONS=1`. Startup creates a protected temporary SQLite
directory and a cryptographically random session signing key, then applies
Django's migrations before serving. Restart/revision replacement discards
login sessions and conversation mappings and requires sign-in again; it does
not delete native Foundry conversations. This mode is not persistent memory,
a shared session service, or a claim that host-disk retention is verified.
Without that flag, supply the existing signing-key and protected-data-directory
configuration explicitly.

Use ACA HTTPS ingress on port 8000, managed-identity ACR pull, minimum and maximum
replicas of one, and readiness/liveness probes on `/healthz`. Set
each probe's HTTP `Host` header to the exact allowed ACA hostname; the default
`localhost` probe host is intentionally not an allowed public host. Set
`KNOWLEDGE_TRUSTED_TLS_PROXY=1` only with the trusted ACA ingress. Health is
unauthenticated and returns no configuration or dependency details. All data
operations remain authenticated and CSRF-protected. Gunicorn access logging is
off by default so OAuth callback query strings are not access-log payloads.

Agent and listing service failures are independent: an unavailable agent does
not hide a successful delegated listing, and a listing failure does not discard
a completed answer. Authentication failures still stop protected operations.
Failure logs record the operation and exception class, not prompts, tokens,
source metadata, partial answers, or upstream error bodies.
Explicit native MCP errors and noncompleted tool calls discard final model text,
even if the overall response says completed. Known embedded `isError`, explicit
error, and retrieval activity errors in bounded native envelopes also discard
model text, including when diagnostics are off. Unknown payloads do not become
verified nonerrors. Completed tool status alone does
not validate retrieval output, prove grounding, or establish source permissions.

The temporary `KNOWLEDGE_MCP_DIAGNOSTIC=1` opt-in emits a random per-turn
correlation in the authenticated response and an allowlisted operational log
record. It is off by default. When an SDK response is received, the record
includes a bounded summary of native MCP call metadata. A null summary means
the response was not inspected; an empty summary only means no call was
observed. Neither proves retrieval denial. The diagnostic does not establish
authoritative result or reference counts or prove source authorization.
Strictly recognized MCP result/content/structured-content and Search retrieval
envelopes add fixed known-path type metadata, structural record/reference
counts, and exact fixed-corpus native-title match counts. Unknown, malformed,
conflicting, truncated, or errored output keeps grounding counts unknown.
Record counts are not distinct-document counts. Native-title matches and
answer-text matches are separate observations.
The same opt-in can compare completed answer text in memory against bounded,
server-configured `KNOWLEDGE_MCP_DIAGNOSTIC_EXPECTATIONS` JSON filename lists
under fixed `finance` and `hr` keys. Only match counts, answer length, native
`【message_idx:search_idx†source_name】` marker counts, and rendered safe URL
citation counts are logged; no answer, filenames, citation text or URLs are
exported. Missing expectations and oversized answer inspection remain unknown.
These answer matches and citation-shaped markers do not establish native source
attribution, retrieval authorization, or correct grounding. Keep the flag off
between bounded experiments.
For runtime HTTP failures, it records only the last attempted native operation
(`conversations_create` or `responses_create`), the typed upstream status, and a
fixed error category. It never logs the exception message or response body.
If a native error names exactly one recognized provider action, only that
fixed allowlisted action is recorded; absent, ambiguous, or unsupported actions
remain `unknown`. This identifies a reported action, not the role to grant.

Successful health, a sign-in redirect, and offline/browser fixtures do not prove
live sign-in, source ACLs, native IQ delegation, model availability, citations,
Teams, voice, or exported telemetry privacy. Verify those boundaries separately.

The temporary `/diagnostics/agent-read` check is disabled unless both
`KNOWLEDGE_NATIVE_READ_PROBE=1` and `KNOWLEDGE_TELEMETRY_ENABLED=1` are selected.
It requires the validated signed-in user and rejects caller-supplied targets.
It reads only the server-configured agent version through the pinned Projects
SDK with that user's delegated credential, bounded timeouts, and no retry.
It creates no conversation or model response and returns no agent metadata.
A successful read is not proof of telemetry ingestion, retrieval, source
authorization, or grounded answers. Turn the probe off after the bounded check.

The observed named-agent IQ adapter returns `documents` containing each native
record's `id`, supporting `content`, `title`, `url`, and serialized `metadata`.
Source links bind these fields in the same record; repeated chunks of one URL
produce one link. Only exact approved HTTPS SharePoint URLs are linked.
When the provider URL is a backing-index/MCP URL, only the configured native
`metadata_spo_item_weburi` or `item_url` metadata field, directly or under
`sourceData`, can provide the original link. URLs are never reconstructed from
filenames, model text, marker indices, or document bodies.
The source list represents native retrieved documents, not a fabricated
per-claim marker mapping. Native inline markers remain unchanged.

Completed empty native output produces the fixed message "I couldn't find
accessible information for that question" without protected document names.
This is not a claim that the service returned an explicit authorization denial.
Malformed, unsupported, conflicting, or unlinked nonempty grounding fails
explicitly and does not become an empty/denied result. Fixed operational
grounding receipts retain only call/record/link counts and allowlisted URI
field-path counts, never IDs, source URLs, titles, passages, or model text.

Live integration has observed native supporting records but no allowed source
URI at the checked direct/configured metadata locations. This candidate
therefore rejects those positive answers with `NativeSourceUriUnavailable`;
its offline tests do not establish live citation acceptance or prove that
the adapter cannot expose the URI elsewhere. The operational fallback uses
the previous authenticated native client for uncited answers, not this
candidate's source-binding path. Do not present that fallback as verified
native citations, and keep its temporary diagnostics disabled.

Native source citations do not require direct SharePoint-original URLs.
Documented search-index citations can use native KB/MCP fallback links;
identify their kind honestly. The current candidate's stricter original-URI
binding is an implementation limit, not a requirement or proof that native
citations are unsupported. Any future support must use genuine observed
SDK annotations and exact configured targets, never arbitrary record URLs,
invented inline joins or custom REST retrieval.

Opt-in tracing starts once in the WSGI worker using
`KNOWLEDGE_TELEMETRY_CONNECTION_STRING` and the existing managed identity.
The exporter credential is separate from the SDK read's delegated user
credential. Worker shutdown flushes/closes tracing before closing the exporter
credential. Disabled tracing creates neither credential nor exporter.
Only the selected native `AgentsOperations.get_version` span is exported;
no web, model-content, Graph, or sign-in tracing is enabled. Outgoing trace
and baggage propagation is disabled. See `knowledge_agent.telemetry` for the
closed metadata allowlist.

The authenticated probe serializes read checks and flushes prior spans before
its SDK call. Its private fixed log separates the actual SDK HTTP status,
read outcome, selected native trace ID, exporter HTTP status/result, and flush
outcome. An unchanged prior trace cannot count as a fresh export. Native IDs
never appear in the response. A failed SDK read can still export a native
span; successful export/flush is not proof of stored telemetry. Verify ingestion
independently against the private native trace ID. Missing tracing initialization
fails the probe explicitly without invoking the SDK.
