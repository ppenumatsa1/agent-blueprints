# Knowledge Agent identity and authorization flow

## Separate principals

| Principal | Used for | Not interchangeable with |
|---|---|---|
| Signed-in employee | Delegated Foundry agent invocation, Graph file listing, and native source context. The server binds the validated single-tenant actor using tenant and object identity. | A browser-supplied persona label or app-only credential. |
| Web confidential client | Entra authorization-code exchange. Its dedicated managed identity supplies a federated client assertion. | The employee's delegated token to Graph or Foundry. |
| Foundry project managed identity | Authenticates the Foundry IQ/Search service connection. | The employee's SharePoint source authority. |
| Dedicated ingestion application | Performs the separately configured native SharePoint ingestion/indexing operation. | The web employee's delegated query token. |
| Web managed identity for telemetry | Optional, closed-projection telemetry export. | A user data-access identity or agent service trace. |

This separation is a core security invariant. A successful sign-in, Graph
listing, project connection or indexed source does not establish the other
boundaries. Current evidence and limitations are in K04, K05 and K09 of the
[acceptance report](../verification/core-acceptance-report.md#result-at-a-glance).

## Interactive identity sequence

```mermaid
sequenceDiagram
    actor User
    participant Browser
    participant Web as Django web session
    participant Entra as Microsoft Entra
    participant Graph as Microsoft Graph
    participant Agent as Named Foundry Prompt agent
    participant IQ as Foundry IQ / Search

    User->>Browser: Open sign-in
    Browser->>Web: GET /auth/sign-in
    Web->>Entra: Authorization-code flow (delegated AI scopes)
    Entra-->>Web: Validated tenant/object identity and delegated cache
    User->>Browser: Request source listing
    Browser->>Web: GET /auth/source-access
    Web->>Entra: Separate Graph delegated consent/token flow
    Entra-->>Web: Return to same signed-in account
    Web->>Graph: List only configured libraries as that user
    User->>Browser: Submit a question
    Browser->>Web: CSRF-protected POST /
    Web->>Agent: Named-agent request using employee delegated token
    Agent->>IQ: Native knowledge_base_retrieve
    Note over Agent,IQ: Project identity authenticates the service connection; user source context is a separate authorization boundary.
    IQ-->>Agent: Native retrieved result, subject to source authorization
    Agent-->>Web: Response, annotations and native tool output
    Web-->>Browser: Answer and only policy-approved links
```

The application does not send an actor claim or native conversation ID from
the browser. It does not pass user access tokens through prompts, structured
inputs, arbitrary tool arguments or URLs. A missing or expired delegated
credential fails closed; no app-identity fallback is allowed.

## Retrieval authorization evidence boundary

The platform documentation describes dynamic user source authorization for
Foundry IQ. Direct native allow/deny controls and signed-in web observations
were recorded separately and are concordant by observed effect. The downstream
source-authorization header and direct web-to-native denial causality were not
observed. Whitespace MCP outputs have an unknown contract, not a verified
zero-record or native-denial result. Do not report the web denial as
independently proven native IQ enforcement or change source permissions to
close this documentation gap.

See [operations](operations.md) for safe setup boundaries and
[architecture](architecture.md) for identity placement in the system.
