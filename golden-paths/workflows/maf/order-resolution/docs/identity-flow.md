# Identity flows

The actor, the calling application, and the target resource are different
things. A token is not reused at another audience. The API derives the human
actor from validated `tid` and `oid`; a request body,  correlation
fields, model output, and a tool's requested operation do not grant authority.
The diagrams describe the implemented lanes, not authorization to configure
them. See [deployment](../deployment/README.md) for authorized configuration.

| Boundary | Audience and credential | What grants access |
| --- | --- | --- |
| SPA → FastAPI | Delegated Entra v2 access token; audience is the configured API client ID or app ID URI | Tenant issuer and JWKS/RS256, lifetime (`exp`, `nbf`, `iat`), `ver`, `tid`, `oid`, `sub`, and delegated `scp`; route scope and current case policy use validated claims and applicable `roles`. |
| API → Foundry workload | API managed identity; requests `https://ai.azure.com/.default` | Foundry `Entra` scheme and scoped `Foundry Agent Consumer` assignment. Does not carry human permissions. |
| API → Foundry delegated | Blueprint is the resource: `api://<blueprint-client-id>/access_agent` | Foundry `AgentBlueprint` scheme checks configured tenant, Blueprint audience, API caller and `access_agent`. The API's incoming token is an assertion for OBO, not the credential sent to Foundry. |
| Toolbox → Business REST/MCP | Delegated token for the exact configured Business audience; the Toolbox Agent Identity is the OAuth client (`azp`), not the human or the Blueprint resource | Native signature validation, tenant v2 issuer, lifetime, delegated human `oid`/`sub`, exact allowed `azp`, and signed `scp`/`roles`. The verifier rejects app-only and autonomous agent subjects. Business independently enforces operation and case binding. The cohosted deployment uses the workflow API registration as the Business resource; that does not merge the two authorization checks. |
| Hosted runtime → internal FastAPI | App-only token requested with `api://<api-client-id>/.default` | Same v2 tenant and API audience, exact hosted managed-identity service-principal object ID (`oid`), `Hosted.Workflow.Invoke` in `roles`, and no `scp`. The current case, conversation and channel still have to match. |
| API / Business → PostgreSQL | Separate Azure Database for PostgreSQL token scope `https://ossrdbms-aad.database.windows.net/.default` | PostgreSQL role mapping and SQL privileges, not workflow OAuth scopes. A schema owner is used only for explicit migration and administration. |

Sources: [API JWT verifier](../backend/app/infrastructure/identity.py),
[Blueprint OBO](../backend/app/infrastructure/delegation.py),
[Foundry bridge](../hosted-agent/src/order_resolution_hosted/bridge.py),
[Business verifier](../business-service/src/business_service/auth.py),
[Toolbox manifest](../azure.yaml), and
[container configuration](../infra/modules/container-apps.bicep).

## 1. Browser sign-in and API access token

```mermaid
sequenceDiagram
    actor User
    participant SPA as Browser SPA / MSAL
    participant Entra
    participant API as FastAPI
    User->>SPA: Sign in and select account
    SPA->>Entra: Redirect with tenant and SPA registration
    Entra-->>SPA: Complete sign-in
    User->>SPA: Read, submit, or decide a case
    SPA->>Entra: Acquire delegated API access token for selected account (silent if available)
    Entra-->>SPA: API audience with workflow.read, workflow.write, or workflow.approve
    SPA->>API: Send bearer access token to the protected route
    API->>API: Verify JWT, then apply route scope and per-case policy
    API-->>SPA: Authorized projection or denial
```

The [SPA configuration](../frontend/src/config.ts) exposes only the public
tenant ID, SPA client ID, and API app ID URI. The
[MSAL client](../frontend/src/authenticated-app.tsx) requests an access
token for the operation, not an ID token used as API authorization.
The [case routes](../backend/app/api/routes/cases.py) take the submitter
and reviewer acting on a decision from `AuthenticatedRequest`. A submission's
assigned reviewer field is a target, not the actor.

## 2. Workload start

```mermaid
sequenceDiagram
    participant SPA as Authenticated SPA
    participant API as FastAPI / Responses client
    participant DB as Application state
    participant Entra
    participant Foundry as Foundry workload endpoint
    SPA->>API: Submit ordinary or order-summary case
    API->>DB: Authorize owner and persist submission
    API->>Entra: API managed identity requests Foundry token
    API->>DB: Claim conversation operation before send
    API->>Foundry: Create Responses conversation as API workload
    Foundry-->>API: Conversation identity
    API->>DB: Persist server-selected case, owner, and channel binding, then claim start
    API->>Foundry: Submit stored Responses start on the bound conversation
    Foundry->>API: Hosted app-only binding checks and callbacks
```

The API chooses the conversation and binds it to `foundry-responses`; a
browser-supplied Foundry session cannot choose the workflow. The ordinary and
order-summary start path does not prove access to payment or review. The
operation journal is independent of the identity exchange; an acknowledged
duplicate is not a second dispatch. See [data and state](data-and-state.md).

## 3. Delegated payment-summary start

```mermaid
sequenceDiagram
    participant SPA as Authenticated SPA
    participant API as FastAPI / Responses client
    participant Entra
    participant F as Foundry / hosted workflow
    participant T as Toolbox Agent Identity
    participant B as Business MCP
    SPA->>API: Submit an enabled payment-summary intent with delegated API token
    API->>F: Create separate business-correlation conversation as workload
    API->>API: Persist owner/conversation binding and claim start
    API->>Entra: OBO 1: API assertion and incoming user assertion request Blueprint access_agent
    Entra-->>API: Blueprint-audience token carrying the submitter
    API->>F: Fresh synchronous stored response (no attached Responses conversation)
    F->>T: Native allowlisted payment tool in delegated execution
    T->>Entra: OBO 2: AgentOnBehalfOfUser connection requests Business token
    Entra-->>T: Business-audience token with human oid and Agent Identity azp
    T->>B: get_payment_summary with delegated Business token
    B->>B: Verify token, Payments.Read, Order.Supervisor, and case-to-order binding
    B-->>F: Bounded synthetic projection or no disclosure
```

The stored response permits the native approval pause and checkpoint
publication. It carries a server-bound business conversation in its command,
but does not attach the workload-owned conversation as Responses state.
First-hop API OBO uses an allowlisted exact scope and, for this hosted flow,
a managed-identity client assertion obtained for
`api://AzureADTokenExchange/.default`. Second-hop delegation is owned by
Foundry Toolbox and its pinned Business connection. Their grants are
separate and neither assigns a Business app role. See
[per-user delegated consent](../deployment/README.md#selected-per-user-delegated-consent).
Delegation failure does not fall back to workload payment access.

## 4. Delegated approval or rejection and continuation

```mermaid
sequenceDiagram
    actor Reviewer
    participant API as FastAPI / Responses client
    participant Entra
    participant F as Hosted MAF
    participant T as Delegated Toolbox
    participant B as Business MCP
    Reviewer->>API: Post decision with delegated API token and bound command
    API->>API: Revalidate reviewer and current proposal, then persist exact decision intent
    API->>Entra: OBO 1: request Blueprint access_agent for this reviewer
    Entra-->>API: Reviewer Blueprint token
    API->>F: Fresh delegated review response (synchronous, not stored)
    F->>T: verify_resume_review for the exact case, proposal, handle, and decision
    T->>Entra: OBO 2: request Business token for this reviewer
    T->>B: Verify review using delegated Business token
    B-->>F: Authorized (otherwise stop before checkpoint claim)
    F->>API: App-only review/claim returns the bound native checkpoint
    F->>F: Restore exact waiting workflow and deliver the structured decision
    F->>API: Bound review state callbacks, then apply or reconcile effect and finish
    API-->>Reviewer: Project authoritative case outcome
```

Business checks `workflow.approve`, the role for the persisted policy, and the
matching pending review and decision intent. Approval additionally requires
`Payments.Read`, `Order.Supervisor` and a valid payment projection; rejection
does not require payment-read permission and applies no effect. The
[hosted application](../hosted-agent/src/order_resolution_hosted/application.py)
checks Toolbox authorization before loading the checkpoint, then resumes the
[exact MAF wait](../hosted-agent/src/order_resolution_hosted/checkpoint_resume.py).
This delegated lane does not send Responses `function_call_output` on an
existing conversation. The separate workload continuation path uses that
structured Responses item, but refuses a handle marked for delegated review.

### Assigned reviewer and isolated POC

| Policy | API admission and case access | Who can decide |
| --- | --- | --- |
| `assigned_reviewer` (default) | Submit with `workflow.write` and name a different reviewer; read with `workflow.read` as same-tenant owner or assigned reviewer | Same-tenant assigned non-owner with `workflow.approve` and `Workflow.Approver`. An explicit legacy synthetic self-decision lane has separate guards; it is not the normal assigned-reviewer policy. |
| `app_users` (explicit isolated-development POC) | No assigned reviewer; same-tenant `Workflow.User` with all three delegated workflow scopes at the API | Authorized same-user or cross-user decisions when the persisted case binding permits. This mode requires isolated development with the legacy self-decision flag off; cross-user success does not prove independent review. |

The selected shared development endpoint configuration omits the former
single-user `allowed_principals` filter on its `AgentBlueprint` scheme;
setting that field to an empty list does not do the same thing. Tenant,
Blueprint audience, allowed API caller, scope, and FastAPI case checks still
apply. See [selected consent and identity boundaries](../deployment/README.md#selected-per-user-delegated-consent);
this guide does not authorize editing endpoint policy.

Tool authorization is separate. For the checked-in synthetic identities,
Alice (`Workflow.User`, `Order.Support`) can read an order but not its payment;
Bob (`Workflow.User`, `Order.Supervisor`) can read either. Both require the
appropriate delegated Business scope (`Orders.Read` or `Payments.Read`) and
case-to-order binding. A user with only `Workflow.User` has neither read-tool
role. In shared mode, an admitted same-tenant user with the relevant Business
scope and role need not own the case, but the case must still map to that order.
On delegated review, Alice's roles do not permit payment-gated approval; Bob
can approve only with both delegated grants and the review/approval binding.
Tool roles do not assign `Workflow.Approver`; the
[optional assigned-reviewer procedure](../deployment/README.md#optional-generic-development-reviewer)
is separate. See the [API approval policy](../backend/app/order_resolution/approval_policy.py),
[assigned-reviewer policy](../backend/app/domain/policy.py), and
[Business policy](../business-service/src/business_service/business_api.py).

## 5. Hosted app-only callback

```mermaid
sequenceDiagram
    participant Host as Hosted runtime
    participant Entra
    participant API as FastAPI internal hosted routes
    participant DB as Application state
    Host->>Entra: Application identity requests API .default token
    Entra-->>Host: App-only API token with Hosted.Workflow.Invoke
    Host->>API: POST bound callback under /api/internal/hosted/v1
    API->>API: Verify app role, exact hosted oid, API audience, and no scp
    API->>DB: Reauthorize persisted case/conversation/channel or review invocation
    alt Matching authority
        DB-->>API: Authorized state or idempotent mutation result
        API-->>Host: Return only the route's bounded response
    else Missing or invalid authority
        API-->>Host: Fail closed
    end
```

`platform_user_id`, `platform_session_id`, and `platform_call_id` correlate
execution, never identify the human. The binding routes return existing
owner/reviewer authority; they cannot create it. Mutating routes use
operation-specific bindings. Those wrapped by the generic callback
idempotency guard require a bounded `Idempotency-Key` starting with
`case:<case-uuid>:` and a matching operation/body digest. That digest omits
`platform_call_id` for non-invocation-bound mutations; review execution
requires binding to the exact invocation.
See the [route contracts](../backend/app/api/routes/hosted_service.py) and
[hosted HTTP client](../hosted-agent/src/order_resolution_hosted/business.py).

## 6. PostgreSQL logins

```mermaid
sequenceDiagram
    participant API as FastAPI writer
    participant B as Business reader
    participant Admin as Authorized schema owner
    participant Entra
    participant DB as PostgreSQL
    API->>Entra: Acquire database-audience token as writer identity
    API->>DB: Passwordless TLS login with mapped writer role
    B->>Entra: Acquire database-audience token as separate reader identity
    B->>DB: Passwordless TLS login with mapped reader role
    B->>DB: Read bound synthetic order/payment projection in read-only transaction
    Admin->>DB: Separate authorized login for explicit reviewed migration
```

The hosted runtime uses HTTPS callbacks; it has no database login, role, or
connection settings. Database authentication and a user's approval authority
remain independent. See [database state and privileges](data-and-state.md)
for local versus hosted configuration and recovery.
