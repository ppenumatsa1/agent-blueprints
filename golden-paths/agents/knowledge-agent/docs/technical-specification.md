# Knowledge Agent technical specification and web contracts

## System boundary

The web application is a Django server-rendered frontend. It authenticates
the person through single-tenant Entra authorization-code sign-in, calls an
ordinary Foundry Prompt agent through the named-agent endpoint using that
person's delegated token, and uses the Foundry IQ MCP tool for native
retrieval. Microsoft Graph is a separate delegated document-listing path.
There is no MAF, LangGraph, custom RAG loop, application ACL filter,
Copilot harness or app-identity fallback for employee queries.

See the [4+1 architecture](architecture.md), [identity flow](identity-flow.md)
and [end-to-end flow](technical-flow.md). Exact acceptance evidence is in the
[core report](../verification/core-acceptance-report.md).

## Browser and HTTP contract

The application exposes same-origin HTML routes, not a general-purpose JSON
API. These route names are defined in
[`web/urls.py`](../src/knowledge_agent/web/urls.py); request handling is in
[`web/views.py`](../src/knowledge_agent/web/views.py).

| Method and path | Request / result | Contract and boundary |
|---|---|---|
| `GET /` | Render sign-in or authenticated question page and delegated source listing. | No caller-selected actor, drive or native conversation ID. |
| `POST /` | CSRF-protected `question` or `action=reset`; HTML response. | Question is required and limited to 1-4,000 characters. Extra fields are rejected. `reset` removes only the current server session's conversation mapping. |
| `GET /history` | Render current mapped native conversation messages, oldest first. | Authenticated session only; query fields are rejected. The browser does not choose conversation ID or pagination cursor. |
| `GET /auth/sign-in` | Begin authorization-code flow for delegated Foundry AI scopes. | Flow state and MSAL cache are held server-side. |
| `GET /auth/source-access` | Begin separate Graph authorization for the already signed-in actor. | Must return as the same validated account; no app-token listing fallback. |
| `GET /auth/callback` | Complete the pending sign-in or source-access flow. | Missing/invalid state returns an explicit error. A new sign-in flushes old session state before binding the new actor. |
| `POST /auth/sign-out` | End the current Django login session. | Does not delete the native Foundry conversation. |
| `GET /healthz` | `204` with no body. | Liveness only; it does not establish identity, model, retrieval or source access. |
| `GET /diagnostics/agent-read` | Optional fixed-target read probe. | Requires explicit runtime switches and authenticated user; does not create a conversation or test retrieval. Not an ordinary user API. |

The actual view, decorators, validation, status codes and failure behavior
are authoritative; this table is an index, not a second implementation
contract. It intentionally does not promise stable external JSON schemas.

## Agent and retrieval contract

The agent definition and selected native IQ tool are constructed in
[`knowledge_agent/agent.py`](../src/knowledge_agent/agent.py).
The web adapter uses the configured agent name and exact version and sends
the user's delegated credential through the named-agent SDK endpoint. It
does not pass user tokens as prompt text or structured inputs. Foundry IQ
uses the native `knowledge_base_retrieve` MCP tool; the project managed
identity authenticates the Search service hop, while source authorization is
a separate user-context boundary.

The response adapter accepts only bounded, recognized native content and
citation shapes. Corpus facts require retrieval. The narrow same-user
own-statement recall exception uses native conversation context without a
retrieval call. Links require positive current-turn grounding and exact
annotation/document binding to an allowed original SharePoint URL. A
completed response or source-shaped marker alone is not proof of grounding
or source authorization. See
[`web/grounding.py`](../src/knowledge_agent/web/grounding.py) and
[`web/services.py`](../src/knowledge_agent/web/services.py).

## Error behavior and contracts

Authentication, missing consent, invalid input, unavailable agent/listing,
and malformed or unsuccessful native retrieval are distinct outcomes. An
error must not be converted into a fabricated answer, permission grant,
fallback identity or automatic replay. The browser receives a fixed,
actionable message; operational logs are bounded and omit prompts, tokens,
source metadata and upstream response bodies. See the route implementation,
[`web/identity.py`](../src/knowledge_agent/web/identity.py), and
[operations guide](operations.md).

The API is a server-rendered HTML interface. If an external machine API is
added later, define and version its schema separately; do not infer one from
these routes or expose Django session internals.
