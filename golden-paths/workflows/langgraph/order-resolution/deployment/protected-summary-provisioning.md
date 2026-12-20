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

A split label does not isolate `tools/list`: native MCP result validation can
list every source on the selected endpoint after a successful call. For the
orders-only persona, create a separate immutable Toolbox using only the
`orders` entry above and its existing `Orders.Read` connection. Set
`TOOLBOX_ORDER_ENDPOINT` to that versioned endpoint; keep `TOOLBOX_ENDPOINT`
on the existing payment/review Toolbox. Both endpoints must pass the same
project/origin validation. An omitted order endpoint retains the common
endpoint behavior; an explicitly invalid value fails without fallback.
No schema-cache manipulation or skipped SDK validation is needed.

### Payment-only consent option (prepare, do not apply without approval)

If a separate payment connection is selected, use the connection payload in
section 2 with only `api://<api-client-id>/Payments.Read` and a new name.
Its immutable Toolbox contains only `get_payment_summary`. Preserve the
existing review connection, scopes, versions and endpoint. Do not route
review calls to this payment-only endpoint.

The current persona reconciler intentionally rejects broader Alice consent.
Only after explicit authorization, change Alice's `Business` scope list in
`configure-poc-access.ps1` to `@('Orders.Read', 'Payments.Read')`, preserving
her exact roles and excluding downstream `workflow.approve`. Run its normal
preview without `-Apply`, review the exact existing agent/client, Business
resource and Alice `Principal` grant, then apply only the approved change.
Read back the same grant and verify scope-only PATCH, unchanged Bob/other
users, no `AllPrincipals`, and unchanged Alice `Order.Support`.
This is a proposed permission change, not selected provisioning behavior.
Payment calls still require a separately reviewed endpoint binding before
testing. Business requires both `Payments.Read` and `Order.Supervisor`, so
Alice's role must deny payment before any database projection. Use one fresh
ORS-002 case after approval; correlate `business.read` denial and verify zero
decisions/effects. Never replay an unknown case or count token-exchange failure
as a Business denial.

Finish with the existing selected live matrix: Alice order allowed/payment
denied; Bob order/payment allowed; existing no-summary automatic resolution
and cross-user review preserved. Missing consent or transport failure is
not proof that Business denied payment. Configuration examples and offline
script tests make no live authorization or deployment claim.
