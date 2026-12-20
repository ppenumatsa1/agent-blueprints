# Knowledge Agent end-user flow

This page describes the intended signed-in web journey; it does not change
the frozen K01-K09 evidence or imply full acceptance. The owner accepted a
bounded POC on baseline `60f786b`; use the
[acceptance report](../verification/core-acceptance-report.md#result-at-a-glance)
for the only current case-status table.

## Journey

```mermaid
flowchart TD
    Start["Open Knowledge Agent"] --> Signed{"Signed in?"}
    Signed -- "No" --> Login["Sign in with target Entra account"]
    Login --> Consent{"Delegated AI authorization available?"}
    Consent -- "No" --> AuthError["Show sign-in/consent requirement; no app fallback"]
    Consent -- "Yes" --> Home["Render authenticated home"]
    Signed -- "Yes" --> Home
    Home --> Listing["List configured SharePoint files as this user"]
    Listing --> Ask["Submit a question (CSRF protected)"]
    Ask --> Retrieve{"Corpus fact or own earlier statement?"}
    Retrieve -- "Corpus fact" --> IQ["Native Foundry IQ retrieval"]
    Retrieve -- "Own earlier statement" --> Conversation["Same user's native conversation"]
    IQ --> Ground["Validate native response and current-turn grounding"]
    Conversation --> Ground
    Ground --> Answer["Render answer; links only when binding is valid"]
    Ground --> Error["On missing/invalid evidence, show bounded error or abstention"]
    Answer --> History["Open this session's native conversation history"]
    Error --> History
    History --> Reset["New conversation: detach current mapping"]
    Reset --> Home
```

1. **Sign in.** The server validates the single-tenant Entra identity and
   creates an actor-bound session. A new sign-in does not inherit the previous
   actor's conversation mapping.
2. **Authorize source listing.** Graph access is acquired separately for the
   same signed-in account. The listing is neither an answer nor an
   authorization proof for Foundry IQ.
3. **Ask.** The page submits a CSRF-protected question. The browser cannot
   select an actor, conversation or source library. Empty/oversized questions
   and unexpected fields are rejected.
4. **Read the answer.** Corpus facts use native retrieval; the narrow exception
   is recall of the same user's earlier statement in that native conversation.
   The interface renders source links only when the response adapter validates
   the native annotation/document binding and original-source policy.
5. **Return to history.** The application reads the mapped native conversation
   and renders user and completed assistant messages. History is previously
   stored content, not a fresh retrieval or a recheck of source ACLs.
6. **Reset or sign out.** Reset removes the current session's conversation
   mapping and starts a new conversation next time. It does not delete the
   native conversation. Sign-out ends the web session; cross-sign-in
   persistence is not a POC guarantee.

If agent retrieval or source listing fails, the interface reports an explicit
failure instead of inventing an answer or silently retrying. For reproducible
commands, see [development](development.md); for identity details, see
[identity flow](identity-flow.md).
