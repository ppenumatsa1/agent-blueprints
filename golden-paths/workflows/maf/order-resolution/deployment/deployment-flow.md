# Order Resolution deployment flow

The approved task plan and selected maturity policy determine the target,
operations and evidence. This is a dependency map, not authorization or a
new gate. [Deployment procedures](README.md) own the commands; historical
observations are in the [deployment record](plan.md).

```mermaid
sequenceDiagram
    actor Operator
    participant Azure as Azure foundation and identity
    participant PG as PostgreSQL
    participant ACR as Container Registry
    participant Foundry as Foundry and Toolbox
    participant Apps as Container Apps
    Operator->>Azure: Inspect scope, targets, permissions and starting state
    opt Authorized new environment
        Operator->>Azure: Preview and provision foundation
        Operator->>Foundry: Resolve first version, invocation isolation and route outside image update
    end
    opt Authorized database work
        Operator->>PG: Inspect roles and schema, migrate or seed only if selected
    end
    opt Selected image build and publish
        Operator->>ACR: Build selected components and record immutable digests
    end
    opt Selected hosted update
        Operator->>Foundry: Verify connection and Toolbox, publish against expected route
        Operator->>Foundry: Change route only when separately authorized
    end
    opt Selected app update
        Operator->>Apps: Deploy selected images and confirm serving traffic
    end
    Operator->>Apps: Verify selected health, acceptance and telemetry
    Note over Operator,Apps: Reconcile unknown outcomes before any retry or rollback
```

## New isolated environment

1. Select and authorize the new tenant/subscription scope, region/model,
   budget and fresh names. Inspect and then prepare the API and SPA
   registrations if authorized.
2. Preview the foundation without `appDeployment`; provision it separately
   if authorized. Read back the foundation and any partial failures.
   The planned ingress names are not running apps or network evidence.
3. Resolve the **manual bootstrap boundary** before treating this as a
   rollout. Independently establish effective first-create invocation
   isolation (including inherited RBAC), then plan the first hosted version
   and its fixed route, Blueprint and project connection, API ingress and
   roles, distinct Business reader identity and database schema/grants, and
   dependent Toolbox. The image publisher cannot create the first version
   for an agent without a fixed route; source packaging/publication does
   not solve the authorization or endpoint-ordering problem. The repository
   has no verified full bootstrap here. Stop the affected dependency if its
   permissions, endpoint or ordering cannot be resolved; do not invent or
   reuse prior-environment values.
4. Once dependencies are verified, separately authorize the app deployment
   with real endpoints, digest-pinned images and the selected approval mode.
   Verify actual HTTPS ingress, application-boundary authentication, serving
   revisions and selected scenarios. A foundation checkpoint is not a live
   deployment or readiness pass.

See [foundation procedures](README.md#new-isolated-environment-foundation-checkpoint)
and the [infrastructure inputs](../infra/README.md).

## Existing environment

Read back the starting state of the scoped resources and assess in-flight
work and compatibility. The rows below are conditional; order dependent
operations by what they consume, not by the table alone. Do not reprovision
the foundation during an image or Toolbox update.

For a **hosted-only** update, select hosted build, publication, and any
authorized routing change without redeploying unchanged apps. For an **API-only**
update, use the API image and verify its actual dependencies and serving
revision without republishing Foundry. **Documentation-only** work does not
change Azure; use the checks selected for the documentation candidate.

| Selected operation | Dependency and readback |
| --- | --- |
| [Build and publish OCI images](README.md#build-and-push-selected-images) | Build the selected source and components. Hosted uses a generated local context, API and SPA use the project root. Check selected images, then push and record resolved digests only if authorized. A registry digest is not a serving-revision observation. |
| [Prepare database](README.md#selected-database-preparation-or-migration) | Inspect only compatible schema and effective runtime roles needed by the change. Create mappings, grants, schema or synthetic seeds only when actually needed and authorized. Verify TLS and the separate Business reader before its consumers roll. |
| [Prepare delegated connection or Toolbox](README.md#delegated-business-toolbox) | The selected connection needs the correct live Business MCP endpoint and delegated identity semantics. If needed, [reconcile per-user consent](README.md#selected-per-user-delegated-consent) without changing other users. Read back an immutable Toolbox version and exact allowlist before a hosted version references it. |
| [Publish a hosted version](README.md#selected-hosted-publication) | Current image mode needs the candidate digest, the expected existing fixed route and a stable operation ID. Reconcile readiness/identity; do not replay an ambiguous create. The separate source mode remotely builds a ZIP and does not check the route. Publication does not promote the fixed route. |
| [Update an API or SPA image](README.md#selected-container-apps-image-update) | Apply only the named image/settings, after its actual dependencies. Verify the active revisions and serving traffic; a new revision alone does not prove traffic switched. Verify the API's own Entra and Business authorization; do not add Easy Auth. |
| [Change the hosted route](README.md#selected-hosted-route-change) | A separate authorized change after the target version is acknowledged, active, compatible and ready to serve. Compare the old selector before writing and confirm exactly the intended change afterward. |
| [Verify and handle failure](../verification/README.md) | Check only selected cases and required evidence. Reconcile unknown writes or business effects before any safe authorized recovery. See [operations](operations.md); image rollback does not undo route, setting or database changes. |

See [identity flow](../docs/identity-flow.md) and
[data and state](../docs/data-and-state.md) for dependency boundaries.
