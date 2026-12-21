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

The authenticated **Conversation history** link reads the current session's
native conversation items through the same delegated named-agent client.
It displays user text and completed assistant text oldest first, following
native pagination, with the same exact annotation-bound original citations
used by the answer view. It never accepts a conversation ID or cursor from
the browser and never displays tool payloads or reasoning. No local transcript
copy is stored. Read failures and histories exceeding 500 native items or
256 KiB of displayed text produce an explicit error, not partial history.
Viewing history does not invoke a model or replay a question.
Historical answers are previously stored conversation content, not a new
retrieval or a fresh SharePoint permission evaluation. Native conversation
ownership must not be interpreted as proof that source ACL changes have been
reapplied to stored messages. Source access is checked independently by
SharePoint when an original-document link is opened; that does not reauthorize
the historical answer text. Revocation behavior for stored native items is
unverified and no application-side ACL substitute is added here.
New conversation removes only the current session's native conversation link;
it does not delete the previous native conversation. Signing in again and
ephemeral runtime replacement also detach the current history. This is
current-session history, not cross-session recovery or long-term memory.
Native history access and its returned citation fields require independent
live verification with both authorized employee accounts; offline fixtures
do not establish the deployed items endpoint's behavior or permissions.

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
The same opt-in records `conversation_reused` from the existing server-side
conversation mapping, not from missing telemetry spans. After completed native
response and grounding validation, `native_answer_text_length` records the
native text length before application projection; lengths above 65,536
characters remain null in the emitted record.
`zero_grounding_suppression_applied` is true only when the existing zero-grounding
guard substitutes the neutral answer, and false when that decision is reached
without substitution. Unevaluated fields
remain null. The existing `answer.text_length` still describes the accepted
application text, not the pre-projection native text. Only strict booleans and
bounded integer lengths are emitted; no native text or conversation ID is
included. Matching lengths do not establish marker identity, correct recall,
or native use of conversation context. These observations do not change the
guard or authorize a different answer.
The same opt-in can compare completed answer text in memory against bounded,
server-configured `KNOWLEDGE_MCP_DIAGNOSTIC_EXPECTATIONS` JSON filename lists
under fixed `finance`, `hr`, and `operations` keys. Only match counts, answer length, native
`【message_idx:search_idx†source_name】` marker counts, and rendered safe URL
citation counts are logged; no answer, filenames, citation text or URLs are
exported. Missing expectations and oversized answer inspection remain unknown.
The same opt-in recognizes the observed named-agent `documents` envelope before
application answer filtering. Its per-call receipt includes a bounded
`records_by_source_index` histogram (native integer indices 0 through 9 and
`other`) and exact configured `finance`/`hr`/`operations` title-group counts
plus `other`. Group counts require all three nonoverlapping filename groups;
missing titles or configuration remain unknown. Indices are not mapped to
departments, documents, markers or permissions. Empty `documents` is counted
as zero; whitespace-only, malformed and uninspected output remains unknown,
with a separate whitespace flag. Counts are attached to the existing
per-request UUID in the response's `X-Knowledge-Diagnostic` header and hidden
`data-diagnostic-correlation` HTML attribute, not visible page text, without
logging native record values.
Completed raw SDK annotations are inspected before application grounding or
answer filtering. Fixed annotation-type, HTTPS-host-class, actual URL-policy,
nonblank-title and valid-span counts distinguish missing annotations from
renderer rejection. Host class alone is not policy approval, span validity is
observational (not a rendering prerequisite), and accepted counts describe
annotation instances, not distinct documents. Missing, malformed or oversized
inspection is unknown rather than zero.
The same bounded experiment parses the observed native `documents[].metadata`
JSON string in memory. It counts only fixed known fields (`item_url`,
`metadata_spo_item_weburi`, `citationUrl`, `ref_id`), original-host URL fields,
and exact document-ID or native metadata-reference-ID equality against native
marker references and SDK `file_citation.file_id`. No normalization, ordinal,
filename or substring joins are used. Distinct reference/ID and repeated
document-ID/metadata-reference-ID counts distinguish repeated matches from
unique identities. Per-record conflicting original URLs
are counted separately. Positive equality counts alone do not establish a
documented binding, cross-record uniqueness, retrieval authorization, or
permission to render a source; this observation does not change rendering.
Values, arbitrary metadata keys, IDs and URLs are never exported.
The observer also reports fixed metadata length, emptiness, strict JSON root and
bounded nesting categories. A second diagnostic-only decode is attempted only
when the first root is a string; it never changes grounding or links. Exact
left and right marker-component comparisons and ID lexical classes are counts,
not source bindings. The in-memory native-query comparison emits only a
boolean or unknown; an unknown JSON shape is not a transport failure or
evidence of an authorization denial. Recognized Retrieve responses expose
only fixed documented reference-field presence counts, never field values.
These answer matches and citation-shaped markers do not establish native source
attribution, retrieval authorization, or correct grounding. Keep the flag off
between bounded experiments.
For runtime HTTP failures, it records only the last attempted native operation
(`conversations_create` or `responses_create`), the typed upstream status, and a
fixed error category. It never logs the exception message or response body.
If a native error names exactly one recognized provider action, only that
fixed allowlisted action is recorded; absent, ambiguous, or unsupported actions
remain `unknown`. This identifies a reported action, not the role to grant.
For HTTP 400, only fixed recognized error codes are recorded; unsupported
codes remain unknown. For HTTP 429, a fixed allowlist of provider codes and a numeric
`Retry-After` value bounded to one day can be retained; unsupported codes stay
`unknown` and nonnumeric or out-of-range retry metadata stays null. No raw
body/header, automatic retry or timeout change is introduced.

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

The observed named-agent IQ adapter returns `documents` containing native
record IDs and supporting content. This envelope distinguishes a valid
nonempty retrieval from an empty result; original-file URLs are not an answer
gate. Record URLs, serialized metadata, document IDs, model-written markers,
filenames, and passages never create SDK citation annotations.
For the observed native serialized-source-data shape, a completed SDK
`url_citation.url` can exactly match native `documents[].url` values.
With a nonblank annotation title and valid text span, the app strictly
decodes each matching record's `content` once as a bounded JSON object.
Supported source-data profiles have nonempty `id`/`content` fields (the
observed SharePoint shape) or `chunk_id`/`chunk` fields (the configured
Content Understanding chunk shape). These identity fields validate the
wrapper, never join citations. Only the known top-level
`metadata_spo_item_weburi` and `item_url` fields can supply an original link.
Each supplied URI must pass the existing SharePoint-host HTTPS policy, and
all matching records and their fields must agree on exactly one original
URI. Repeated records with that same binding follow the existing link
deduplication. No metadata recursion,
marker/ID/title/ordinal join, URL construction, lookup, or extra credential
is involved. Conflicting record URL matches, malformed or oversized JSON,
double-encoded/nested wrappers and conflicting or untrusted original URIs
yield no mapped link; source-decoding and ambiguous-binding warnings contain
fixed reasons only. The answer and native marker text remain unchanged.
Human-readable native annotation titles are preserved. When the annotation
title is itself URL-like, the link instead uses one bounded, non-URL
`metadata_spo_item_name` or `title` from those same exactly bound source records.
Missing, invalid or conflicting names use a descriptive generic citation label,
not inferred document metadata. Names never join or authorize sources. Existing
deduplication can collapse multiple chunks with the same original URI and
friendly name into one document link; inline markers remain untouched.
This adaptation does not infer a link for an unannotated record.

That describes application rendering behavior, not acceptance. For this
task's K01-K04 cases, require usable genuine native links to the exact original
SharePoint items; a KB/MCP fallback link alone does not meet the stated
requirement. Synthetic SDK-shaped regression tests establish the adaptation's
local behavior, not deployed employee citation or authorization acceptance.

Links require nonempty current-turn native grounding and actual `url_citation`
annotations on completed SDK response messages. The allowed targets are the
configured SharePoint host or, when
explicitly selected, the exact `KNOWLEDGE_KB_MCP_ENDPOINT` including its query.
This optional setting defaults empty and must come from the approved existing
agent tool configuration, never a question or native record. No arbitrary
Search host, path prefix, Documents-Get URL, or REST lookup is enabled.
HTTPS, no user information/explicit port/fragment, and no whitespace/control
characters are required for KB-native links. Such links are explicitly labeled
"Knowledge-base-native citation (not an original-file link)" because a Search
index's native citation may point to its KB MCP endpoint rather than a file.
No annotation means no supported link, not an unavailable answer. Native inline
reference markers remain unchanged and are never guessed into links.

SDK-annotation-bound link rendering is this application's selected safe path, not a
claim that the platform supports no other citation contract. The first-party
[IQ connection guide](https://learn.microsoft.com/azure/foundry/agents/how-to/foundry-iq-connect)
documents native message/search/source markers and KB MCP fallback URLs, but
does not define a marker-to-`documents` join for the observed adapter envelope.
The [raw MCP contract](https://learn.microsoft.com/azure/search/agentic-retrieval-how-to-retrieve#review-the-mcp-response)
instead shows JSON records with `ref_id` under text content, without the REST
retrieve action's separate references array. Those distinct contracts must not
be conflated. Retained structural evidence cannot establish how the adapter's
record IDs or source-group indices bind to answer markers. The serialized
source-data adaptation above instead uses the observed exact unique
annotation-URL/document-URL binding; it does not interpret opaque
`documents[].metadata` as source data. Marker ordinals, source-name matching,
guessed IDs, or a common KB URL attached to every marker do not supply a binding.

Completed empty native output produces the fixed message "I couldn't find
accessible information for that question" without protected document names.
This is not a claim that the service returned an explicit authorization denial.
Malformed, unsupported, or errored native grounding fails explicitly and does
not become an empty/denied result. A completed MCP call other than the configured
`knowledge`/`knowledge_base_retrieve` tool is also rejected, rather than treated
as inspected retrieval. A response without any MCP call may be an ordinary
conversation or follow-up, so its text remains available without source links
but its factual grounding is unverified; model instructions alone do not prove
that retrieval occurred.
Even nonempty retrieval does not by itself prove every claim is supported.
Fixed operational grounding receipts retain
only call/record counts, never IDs, source URLs, titles, passages, arbitrary
metadata keys, or model text.

Earlier live candidates wrongly required an original-file URI and returned
`NativeSourceUriUnavailable` when no URI was found at their checked paths.
That restriction is removed here. Existing receipts captured only rendered
link counts after SharePoint filtering, not the SDK annotations themselves;
they cannot prove native annotations present or absent. The corrected path
is offline-tested. Its worker image was healthy, but one actual Finance turn
failed unavailable/no Answer. The already-submitted HR turn matched approved
claims with zero rendered supported links; native citation binding remains
unverified. The restricted HR turn was not submitted after abort. A nearby
SDK timeout is not request-correlated root-cause evidence.
One authorized rollback restored the authenticated uncited native-client
`a77fb50` fallback: Healthy/latest=ready/one/all traffic/health204, all three
flags off, optional KB/expected-title/telemetry destination absent. Fresh
recovery Finance verification passed the functional original-source comparison
on one question,390characters/two markers/zero rendered supported links;
native binding remains unverified. Symptom absence on this turn is not
root-cause evidence. No HR/nonce cases were repeated on recovery.
Employee windows were released for user rehearsal; all UI/deployments are frozen, older
diagnostics stay disabled, and full cited demo is not ready. Image source
and public PR head remain distinct; new telemetry code is not deployed.

Native source citations do not require direct SharePoint-original URLs.
Missing rendered links alone do not disprove genuine native reference,
source and passage binding; that binding still needs actual evidence.

Opt-in tracing starts once in the WSGI worker using
`KNOWLEDGE_TELEMETRY_CONNECTION_STRING` and the existing managed identity.
The exporter credential is separate from the SDK read's delegated user
credential. Worker shutdown flushes/closes tracing before closing the exporter
credential. Disabled tracing creates neither credential nor exporter.
Only the selected native `AgentsOperations.get_version` probe span and the SDK's
native conversation/response question-path spans are exported, under separate
fixed names, together with a fixed `application.question` parent around the
authenticated answer's provider-call scope. The parent records no arguments,
identities, question or exception text; native SDK children retain their
actual parent/trace relationship. No HTTP web autoinstrumentation, model-content,
Graph, or sign-in tracing is enabled. Outgoing
trace and baggage propagation is disabled. See `knowledge_agent.telemetry` for the
closed metadata allowlist.

The authenticated probe serializes read checks and flushes prior spans before
its SDK call. Its private fixed log separates the actual SDK HTTP status,
read outcome, selected native trace ID, exporter HTTP status/result, and flush
outcome. An unchanged prior trace cannot count as a fresh export. Native IDs
never appear in the response. A failed SDK read can still export a native
span; successful export/flush is not proof of stored telemetry. Verify ingestion
independently against the private native trace ID. Missing tracing initialization
fails the probe explicitly without invoking the SDK.
