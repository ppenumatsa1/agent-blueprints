# Knowledge Agent data, memory and conversation state

## State ownership

| State | Owner and location | Lifetime / reset behavior |
|---|---|---|
| Original documents and ACLs | SharePoint | Source system is authoritative. Listing and indexing do not replace its access checks. |
| Extracted chunks and indexes | Azure AI Search / Foundry IQ | Native generated state; permission projection is native and not supplied as model input. |
| Native conversation and messages | Foundry agent service | Native short-term conversation context. The web application stores a server-side mapping, not a local transcript. |
| Actor binding, mapping and MSAL cache | Server-side Django session store | Cookie contains only an opaque session key. New sign-in flushes prior session state; reset detaches the current conversation mapping. |
| Answer and citations | Rendered from the current native response | Links require positive current-turn grounding and exact validated binding. History renders old messages; it is not a new retrieval. |
| Operational telemetry | Application Insights / Log Analytics when selected | Closed metadata projection; not a transcript or authoritative conversation store. |

The selected POC uses one web replica because its SQLite session store is not
a shared multi-instance backend. Persistent and explicitly ephemeral session
configuration are distinct runtime choices; see the
[web runtime contract](../src/knowledge_agent/web/README.md). The exact
serving configuration is deployment evidence, not inferred from source.

## Meaning of memory

“Memory” in this POC means short-term continuity through the native Foundry
conversation during the same valid signed-in session. The limited own-statement
recall exception can use a user's earlier message without retrieval. It does
not authorize retrieving earlier corpus facts without current retrieval.

This is not long-term memory, persistence across sign-out/sign-in, native
conversation deletion, or proof that source ACL changes reauthorize previously
stored messages. History displays prior content; reopening an original file
asks SharePoint to authorize that file, but does not reauthorize the historical
answer text. Revocation and deletion behavior remain outside the bounded POC
acceptance claims.

## Data protection and reset

- Never place access tokens, conversation identifiers, private source text or
  real tenant/resource configuration in browser-controlled fields or public
  documentation.
- Browser requests cannot choose an actor, conversation ID, drive or source
  authorization value.
- Reset removes only the current session's `agent_conversation_id`; it does
  not delete data from Foundry.
- Sign-out ends the web session. Runtime restart behavior depends on whether
  the deployment selected the protected persistent store or the explicitly
  ephemeral mode.
- The telemetry projection excludes prompts, answers, source values,
  identities, URLs and native conversation/response identifiers.

The current bounded observations and privacy limits are in K07 and K09 of the
[acceptance report](../verification/core-acceptance-report.md#result-at-a-glance).
Do not treat this design description as evidence of storage retention,
effective access policy, deletion or a full privacy audit.
