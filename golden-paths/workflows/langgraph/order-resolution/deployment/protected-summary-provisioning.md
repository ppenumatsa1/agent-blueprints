# Protected-summary provisioning inputs

These are operator payload examples for the selected
[native LangGraph summary release](applications.md#enable-protected-summaries-without-broadening-persona-access),
not a second deployment orchestrator or authorization to write. Keep substituted
payloads, IDs and evidence private. Use explicit `--subscription $SubscriptionId`
on every `az` call; never change the shared CLI default or MAF environment.
The locked MAF OBO path is a read-only behavior comparison, not a source of
registrations, grants or runtime adapters. LangGraph uses native Foundry
Toolbox delegation, not the legacy workload-authenticated tool route.

## 1. Bind private operator inputs and preserve persona assignments

Resolve the exact subscription/tenant, dedicated API app and service principal,
Studio app, Foundry project ARM ID/endpoint, Blueprint application object ID,
actual agent instance service principal, Business MCP URL and existing
connection/Toolbox version from authoritative readbacks. Application client IDs
and service-principal/application object IDs are not interchangeable. The
cohosted Business resource uses the API application's client ID.

Run the existing [persona preview/apply procedure](applications.md#provision-existing-alice-and-bob-accounts)
for every new isolated `app_users` deployment. Definitions alone do not assign
users; previous deployment consent is not portable. The script is read-only
without `-Apply`, supports `-WhatIf`, and adds only missing assignments and
exact `Principal` grants. It refuses unexpected roles, broader scopes or
non-principal consent instead of removing or normalizing them silently.
It neither creates users nor grants tenant-wide consent.
For Graph operations, it verifies the selected subscription and tenant on the
CLI credential response and sends the bearer only in memory to Graph, without
following redirects; it does not rely on the shared default subscription.

| Boundary | Alice | Bob |
| --- | --- | --- |
| API user roles | `Workflow.User`, `Order.Support` | `Workflow.User`, `Order.Supervisor` |
| Studio SP to API SP, per-user | `workflow.read workflow.write workflow.approve` | Same three scopes |
| API SP to Blueprint SP, per-user | `access_agent` | `access_agent` |
| Agent SP to Business/API SP, per-user | `Orders.Read` | `Orders.Read Payments.Read workflow.approve` |

Preserve unrelated principals' assignments and consent. Neither the Blueprint
declaration nor the connection below replaces this per-user work. Only an
authorized operator may apply the listed grants; users complete any interactive
consent and MFA themselves. Do not add `Order.Supervisor`, `Payments.Read` or
downstream `workflow.approve` to Alice. Do not add an app-only Business role.
The separately documented `Hosted.Workflow.Invoke` callback role remains
limited to the verified hosted instance principal.

For protected summary starts, retain the endpoint's complete authorization
array and add only verified Alice/Bob object IDs that are missing from the
existing `AgentBlueprint` principal allowlist. Retain prior authorized users,
the workload scheme, and exact tenant, Blueprint audience, API client and
`access_agent` restrictions. This is separate from consent and reviewer roles.

## 2. Create or reuse split-scope project connections

Follow [native custom-MCP user delegation](https://learn.microsoft.com/azure/foundry/agents/how-to/configure-user-delegation).
Use the existing project connection resource API:

```http
GET https://management.azure.com<project-arm-id>/connections/<orders-connection-name>?api-version=2026-11-01
PUT https://management.azure.com<project-arm-id>/connections/<orders-connection-name>?api-version=2026-11-01
Content-Type: application/json
```

The PUT body for the **orders-only** connection is:

```json
{
  "properties": {
    "category": "RemoteTool",
    "target": "https://<api-fqdn>/api/business/mcp",
    "authType": "AgentOnBehalfOfUser",
    "scopes": ["api://<api-client-id>/Orders.Read"],
    "metadata": {"type": "generic_mcp"},
    "isSharedToAll": false
  }
}
```

Read first. Reuse an exact match; create only after a confirmed missing resource.
If an existing name has different properties, stop and reconcile rather than
overwriting its target or scopes. Preserve the existing review/payment
connection to the same URL with only
`api://<api-client-id>/Payments.Read` and
`api://<api-client-id>/workflow.approve`. A fresh deployment needs that
connection too, using the same body shape and those two scopes instead of
`Orders.Read`. Keep both connections nondefault and nonshared; verify actual
readback. Do not add `audience`, `/.default`, credentials, `UserEntraToken`,
or app-only authentication. Windows operators should serialize private bodies
to UTF-8 files and use `az rest --body "@$PayloadFile"` rather than inline JSON.
Reconcile failed or uncertain writes by GET before any safe retry.

## 3. Record both Blueprint permission collections

Resolve the three enabled delegated permission IDs by **value** from the
Business resource service principal's `oauth2PermissionScopes`: `Orders.Read`,
`Payments.Read`, `workflow.approve`. Never copy another deployment's IDs.
Read the Blueprint and the separate navigation collection:

```http
GET https://graph.microsoft.com/v1.0/applications/<blueprint-object-id>/microsoft.graph.agentIdentityBlueprint
GET https://graph.microsoft.com/v1.0/applications/microsoft.graph.agentIdentityBlueprint/<blueprint-object-id>/inheritablePermissions
```

A null or omitted `inheritablePermissions` property on an application GET, or
a Foundry managed-Blueprint GET, is not a read of that collection. Follow
paging when returned.

For [requiredResourceAccess](https://learn.microsoft.com/graph/api/agentidentityblueprint-update),
PATCH `/v1.0/applications/<blueprint-object-id>/microsoft.graph.agentIdentityBlueprint`.
Its body contains the complete preserved `requiredResourceAccess` array.
Within the selected Business entry, retain existing scope IDs and add only
missing selected IDs, each with `"type": "Scope"`:

```json
{
  "requiredResourceAccess": [{
    "resourceAppId": "<api-client-id>",
    "resourceAccess": [
      {"id": "<orders-read-scope-id>", "type": "Scope"},
      {"id": "<payments-read-scope-id>", "type": "Scope"},
      {"id": "<workflow-approve-scope-id>", "type": "Scope"}
    ]
  }]
}
```

That minimal example assumes no other declarations. Never submit it in place
of a populated array: preserve every unrelated reviewed resource/permission.
For the selected resource require the three intended delegated scopes, not
application roles; inspect unexpected broader access separately.

For an [existing inheritance entry](https://learn.microsoft.com/graph/api/inheritablepermission-update),
PATCH `/v1.0/applications/<blueprint-object-id>/microsoft.graph.agentIdentityBlueprint/inheritablePermissions/<api-client-id>`
with **only** the scope property:

```json
{
  "inheritableScopes": {
    "@odata.type": "microsoft.graph.enumeratedScopes",
    "scopes": ["workflow.approve", "Payments.Read", "Orders.Read"]
  }
}
```

First verify the selected resource already has enumerated inheritance and
`inheritableRoles.kind=none`. Preserve unrelated entries and existing reviewed
scope names; append only a missing `Orders.Read`. Do not replace unexpected
broader inheritance silently. For a confirmed absent entry in a fresh deployment,
use the documented [collection POST](https://learn.microsoft.com/graph/api/agentidentityblueprint-post-inheritablepermissions)
at `/v1.0/applications/<blueprint-object-id>/microsoft.graph.agentIdentityBlueprint/inheritablePermissions`
with the same `inheritableScopes` object,
`"resourceAppId": "<api-client-id>"`, and
`"inheritableRoles": {"@odata.type": "microsoft.graph.noRoles"}`.
Never use `allAllowedScopes` or inherit application roles. Skip writes when
both collections already match. Read both back after a confirmed update.
These declarations and inheritance settings do not grant user consent.

## 4. Create an immutable split-label Toolbox version

Read the existing Toolbox and versions first. Reuse a matching immutable
version; do not generate a new version on every run. When needed, use the
supported [version-create operation](https://learn.microsoft.com/azure/foundry/reference/rest/create-toolbox-version):

```http
POST <project-endpoint>/toolboxes/<toolbox-name>/versions?api-version=v1
Content-Type: application/json
```

```json
{
  "description": "Review/payment and separate orders-only delegation",
  "metadata": {"operation_id": "<unique-private-operation-id>"},
  "tools": [
    {
      "type": "mcp",
      "server_label": "business",
      "server_url": "https://<api-fqdn>/api/business/mcp",
      "project_connection_id": "<existing-review-payment-connection-name>",
      "allowed_tools": ["verify_resume_review", "get_payment_summary"],
      "require_approval": "never"
    },
    {
      "type": "mcp",
      "server_label": "orders",
      "server_url": "https://<api-fqdn>/api/business/mcp",
      "project_connection_id": "<orders-only-connection-name>",
      "allowed_tools": ["get_order_summary"],
      "require_approval": "never"
    }
  ]
}
```

The project API uses token resource `https://ai.azure.com`. Preserve existing
reviewed tools, skills and policies if any; the example represents the selected minimal
two-source Toolbox. `require_approval=never` is Toolbox interaction policy,
not authority to bypass Business authorization or workflow approval.
Read back the acknowledged version by its returned identifier. If creation
is uncertain, reconcile versions by the original operation ID and complete
payload; do not replay POST. A first Toolbox version becomes default, while
later versions do not automatically replace the existing default. Creating
a version is not permission to promote it or activate hosted traffic.

For the separately authorized hosted release, pin
`TOOLBOX_ENDPOINT=<project-endpoint>/toolboxes/<toolbox-name>/versions/<verified-version>/mcp?api-version=v1`,
`TOOLBOX_BUSINESS_SERVER_LABEL=business`, and
`TOOLBOX_ORDER_SERVER_LABEL=orders` together. Preserve previous versions and
route until cutover is approved. Select only
`release.protectedSummariesEnabled=true`; both legacy tool flags remain false.
No new API legacy-tool-table grants or migrations are required.

### Isolate order discovery without changing consent

A split label or per-source `allowed_tools` filter does not isolate
`tools/list`. The pinned `mcp==1.30.0` client performs structured-result
validation after a successful `tools/call`; a fresh session calls `tools/list`
to load output schemas. Discovery enumerates the endpoint's configured
sources, including payment/review even when the selected tool is an order
read. Successful Business authorization therefore does not guarantee that
the full hosted turn succeeds on a shared endpoint.

For the orders-only persona, create a separate immutable Toolbox using only the
`orders` entry above and its existing `Orders.Read` connection. Set
`TOOLBOX_ORDER_ENDPOINT` to that versioned endpoint; keep `TOOLBOX_ENDPOINT`
on the existing payment/review Toolbox. Both endpoints must pass the same
project/origin validation. An omitted order endpoint retains the common
endpoint behavior; an explicitly invalid value fails without fallback.
No schema-cache manipulation or skipped SDK validation is needed. New
protected-summary deployments must pin the separate order endpoint, not just
the order label. Preserve the existing payment/review Toolbox and old hosted
versions; promote the verified new hosted version only under the selected
cutover authorization, with independent route and authorization readbacks.

Keep Alice's order-only consent unchanged. A payment call still uses the
existing payment/review endpoint and requires separate authorization there.
Do not remove that route or grant Alice payment/review consent to make a
negative test pass.

### Interpret the POC payment denial without broadening access

The [Foundry Toolbox documentation](https://learn.microsoft.com/azure/foundry/agents/how-to/tools/toolbox#troubleshoot)
defines the native MCP error `-32006` as `CONSENT_REQUIRED`: OAuth consent
required. A correlated payment `tools/call` with this exact code establishes
the Toolbox consent boundary, not a Business role denial. A generic HTTP
`500`, local `RuntimeError`, missing Business span or absent payment output
alone does not establish that boundary.

The observed POC payment call on the preserved payment/review endpoint
returned JSON-RPC `-32006` with HTTP `500`; the platform category was
`unknown`. No Business MCP payment read or `business.read` span was found.
Separate Entra `nonInteractiveUser` records reported error code `65001`
(`AADSTS65001`, `DelegationDoesNotExist`) for the exact Alice, agent-client
and Business-resource tuple shortly after the Toolbox call. This is temporal
and exact identity/application/resource correlation, not a request-ID match.
No nested platform error message was exported. The documented RPC code and
these corroborating records establish the Toolbox consent-required denial;
they do not establish Business role denial or authoritative database counts.

The selected POC accepts a verified Toolbox consent-required denial for
Alice, who intentionally retains only downstream `Orders.Read`. Corroborate
the exact platform error with no returned payment data and authoritative
zero projection, decision and effect records. Record whether the signed-in
Alice session is independently correlated to the platform request; do not
infer token issuance or an Entra sign-in event from stored grants.

The current UI reports: "The hosted workflow outcome is unknown. Check the
case before taking further action; do not resubmit blindly." The case remains
`created` with decision unavailable. This is a UX limitation, not a clean
terminal denial response. Preserve that warning and never replay the case.
Record the bounded evidence and current POC acceptance decision in the
[parity ledger](../docs/parity-matrix.md#evidence-ledger); this runbook is not
a substitute for live evidence.

Prototype follow-up: classify only the documented `McpError` code `-32006`
at the trusted Toolbox transport, propagate a typed denial, persist a
known terminal failure with no projection/decision/effect, and display its
specific user-visible outcome. The pinned Responses SDK's supported
`ResponseEventStream.emit_failed(code=..., message=...)` is an option for
the native failed-response lifecycle; reconcile its result with the API's
durable operation and case contracts rather than emitting a success-shaped
fallback. Keep other MCP codes, HTTP failures and
ambiguous acknowledgments on the existing unknown-outcome safety path.
Business-level payment role-denial testing is also deferred to Prototype;
neither follow-up authorizes changing Alice's consent or roles.

Finish with the existing selected live matrix: Alice order allowed/payment
denied; Bob order/payment allowed; existing no-summary automatic resolution
and cross-user review preserved. A verified Toolbox consent-required denial
is not proof that Business denied payment. Configuration examples and offline
script tests make no live authorization or deployment claim.
