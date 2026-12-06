# Azure/Foundry Workstream A: native MAF hosting

## Authority and use

The [active plan](../../.azure/deployment-plan.md) selects the current
operations, dependencies and authorization. The
[POC skill](../../.github/skills/azure-poc-deploy/SKILL.md) applies the
procedures below only when selected or required by an applicable dependency or
gate. Historical observations in this document are not current status or
authorization.

## Historical permissioned-tool checkpoint

At this checkpoint the proposed target used **`assigned_reviewer`**. That mode
requires distinct requester/reviewer accounts, self-decision disabled and
reviewer first sign-in/MFA when applicable. The active plan, not this history,
selects the current mode. Supported hosted human/case/run delegation and
connected MCP execution were unverified at this checkpoint; do not replace
them with a model argument or persisted bearer header. Exact-candidate
CI/security and immutable image provenance remain required for an applicable
journaled rollout.

The selected hosted-tool implementation uses application-authorized start
grants, not Foundry OAuth OBO. The API validates the human and creates a
short-lived grant; trusted platform context is claimed once and MCP checks
the workload, immutable run tuple and original authority independently.
Do not add Toolbox, endpoint-mode, OAuth delegation consent or Azure RBAC
changes merely to enable this design. Genuine `Order.Support` and
`Order.Supervisor` API application roles and approved human assignments are
still required. The opt-in runtime is connected locally; live proof remains
pending.

At that checkpoint the two user-only role definitions had been added to the
existing development API and verified on its service principal. Synthetic
account assignment and interactive sign-in are separate from that read-back;
no Azure RBAC, broad consent or reviewer changes were part of the role update.

The demo reconciler verifies accepted assignments via exact resource-side
receipts rather than relying on immediate user-index propagation. Missing
or contradictory receipts stop for reconciliation; never blindly repeat a
possibly accepted write. Source/generated identity tests cover the behavior,
not actual sign-in or live provisioning.
Its explicit `--discard-generated-passwords` demo apply option automates account
creation without displaying or storing initial passwords; an administrator
must reset each new active account before sign-in. MFA and self-service-reset
enrollment are not established by creation.
`--generic-names` opts in to reusable names, and generic cleanup retains those
accounts. A separate, explicitly authorized owned-user soft-delete utility
supports read-only reconciliation by exact deleted object ID and timestamp.
Graph may change a deleted UPN; do not retry an uncertain delete.

Profile migration `0012` is additive and separate from `0010`/`0011`; use
the [migration procedure](#phase-2-one-existing-resource-rollout-and-verification)
when it is required. Local PostgreSQL tests do not attest Azure privileges or
authorize a cloud write.

## PR #62 shared-mode hosting boundary

**Historical local-only checkpoint, not current deployment status.** The
isolated synthetic milestone adds an opt-in `app_users` policy, with default
`assigned_reviewer` unchanged. App admission and delegated read/write/approve
scopes must be verified server-side; a separate reviewer, approver-role
assignment or legacy operator grant is not required for shared cases. Keep
the legacy protected self-decision flag disabled. Cases retain their original
mode and policy version; do not relabel existing strict or legacy cases.

At that checkpoint the full local verification matrix had passed, but exact-head
CI and [security evidence](application-security.md#github-and-application-security-gate)
were pending. The prior `5e5d53e4` CI was not evidence for that candidate.
The intended rollout used existing resources and serialized, journaled writes;
no new infrastructure, consent, RBAC, firewall or grant changes were in scope.
Review both migration layers and preserve configuration, secrets and
identities. At that checkpoint mixed-revision compatibility was unverified.
The [shared-mode safeguard](../../.github/skills/azure-poc-deploy/SKILL.md#mode-selection-and-separately-authorized-phases)
governs later submissions; rollback must account for in-flight work, not only
routes.
Record same-account, rejection, telemetry and cross-user evidence separately.

This historical note does not select either mode for a later task. The
deployment skill distinguishes their authorization boundaries; local results
do not themselves prove either branch deployed.

## Historical PR #62 strict-mode development POC follow-up

Native graph, durable replay and telemetry changes passed local checks;
distinct-identity live acceptance remains unverified. The previously deployed
candidate is not evidence for the new code. Self-decision stays disabled. The
requested generic reviewer and API approver-role assignment are prepared
locally only; no Entra user, assignment or Azure resource has been changed.

In a bounded prior synthetic trace, four 404 spans matched nearby state-store
lookup logs and one matched a task-store lookup log. The pinned SDK handles
some missing lookups, but these spans retain their error status. New allowlisted
operation labels have local privacy/parentage/status tests; live rendering and
browser-to-API tracing are unverified. The exporter can still show `GET /`
when URLs are origin-only. SDK privacy #66 and Azure Policy #65 remain open.

At that checkpoint, integrated local checks and exact-head CI were planned
before an existing-resource deployment. The skill and active plan select
applicable checks; exact-head CI remains required before deployment. The
historical sections below are not current-candidate evidence.

For that historical strict-mode checkpoint, the user permitted abandoning old
development checkpoints. Local tests showed the new graph rejects a legacy
checkpoint without an effect; preserving or draining them was not a
prerequisite for that checkpoint. The shared-mode safeguard above still
applies. Preserve authorization and idempotency and stop for a concrete
uncontrolled side-effect risk. Live Foundry checkpoint behavior remains
unverified.

For hosted policy failures, the API reconciles completion only against the
case-bound acknowledged Responses operation and matching completed failure
output. Local API and pinned-SDK tests distinguish completed graph execution
from durable terminal checkpoint storage: a forced terminal-save failure left
an earlier checkpoint despite a completed response. The live Foundry retrieval
route and hosted recovery remain unverified.

## PR #62 resumable distinct-identity closeout

**Historical strict-mode closeout.** Use its reviewer phase only when the
task selects or requires strict reviewer preparation. Its recorded target,
permissions, gate results and blockers are historical; consult the active plan
for current scope and evidence. The migration and publisher procedures remain
available for independently selected and authorized operations.

The [deployment skill](../../.github/skills/azure-poc-deploy/SKILL.md) governs
the two phases. This is a development POC, not production approval. The PR
remains draft. Source `42bd5385bf19e74b54433f38e427598478b8644b` passed
[8/8 exact-head CI checks on attempt 2](https://github.com/ppenumatsa1/agent-blueprints/actions/runs/46669295926);
later commits require their own exact-head checks. Track the current candidate
and each observed operation in a private, non-secret session checkpoint and
the existing reviewer and publisher journals. A checkpoint does not itself
authorize or prove any operation.

### Read-only preflight and review

- Match the signed-in tenant and subscription, the API registration and
  enterprise application, the reviewer and requester, and all existing
  resource IDs against the authorized target. The owner of a personal,
  single-operator tenant may attest isolated nonproduction use for this
  synthetic POC; record that as **owner-attested**, not independently verified.
  Shared tenants and workflows requiring two different people retain
  independent review and independent nonproduction verification. Production
  provisioning is outside this runbook. An operator flag or matching IDs is
  not proof of isolation. Verify an enabled user-assignable
  `Workflow.Approver`, current delegated access and active directory role.
  Reuse existing permissions;
  do not automatically grant missing scopes or roles. Broad delegated Graph
  scopes, if already present, require particular care and review.
- Inspect the current Foundry agent's single concrete 100% route and active
  version, both Container Apps, registry build/push access, hosted identity
  bindings, telemetry reads, and PostgreSQL migration state and ownership.
  Resource visibility or listed ARM actions alone do not prove data-plane
  write access. Verify `ORDER_RESOLUTION_POC_SELF_DECISION=false`.
- The read-only check for that historical POC matched the prior tenant and
  subscription, observed the approver role, the fixed active Foundry route,
  both apps and registry, and indicated Container App write and ACR
  source-upload/schedule actions. A later read-only check using the guest
  administrator's full UPN succeeded: `0007` and `0008` are needed, the
  administrator owns the observation table, and the deployed API managed
  identity matches the database role and existing default table privileges.
  The earlier short-email failure did not establish that the identity lacked
  administrator access. No migration was applied. Effective registry push
  and hosted telemetry access remain unverified. The model-based security
  review was blocked and returned no verdict. At that earlier checkpoint the
  user deferred the new
  [GitHub and application security gate](application-security.md#github-and-application-security-gate)
  to the next iteration; it was not passed for that checkpoint. This historical
  deferral does not waive the gate for a later task. Existing critical and
  security-critical checks remain required. A subsequent read-only reviewer
  preflight matched the owner-attested tenant, API and requester, found the
  proposed reviewer absent, and inspected existing permission indicators and
  member defaults. Actual Graph write access remains unverified. The
  reconciler's separate offline preview is conditional, not a tenant diff.
  No live Entra or Azure changes occurred in these preflights. The owner's
  isolation attestation is not independent proof.

The owner subsequently ran the authorized reviewer handoff, which returned
HTTP 400 on user creation. Its private journal recorded the user write as
rejected and no assignment attempt; a read-only check matched the target and
found the reviewer absent. The original Graph error body was not retained,
so diagnose the cause and reconcile state before an authorized retry. First
sign-in and MFA remain incomplete.

### Phase 1: reviewed reviewer and MFA handoff

After the applicable independent review or the narrow recorded owner
attestation above, the required read-only target and permissions checks, and
explicit Entra authorization, follow the
[reviewer instructions](../../profiles/order-resolution/overlay/docs/order-resolution.md#optional-generic-development-reviewer).
Inspect first, then use its private journal to create or adopt the generic
member and assign only this API's existing `Workflow.Approver`. Under the
personal exception it must be a dedicated POC test reviewer. Reuse on any
other project requires a separate explicit assignment. Keep self-approval
disabled and preserve existing credentials. If a call is ambiguous, stop and
inspect the actual user, assignment and journal before any retry.
For a new member, password entry requires a trusted interactive terminal.
The current agent shell is noninteractive, so the operator must run that
step locally rather than sending or piping a password to the agent.

Open Studio in a separate, isolated reviewer browser profile. Pause for the
user to complete first sign-in, password change and MFA directly; do not read
browser storage, extract tokens or record credentials in chat, logs or
deployment artifacts. Record the user's confirmation as an assertion. After
the user confirms, resume from the private checkpoint and recheck the exact
candidate, target, reviewer assignment, permissions and authorizations.
Authentication and an audited distinct-actor decision are observed separately;
two accounts controlled by one person are not independent human oversight.

For explicitly authorized synthetic live checks, the
[deployment skill](../../.github/skills/azure-poc-deploy/SKILL.md#live-browser-authentication)
also permits designated dedicated Edge test profiles under its stated
authentication, privacy, and browser-approval boundaries. This does not change
strict-mode distinct-actor requirements or authorize Foundry portal access.
Local Playwright remains isolated; live browser automation and isolated
Playwright results are separate evidence.

The local Studio candidate displays the selected MSAL account in its header
for operator awareness; this is not server-side authorization evidence. At
that checkpoint the deployed app did not yet include this UI change. Any
rollout requires scoped authorization and exact-head validation.

### Phase 2: one existing-resource rollout and verification

Select only operations and dependencies required by the active plan and
covered by applicable authorization; an existing approval may cover multiple
operations within its recorded limits. Step 1 is the migration procedure.
Steps 2–4 describe the historical full strict-mode rollout, not automatic
requirements for a component-only task or a no-deployment POC test.

For affected database-backed components, inspect and validate the applicable
schema and runtime access even when no migration is selected. With API MCP
enabled, startup validates the demo and tool-event schemas and, when hosted
tools are enabled, the hosted-tool schema and runtime role, even for a
no-summary flow. Use a schema-owner identity only when an authorized migration
requires it; existing compatible revisions are not reapplied. The
`inspect-existing`, `inspect-tooling` and `inspect-hosted-tools` actions below
are read-only checks for their respective schema layers. Use existing
authorized database access and verify the actual runtime role separately;
inspection alone does not establish that role's privileges.

1. **When an authorized migration is required**, as an existing schema owner,
   coordinate writers and use the exact candidate's migration manifests.
   Configure `MIGRATION_DATABASE_URL` for
   that owner with verified TLS and a bounded connection timeout; supply any
   short-lived credential only in the invoking process, never in the URL,
   command history, journal or logs. From the generated `backend` directory,
   read the existing `alembic_version` and verify the candidate's migration
   head is `0002`. If and only if the existing base revision is `0001`, apply
   the reviewed base migration:

   ```sh
   python -m app.infrastructure.migrations upgrade
   ```

   Then inspect the Order Resolution profile migrations and, only after
   review and within applicable authorization, apply those reported `needed`:

   ```sh
   python -m app.order_resolution.migrations inspect-existing
   ORDER_RESOLUTION_RUNTIME_DATABASE_ROLE="<existing-runtime-role>" \
     python -m app.order_resolution.migrations upgrade-existing --confirm-authorized
   ```

   The base command applies only the pending reviewed base revision and uses
   bounded lock and statement timeouts. The profile inspection checks the
   base head, prior markers and known event-table/constraint/trigger shape; it
   is not a complete database audit. The authorized profile operation verifies
   pinned SQL hashes and applies only missing `0007`, `0008` or `0009` in one
   transaction with bounded timeouts. Base `0002` binds case policy; profile
   `0009` binds proposal and hosted-decision policy. It checks existing runtime
   schema and event-table privileges before commit, rolling back if they are
   absent. Neither layer changes firewall rules nor grants privileges. If one
   layer succeeds and the other fails, stop and inspect actual state; do not
   downgrade or replay an ambiguous write. Independently match the supplied
   runtime role to the API's actual database identity; checking an arbitrary
   role does not prove that the API can use the tables.

   For the permissioned synthetic-tool candidate, profile revisions `0010`
   (synthetic data tables and tenant-binding trigger) and `0011` (tool event
   constraint) are separate from `upgrade-existing`. Confirm the existing
   authorization explicitly covers those revisions, and confirm that it also
   covers any synthetic seeding. After `0009` is validated, inspect their state
   without writes:

   ```sh
   python -m app.order_resolution.migrations inspect-tooling
   ```

   The command checks the pinned migration files, prior schema, supported
   event constraint and, when present, the demo schema manifest. It reports
   `needed` or `already_present`; it does not check the runtime role's demo
   privileges or seed data. If `0010` is `needed` and covered by the scoped
   authorization, apply it, then validate the actual API runtime role:

   ```sh
   python -m app.order_resolution.migrations upgrade-demo --confirm-authorized
   ORDER_RESOLUTION_RUNTIME_DATABASE_ROLE="<existing-runtime-role>" \
     python -m app.order_resolution.migrations validate-demo
   ```

   Run `validate-demo` even when `0010` was already present. The upgrade
   commits before this separate privilege check; if validation fails, stop,
   inspect and record the actual schema, and do not add grants without
   applicable authorization. If `0011` is `needed` and covered by the scoped
   authorization, apply it using the same verified role:

   ```sh
   ORDER_RESOLUTION_RUNTIME_DATABASE_ROLE="<existing-runtime-role>" \
     python -m app.order_resolution.migrations upgrade-tool-events --confirm-authorized
   python -m app.order_resolution.migrations inspect-tooling
   ```

   Both actions verify the pinned SQL and known schema; `0011` checks the
   prior profile/demo state and event privileges in its transaction. Neither
   action grants privileges or seeds data. Inspect again and reconcile any
   ambiguous outcome before retrying. These commands have local PostgreSQL
   coverage only; live permissions and schema remain unverified.

   The connected hosted-tool candidate additionally requires reviewed profile
   migration `0012`. After `0010` and `0011`, inspect it separately; an
   `inspect-tooling` result does not cover `0012`:

   ```sh
   python -m app.order_resolution.migrations inspect-hosted-tools
   ORDER_RESOLUTION_RUNTIME_DATABASE_ROLE="<existing-runtime-role>" \
     python -m app.order_resolution.migrations upgrade-hosted-tools --confirm-authorized
   ```

   Apply `0012` only when needed and covered by the recorded authorization.
   The upgrade validates pinned schema and function bodies and the actual
   runtime role's privileges transactionally without granting access; a
   failed validation rolls back. Preserve the existing runtime-role setting.
   These migration actions use bounded lock and statement timeouts; they do
   not change firewall rules, grants, identities or roles. Synthetic seeding
   must be covered by applicable scoped authorization.
2. For each selected new image, build from the exact reviewed CI head, verify
   registry digests and privately retain the currently serving images, route,
   revision, configuration and secret references. Reuse an unchanged component
   only after the skill's provenance and compatibility checks. For a selected
   hosted publication, use the existing journaled publisher with the current
   concrete serving version fixed at 100%; verify candidate
   identity, access, image and active state before route promotion. Update only
   selected existing API and web apps, preserving their identities, unrelated
   configuration and secrets. Verify health, route and settings after each
   acknowledged change. Coordinate a single writer and do not replay an
   operation with an unknown outcome.
3. When strict-mode approval verification is selected or required, in separate
   requester/reviewer profiles, submit a fresh synthetic
   approval-required case using the designated reviewer and approve it.
   Verify the persisted decision and actor audit, business outcome, one
   synthetic effect and terminal status. Verify authorized event replay and
   its cursor behavior. Run the independent synthetic scenarios only when
   their own evidence is available.
4. When this full strict-mode rollout, `ORS-005`, or an applicable gate
   requires it, check `ORS-005` with an actual post-decision interruption and
   native continuation, not a fixture or completed response. The current
   hosted failure runner explicitly marks that interruption unsupported, so
   this check is blocked until a reviewed live method exists. Check browser-to-API
   propagation separately from API-to-Foundry spans: the current frontend has
   no verified browser tracing. Keep SDK privacy [#66](https://github.com/ppenumatsa1/agent-blueprints/issues/66)
   and Azure Policy [#65](https://github.com/ppenumatsa1/agent-blueprints/issues/65)
   open and record actual evidence and remaining gaps.

`scripts/azure/deploy.ps1` and `scripts/azure/migrate.ps1` are **not** safe
existing-resource-only entry points: they perform provisioning, identity/RBAC,
firewall or grant operations. The scoped migration helper has local PostgreSQL
coverage but has not been run against the live target. A reviewed scoped app
rollout adapter is still needed for unattended execution; the session
checkpoint tracks the handoff but does not make the broad scripts safe. Do not
silently substitute them.

For the earlier POC, private before/after snapshots showed that template-only
API and web updates preserved each app's identity, configuration and recorded
secret snapshots. That is evidence for those updates only, not for the current
candidate. Azure Container Apps treats
[revision changes](https://learn.microsoft.com/azure/container-apps/revisions)
and [application-scoped secrets](https://learn.microsoft.com/azure/container-apps/manage-secrets)
separately. Prepare and review a fresh scoped path, preserve the current
settings, and verify them after each update; do not assume a prior snapshot
proves present state.

### Rollback boundary

Before any authorized rollout, record the current immutable API/web images,
concrete Foundry route, relevant revision settings and secret-preservation
results privately. Coordinate writers and check that the prior binaries and
route can operate with the migrated schema before restoring them. The existing
`scripts/azure/rollback.ps1` restores images only; it does not restore the
Foundry route, API environment or database. Migrations `0007`/`0008` are
forward-only: do not automatically downgrade or delete data. If compatibility
is absent, stop and choose a separately reviewed forward fix or backup-based
recovery with an explicit data-loss assessment and authorization.

Status date: 2026-11-23

This report covers the source and compatibility work for the generated Order
Resolution application's Microsoft Foundry Hosted Agent. Version
`order-resolution:1` is now active with exact-scoped API consumer RBAC and the
hosted API application role. A human-authorized live continuation is still
unverified: the 2026-11-23 operator lacked hosted session-create permission
and delegated API consent, and no reviewed live fault adapter was available.

## Workflow stage observations

The observations in this section describe a historical candidate, not the
active plan's deployment status.

The reference-parity follow-up captures the existing six semantic stage spans;
it does not replace AgentServer initialization, native MAF tracing or Foundry
checkpoints. Each invocation buffers bounded paired events and freezes
event-only batches for the authenticated case-bound API observation route.
The persistence-success event is delivered after business completion through
this separate route, never by replaying an effect/completion operation.

Receipts must match the entire request event count, including duplicate
delivery. Capture completeness is independent of business status: a fully
observed failed stage remains failed with complete capture. Expected delivery
errors retain safe diagnostics and a bounded retry buffer; unexpected lifecycle
errors surface while context cleanup still runs. Retrying old events uses a
separate real operation with a causal Link to the original anchor, not stale
parenting or a new workflow's stage observer.

Retries are process-memory-only, not restart-durable. Missing capture remains
incomplete; historical cases remain lifecycle-only. The real Responses dispatch
has one `foundry.invoke` client span; acknowledged journal reuse is not another
remote call. The deterministic graph still contains one executor and no native
edges/message-send. The safe invocation query retains actual parentage and all
rows while prioritizing semantic/failed/slow signals; it has not been executed
as live candidate evidence and does not physically filter SDK traffic.

Local native SDK/transport regressions validate batch contracts and stage
parentage. Complete Azure hop/destination/duplicate-export evidence,
authenticated live UI and privacy issue #66 remain unresolved. At that
checkpoint this candidate was not deployed; publishing, migration and live
verification require applicable scoped authorization.

## Runtime and state boundary

The hosted AgentServer retains ownership of its telemetry providers and
exporters. Public sync and async HTTPX request hooks reduce dependency URL
attributes to the origin before export. Synthetic local tests cover Azure
Monitor envelope conversion, OTLP encoding, HTTP status, metrics, and W3C
parentage. The hooks were verified for the deployed version-14 callback
dependencies, but do not sanitize baggage or exception text. Other hosted
dependencies still exported query strings. Local probes identified Azure Core
`DistributedTracingPolicy` on the AgentServer async Foundry storage path.
The local candidate installs a version-pinned Azure Core span implementation
that retains safe service origins, parentage, status and sanitized exception
types, plus narrowly scoped SDK, storage and startup log filters. These
controls do not sanitize exceptions logged by unrelated callers. An unset
Azure Core tracing setting may auto-enable when the plugin is installed;
explicit disablement remains effective.

The candidate disables urllib instrumentation: its supported request hook
sanitizes spans but does not remove path and query values from the legacy
duration metric. Explicit urllib spans and duration metrics are therefore
unavailable; HTTPX and native MAF instrumentation remain enabled. The supported
HTTPX tracer-provider option retains tested failure status, safe exception
types, and propagation without exporting exception messages. Optional HTTP
header capture is disabled. Arbitrary parent spans remain outside this
HTTPX-specific control. In local probes, HTTPX duration metrics in `http` and
`http/dup` modes included hostnames. Version 14's published environment does
not explicitly set `OTEL_SEMCONV_STABILITY_OPT_IN`, but platform-injected
process settings are unverified. A local AgentServer bootstrap probe still
exported synthetic baggage through log envelopes and native spans. A synthetic
request through the real Responses host, without inbound baggage, still
exported SDK-created response and conversation identifiers. The candidate
was deployed for synthetic POC use after the SDK privacy timebox expired;
live baggage handling, overall privacy, complete correlation, and metric
preservation remain unverified. The documented
[`configure_observability` API](https://learn.microsoft.com/python/api/azure-ai-agentserver-core/azure.ai.agentserver.core?view=azure-python)
exposes instrumentation options and a replaceable callback, but does not
document an ordered baggage-redaction option. A replacement callback has not
been shown to preserve every managed exporter and native enrichment. A
public-handler prototype preserved tested latency, error and trace signals
but leaked a synthetic checkpoint identifier containing spaces and
synthetic exception details. Direct OpenTelemetry log bypass was reproduced
only by synthetic injection, not established on the inspected request path.
A start-only span processor also misses attributes MAF writes later. A
separate local processor probe showed that configured
`FOUNDRY_AGENT_SESSION_ID` is added to logs even when baggage is cleared;
the live setting and export remain unverified.

The candidate suppresses duplicate HTTPX INFO logs. Local noise probes found
that excluding HTTPX URLs also removes failure spans, context injection, and
duration metrics, while raising the shared AgentServer storage log level
removes slow successful calls. Span filtering can orphan children; no
additional SDK-only reduction preserving these signals was verified.

`profiles/order-resolution/hosted-agent` is copied into every generated Order
Resolution project. Its `ResponsesHostServer` receives a request-aware
`workflow=` factory, creates a fresh native MAF workflow for each request, and
uses the SDK `CheckpointStoreProvider`. The hosted workflow does not import or
configure the generated API's `FileCheckpointStorage`.

The state boundary is deliberate:

| State | Owner |
| --- | --- |
| Hosted workflow checkpoint, pending-response authority, response/session state | Foundry hosting and native MAF checkpoint provider |
| Local development workflow checkpoint | Generated API's private `FileCheckpointStorage` |
| Case, proposal, opaque hosted request correlation, approval decision, audit, effect claim and reconciliation | Application-owned PostgreSQL |
| Ambiguous Responses/publish operation claim | Durable application/operator journal implementing the narrow interfaces below |

No custom workflow orchestrator or checkpoint provider is present. PostgreSQL
does not serialize or replace whole MAF workflows.

## Protocol and authorization contract

The host accepts protocol `responses` version `2.0.0`. A start request contains
exactly `{"case_id":"<uuid>"}`. A resume uses a
`function_call_output` for the framework-issued pending request ID and a strict
`OrderResolutionDecision` containing:

- case and proposal version;
- action and destination identity;
- framework approval handle;
- fixed `foundry-responses` channel;
- approved/rejected decision;
- server-selected conversation binding, with an optional platform session echo.

The parser first calls the public `HostedResponseRequest.get_workflow_responses()`
API so the SDK validates native pending-request authority. The application
adapter then reauthorizes the resolved principal, rejects a different
conversation, channel, or conflicting optional session echo, binds the native
handle to the current proposal at pause creation, and records the
application-owned decision before the workflow continues. Client/model-supplied
identity is never treated as authority.

AgentServer's `scope.user_id` is an opaque platform-resolved identity for the
authenticated API workload, not the human owner/reviewer and not an Entra
object ID supplied by the application. `scope.session_id` is the authoritative
platform session associated with the conversation; the API bridge never
invents one. The hosted container uses `HttpHostedBusinessStore` for both
`HostedIdentityBindings` and `HostedBusinessStore`. It calls only the
authenticated internal API base in `ORDER_RESOLUTION_API_ENDPOINT`, with a
`DefaultAzureCredential` token for `ORDER_RESOLUTION_API_SCOPE`.

The frozen generated API base is `/api/internal/hosted/v1`. The deployment
therefore sets `ORDER_RESOLUTION_API_ENDPOINT` to the API origin plus that
prefix, requests the configured API application ID URI with `/.default`, and
grants the hosted version identity only the dedicated
`Hosted.Workflow.Invoke` application role. The journaled publisher rejects a
missing or different callback base path before claiming a publication.

```python
class HostedIdentityBindings(Protocol):
    def resolve_start_principal(
        self, *, case_id: UUID, caller: CallerContext, conversation_id: str
    ) -> Principal: ...
    def authorize_resume(
        self,
        *,
        case_id: UUID,
        caller: CallerContext,
        conversation_id: str,
        channel: str,
    ) -> Principal: ...
```

The opaque Foundry caller fields and hosted managed-identity app role cannot
establish end-user authority. Before native start or resume, an authenticated
application command must pre-establish the exact case, human principal,
server-selected conversation, and channel binding before Responses dispatch.
The platform `user_id`, `session_id`, and `call_id` remain separate opaque
workload correlation and cannot be compared to or substituted for the human
principal. The hosted
`/bindings/start` and `/bindings/resume` calls are verification-only gates: they
return the already-bound owner or reviewer Principal and must return an
authorization failure when the binding is absent or mismatched. They must never
assign a case owner/reviewer from hosted correlation input. A different
conversation, channel, or unchecked client ID fails closed; the public hosting
SDK separately rejects a request `agent_session_id` that conflicts with
`FOUNDRY_AGENT_SESSION_ID`.

The generated API loads the explicit factory module spec
`order_resolution_hosted.bridge:build_workflow_host`. Its narrow composition
contract is:

```python
def build_workflow_host(
    settings,
    store,
    authority_bindings,
    operation_journal,
) -> ResponsesWorkflowHost: ...
```

`ResponsesWorkflowHost.start(case_id, actor)` creates or reconciles the
server-selected conversation, persists the authenticated owner binding, then
dispatches the native Responses start. `resume(case_id, actor,
decision_command)` loads the existing conversation, persists the authenticated
reviewer and exact decision intent, then sends one structured
`function_call_output`. Both Responses calls include the conversation and omit
`agent_session_id`; Foundry supplies and validates the stable platform session.
The authority adapter owns those direct PostgreSQL bindings; Agent A does not
apply or record the business decision in this API bridge. Stable operation IDs
are `case:{id}:conversation`, `case:{id}:start`, and
`case:{id}:decision:{proposal_version}`. There is no generic `/runs` protocol
or fallback host, and missing factory composition fails closed. The bridge
acquires Foundry tokens only through
`ManagedIdentityCredential(client_id=settings.api_managed_identity_client_id)`;
it does not fall back to a developer or ambient credential.

Generation copies the exact transitive API bridge manifest (`bridge.py`,
`client.py`, and the app-owned `credentials.py` dependency) into the backend
build context as a lightweight `order_resolution_hosted` package with a
non-eager initializer. The typed manifest is checked against relative sibling
imports from the bridge entry point, so generation fails if a dependency is
missing or an unrelated hosted-runtime module is added. The backend image
copies that package directly and does not import the sibling hosted-agent
source, expand its Docker context to the repository root, or install the
hosting SDK. The full hosted package initializer is also non-eager.
Instantiation tests require byte-for-byte API/hosted module parity and an
import resolved from the backend directory.

The API implements the exported `HostedBusinessStore` seam against its
application-owned PostgreSQL state:

```python
class HostedBusinessStore(Protocol):
    def prepare_hosted_approval(
        self, case_id: UUID, candidate_request_id: str, *, channel: str
    ) -> Proposal: ...
    def claim_hosted_decision(self, decision: DecisionRecord) -> DecisionRecord: ...
    def finish_hosted(self, case_id: UUID) -> None: ...
```

`prepare_hosted_approval` atomically persists or returns one stable opaque
request ID for the business pending state. Agent A supplies that ID to native
`request_info(request_id=...)`. `claim_hosted_decision` authorizes and records
one decision without requiring a local checkpoint ID. `finish_hosted` marks
the business projection complete only after the native executor applies the
approved/rejected or automatic result. These methods may correlate the opaque
request ID, but must not store Foundry checkpoint bytes or fabricate a local
filesystem checkpoint ID.

The HTTP adapter uses the case-bound routes
`POST /cases/{id}/bindings/start`, `/bindings/resume`, `/read`,
`/proposal/read`, `/approvals/prepare`, `/decisions/claim`,
`/effects/apply`, and `/finish`. Each request carries the exact conversation,
channel, and principal-kind fields as applicable. Separate
`platform_user_id`, `platform_session_id`, and `platform_call_id` fields are
opaque correlation only and must not select or create human authority. The
decision route receives the original native handle and resolves the
authoritative actor API-side; the hosted process does not manufacture an actor
identity. Every state-changing call carries a stable `Idempotency-Key`; lost or
malformed acknowledgments become ambiguous and are not replayed automatically.
Case responses omit checkpoint fields; the adapter constructs only local
`None` placeholders required by the existing domain model and sends no
checkpoint bytes.

Public hosted-agent egress has no isolation or stable source-IP guarantee.
Therefore the hosted container receives no database URL, PostgreSQL
credential, TLS root, or database identity setting and never opens PostgreSQL.
The protected API endpoint remains responsible for authorization, network
access, migrations, and database pooling.
The source requirements retain pinned `psycopg[binary]==3.3.9` only because
the shared generated `app.domain.models` module imports `psycopg.Connection`
at module load. Package presence is not a hosted database path and supplies no
DSN, credential, network access, pool, or connection attempt.

## Responses client and lost acknowledgments

`order_resolution_hosted.client.ResponsesClient` uses
`DefaultAzureCredential` with `https://ai.azure.com/.default`, sends
`store=true`, binds an explicit server-selected conversation, deliberately
omits caller-supplied `agent_session_id`, and emits structured
`function_call_output` resumes. The public SDK compatibility test verifies that
hosted scope uses `FOUNDRY_AGENT_SESSION_ID` and rejects a conflicting request
session.

Every create has an application operation ID and canonical request digest.
`OperationJournal.claim` must atomically return `OperationClaim(acquired=True)`
only for the process that inserted the new claim. An existing `pending` record
has no current owner proof, becomes `unknown`, and is not sent again. A
concurrent original owner may still complete its one in-flight request and
record the authoritative acknowledgment. Identical acknowledged duplicates
return the recorded remote ID; conflicting duplicates fail. A create
acknowledgment is not proof of workflow completion. If a Responses create
returns an ID with `status: failed`, the journal records the terminal `failed`
outcome and ID, and the API surfaces a hosted workflow error. The same key
continues to fail after restart without another POST. Apply the profile
migration before running the updated API; existing acknowledgments are not
reclassified.

For start/resume operations, the failed journal transition, case failure and
audit event share one PostgreSQL transaction. An existing case failure is not
overwritten; a failed journal also prevents a new hosted decision if the case
already had a different failure code. Delayed pending and action callbacks
preserve the failure until `finish_hosted` verifies the matching business
outcome. The UI hides approval while any failure code is present. This does
not fabricate a terminal business outcome or hosted checkpoint, and does not
establish that a later background Responses failure will be detected.

A connection error, timeout, 5xx, malformed 2xx JSON, or success body without
an authoritative ID changes the operation to `unknown`; the client does not
replay that POST. Malformed response bodies are not retained in the journal or
surfaced in the error. `reconcile_acknowledgment` requires exactly one
authoritative remote ID supplied by a trusted query/operator path. An empty or
ambiguous search does not prove absence and leaves the operation `unknown`.
Later background failure observation and a production authoritative lookup
remain unverified. HTTP 429 handling is unchanged; it does not permit replay.

The included in-memory journal is only for local tests. Agents B-D must supply
a durable journal with atomic insert/claim ownership and update semantics and
an operator-visible reconciliation path before hosted use.

## Source package and publishing

Generated projects receive
`scripts/foundry/publish_order_resolution_hosted.py`. It creates a deterministic
ZIP containing `main.py`, pinned `requirements.txt`, the hosted package and the
generated `backend/app` source. The source contract uses:

- runtime `python_3_13`;
- entry point `python main.py`;
- remote dependency resolution;
- Responses protocol `2.0.0`;
- the explicit runtime allowlist documented below.

The model deployment name is required configuration and is not hard-coded.
The reported East US 2 catalog examples (`gpt-4.1-mini` `2025-04-14` and
`gpt-4o-mini` `2024-07-18`) are deployment choices for the authorized
deployment workstream, not runtime defaults.

The publisher fallback calls the public
`AIProjectClient.agents.create_version_from_code` API with a
`HostedAgentDefinition`, ZIP SHA-256, operation metadata, and `retry_total=0`.
An exception or missing returned version is `unknown` and cannot be replayed
until `list_versions` finds exactly one version with matching operation ID,
publication digest, and archive digest.

The publication digest binds the project endpoint, explicit project resource
ID, target agent name, source archive digest, CPU/memory, Python runtime, entry
point, dependency resolution, protocol/version list, model deployment, and
host environment inputs. Reusing an operation journal for any different target
or configuration fails closed before an SDK create. Publishing requires
`FOUNDRY_PROJECT_ID` plus an explicit hosted runtime allowlist:

- `FOUNDRY_PROJECT_ENDPOINT`;
- `AZURE_AI_MODEL_DEPLOYMENT_NAME`;
- `APPLICATIONINSIGHTS_CONNECTION_STRING`;
- `SOURCE_REVISION`;
- `DEPLOYMENT_REVISION`;
- `ORDER_RESOLUTION_API_ENDPOINT`;
- `ORDER_RESOLUTION_API_SCOPE`;
- `ORDER_RESOLUTION_API_TIMEOUT_SECONDS`.

The publisher also sets the non-caller-overridable runtime safety value
`AGENTSERVER_FLUSH_MODE=async` and the non-caller-overridable authentication
selection `APPLICATIONINSIGHTS_AUTH_MODE=entra`. AgentServer Responses `2.4.0`
documents
background flushing as the default and warns that it can lose the final
request's spans when the platform does not provide a post-response drain
window. The async mode is the supported request-awaited path: it runs
`force_flush` off the event loop before response finalization. A live
version-2 trace preserved W3C context in API callbacks but lost all hosted
parents under the background default, so this setting is required for the
observed Foundry sandbox behavior. It does not create another provider or
exporter and cannot be changed through the publication caller's runtime input.
The pinned AgentServer core maps Entra mode to a system-assigned
`ManagedIdentityCredential()` supplied through the Microsoft OpenTelemetry
distro. This is required because the Application Insights component disables
local authentication. The deployment orchestrator assigns the resulting
hosted-version identity `Monitoring Metrics Publisher`
(`3913510d-42f4-4e42-8a64-420c390055eb`) at the exact component resource ID
only; the publisher itself still performs no RBAC mutation.

For a Foundry project connected to an Application Insights component with
local authentication disabled, the project connection uses
`authType: ProjectManagedIdentity`, has no credentials, and supplies the
connection string via `metadata.ApplicationInsightsConnectionString`. The
project's managed identity also needs `Monitoring Metrics Publisher` at the
exact component scope; the hosted identity's corresponding role remains
separate. The connection string comes from a secure deployment parameter and
must not be committed. See the [Microsoft Entra trace-ingestion
guidance](https://learn.microsoft.com/azure/foundry/observability/how-to/trace-ingestion-entra-authentication).

A fresh synthetic POC request produced a connected API -> Foundry platform ->
hosted `invoke_agent` -> native MAF workflow -> API/database transaction in
the existing Application Insights component after correcting the project
connection and scoped project role. The Foundry portal view remains unverified
because the available data-plane trace read returned `403`. This evidence does
not validate the broader deployment plan or production readiness.

AgentServer Responses `2.4.0` exposes `ResponsesServerOptions.create_span_hook`
as its supported create-lifecycle extension point, but defaults it to `None`.
The pinned core `TraceContextMiddleware` extracts and attaches incoming W3C
context without creating a SERVER span, and the Responses package's
`CreateSpan` is only a hook dispatcher. The version-4 proof confirmed this
boundary: 100 hosted dependencies and 193 hosted logs exported without
authentication or exporter errors, while 83 hosted spans referenced one
non-indexed remote platform parent and no `invoke_agent` root was emitted.

The host therefore supplies a minimal application-owned hook. It resolves the
already-configured global tracer at request time, starts one INTERNAL
`invoke_agent` anchor under the attached remote W3C parent, makes it current for
native MAF and business spans, and ends it before AgentServer's supported async
flush. A `ContextVar` isolates concurrent requests. Only an explicit metadata
allowlist is copied; prompts, messages, tool arguments/results, payloads, and
exception messages are excluded. Failures record only `error.type` and ERROR
status. The span is marked `app-owned-invoke-agent` with the public hook source
and remote-parent fact so the verifier can distinguish the unavoidable
platform gap from arbitrary orphaned telemetry. `SOURCE_REVISION` and
`DEPLOYMENT_REVISION` are privacy-safe, publication-bound hosted inputs.

The version-5 live proof on source/deployment revision
`acf2911b76b470d5b7254d97ba2b6934f5444ddb` validated this boundary.
Trace `9ff606620c4a4d728da127c531ffef40` has exactly one hook-created
`invoke_agent` dependency root, 101 hosted spans, 37 API spans and 136 resolved
parent edges. Its two unmatched parents are explicitly classified as the
external caller context and the non-exported AgentServer platform context; the
hook root carries the required remote-parent marker. Foundry indexes the same
root with conversation
`conv_074ee32a0eb689c100PoXtqRjgxlaM5N448mfki3JExHKiP9mR`, version 5 and the
active hosted session. App Insights reports zero correlated exceptions,
exporter failures, raw semantic-content fields or synthetic payload leaks, and
the durable case remains pending with zero effects. Start-path proof passes;
resume and its explicit durable link remain separately blocked until the
assigned reviewer credential is available.

This customization does not recreate native MAF spans or replace the provider,
exporter, propagation, instrumentation, enrichment, sampling, or flush
pipeline. As read-only behavioral evidence, `ppenumatsa1/maf-monorepo`
revision `45430753c5f3e75716ea3822d2b2b52fbb4f1c34` also creates its own
handler-level Responses invocation span; it does not demonstrate a
package-generated root and no code was copied from it. The public option is
documented in the
[Microsoft Learn `ResponsesServerOptions` API](https://learn.microsoft.com/python/api/azure-ai-agentserver-responses/azure.ai.agentserver.responses.responsesserveroptions).

The project endpoint in the runtime environment must match the publication
target. Every allowlisted value is injected into the public
`HostedAgentDefinition` and bound into the publication digest. Embedded
database settings, non-HTTPS API endpoints, invalid API scopes, undeclared
runtime variables, and invalid timeout values fail before create.

The file journal uses an OS-level lock and a unique owner token. Only the
process that atomically creates a new `pending` claim may call the SDK. A
preexisting pending record becomes `unknown` and is not resent; a concurrent
original owner may still record its one authoritative result. The helper
packages or publishes only; it does not provision infrastructure or change
RBAC.

After an acknowledged create, the CLI safely polls the public
`agents.get_version(agent_name, agent_version)` GET until the platform-created
identity is available. The first phase returns the identity even when the
version is still creating, so the infrastructure workstream can grant
the hosted identity access to the protected API and exact Application Insights
component before any invocation.
Rerunning the identical operation with `--require-active` performs no create and
polls the same version until it is active. The JSON record includes the agent
version, data-plane version ID, agent GUID, provisioning status, identity
principal (object) ID, and identity client ID as `agent_version`,
`agent_version_id`, `agent_guid`, `provisioning_status`,
`identity_principal_id`, and `identity_client_id`. A polling timeout leaves the
create acknowledged in the journal; rerunning the same operation may safely
retry discovery/readiness. The SDK does not expose a documented ARM resource
ID for the hosted version, so callers must not invent one.

### Opt-in image-based publishing

The generated project also includes a hosted `Dockerfile` and `.dockerignore`.
The default publisher and `scripts/azure/deploy.ps1` still use the existing
remote source build. Image publication is a separate, explicit path:

1. Use the publisher with `--archive <zip>` and
   `--container-context <new-directory-outside-project>`. The context contains
   only the staged contents of the source archive and these build assets; it
   rejects invalid archive paths. Never put credentials or private data in the
   context.
2. Build the context for `linux/amd64` with a unique tag in the authorized
   existing registry. The Dockerfile runs `python main.py` as a non-root user,
   provides a writable home, exposes port 8088, and sets
   `PYTHONNOUSERSITE=1`. It also sets
   `AGENTSERVER_STATE_ROOT=/home/hosted/.agentserver` because Foundry may
   override `HOME` with a platform path that is not writable by the image
   user. For a restricted network,
   `PYTHON_PACKAGE_INDEX` may select a credentialless HTTPS package mirror;
   never pass credentials in build arguments. Direct requirements are pinned,
   but the base image tag and transitive dependencies are not a reproducible
   source-to-image attestation.
3. Push only to the authorized registry. Record the push's immutable digest
   and independently query the registry's manifest metadata; stop if they
   differ. Use `<registry>/<repository>@sha256:<digest>` rather than a tag.
   The Foundry **project** managed identity needs existing pull access to the
   registry; the hosted version's runtime identity is separate. This publisher
   neither grants permissions nor pushes an image.
4. Record the currently served release version and pin the endpoint to that
   concrete version with one `FixedRatio` rule at 100%, preserving its other
   endpoint configuration. Re-read the route and coordinate all writers.
   Creating a version behind `@latest` can immediately change traffic.
   The preview `draft` flag is not a substitute: the service can create a
   normal release when draft creation is not enabled.
5. Invoke the generated publisher with `--publish`, `--image-reference` set
   to the digest reference and `--expected-route-version` set to the recorded
   numeric release version, in addition to the normal project, agent,
   operation ID, journal and runtime inputs. It checks the fixed route before
   and after `create_version` and while polling, but the reads and create are
   not an atomic transaction. A concurrent writer can still race them; a
   coordinated single-writer window is required. On an unsuccessful pre-create
   route check the journal is `not_submitted`, and the same operation can be
   retried after correction. A lost or ambiguous create remains `unknown` and
   must be reconciled, never replayed. The publisher rechecks and reports the
   fixed route after ambiguous creates; an unavailable or changed route is
   reported explicitly. Reconciliation also checks the route after version
   listing, even when no match is found or the list fails, and after candidate
   lookup.
   For the authorized permissioned-tool POC only, set
   `ORDER_RESOLUTION_HOSTED_TOOLS_ENABLED=true` in the publisher process after
   the required schema and privileges are verified. The publisher includes
   that flag in the hosted definition and publication identity; omission or
   `false` leaves it disabled. Enable the separately guarded API-side flags
   only in the scoped API update. Verify both sides and actual tool execution
   after rollout; publishing a version alone is not evidence of tool use.
   Image-container definitions omit Foundry-reserved
   `FOUNDRY_PROJECT_ENDPOINT`, `APPLICATIONINSIGHTS_CONNECTION_STRING`, and
   `APPLICATIONINSIGHTS_AUTH_MODE` values because the platform injects them.
   The publisher still validates and binds those values into the publication
   identity, hashing the connection string rather than recording it.
6. Resolve the exact returned version and verify its configured image, identity,
   existing required access, callback base ending in `/api/internal/hosted/v1`,
   and `active` state before candidate-specific testing or promotion. After an
   authorized route-only promotion, verify the new 100% route and unchanged
   endpoint settings. The journal's
   `observed_image_reference` is a version GET configuration observation, not
   a measurement of a running container. Recheck the old route before any
   authorized promotion. Restoring a fixed route alone is not a verified
   rollback; existing sessions remain bound to their original versions.

Binary rollback requires separate review and end-to-end compatibility evidence.
A synthetic test of the prior API at `a302e939` found that its action
authorization accepts an already persisted same-actor approval without the
POC-grant check, although it rejects a new self-decision. Before considering
rollback, quiesce writers and account for all sessions, queued effects, grants,
and POC case states. Zero rows incompatible with the old operation journal is
necessary but not sufficient; do not rewrite historical outcomes or replay
effects to make a rollback appear safe.

The image operation's identity also includes the local archive digest to
prevent accidental journal reuse, but the digest and producer metadata do
**not** prove the image was built from that archive or a particular commit.
Independent source/build and deployed-runtime provenance remain separate
requirements; existing failure-injection and release hard stops are unchanged.

Local evidence on the #62 parent `28b7da3`: 17 publisher tests, eight
generated-project tests and 67 hosted tests inside the image passed. The
source-mode publication identity matched the parent implementation and an
existing source journal was reused without another create. The pinned SDK
models also passed a mocked image create after rejecting an `@latest` route.
A separate review identified missing route rechecks after ambiguous creates
and inconclusive reconciliation; focused local tests cover the correction,
and the reviewer confirmed that finding resolved.
A network-isolated synthetic-app probe returned `200` from `/readiness` on port
8088, with prewarm and observability mocked. The first default-PyPI build
failed on a TLS handshake; a separate credentialless HTTPS mirror build passed.
The first non-root image failed construction because its home was missing; the
corrected image passed construction. The first `/healthz`-only probe timed out
because that endpoint returned `404`. An unmocked composition probe without
credentials logged token-prewarm and telemetry-initialization failures; it is
not live-authentication or telemetry evidence. No image was pushed or
published to Foundry by this work. The proposed credential-free CI steps run
publisher regressions and build the generated image with a mocked,
network-isolated composition check; integrated-head CI remains pending. Direct
image test discovery failed because the curated image excludes tests; all 67
passed when the generated tests were mounted read-only. YAML parsing first
failed because the isolated SDK environment lacked PyYAML; the existing
system parser then successfully parsed the workflow.

Live PR #62 evidence on candidate `3cfdbd9` published corrected immutable image
`sha256:278843a486038c230c78bd658bd1e1a9a59a8c3c40f05dcdbafbd9a27b07223c`
as active hosted version 11. The fixed route was promoted from version 10 to
version 11 only after image, identity, API app-role, active-state, and route
checks passed. ORS-001 and ORS-004 then completed through version-11 sessions.
The explicit ORS-006, ORS-007, and three ORS-008 policy failures terminated
with zero effects. This is development POC evidence, not production readiness
or source-to-image attestation.

The later POC rollout of source `3bddba6` used immutable API, web and hosted
images after [exact-head CI passed 8/8](https://github.com/ppenumatsa1/agent-blueprints/actions/runs/46034973494).
Hosted version 12 was fixed at 100%; the app update preserved protected
configuration, identities and secrets. In the new synthetic ORS-001 trace,
five hosted POST callbacks to the API had origin-only dependency URLs and no
case ID. Parent links joined the API, Foundry, hosted agent and API callback;
the aggregate did not establish database spans. ORS-001 completed and
ORS-006/007/008 had expected policy failures with no effects. ORS-004's
nonterminal replay boundary was not observed. The live baggage marker was
not found, but arrival at the hosted instrumentation is unverified; live
exception exposure and authenticated UI behavior are unverified. Browser
approval was denied. These are historical results, not the current route.

Version 13 was promoted but its callback base omitted `/api/internal/hosted/v1`
and returned 404. Version 14 reused the same image with the corrected base,
retained the hosted identity, and was promoted to 100%. A fresh ORS-001
completed with one claim, effect and terminal event. Application Insights
showed API -> Foundry -> hosted -> MAF parentage and five sanitized callback
dependencies, but 90 other hosted HTTP dependency URLs contained query
strings. Local controls pass targeted Azure Core, HTTPX transport-failure,
and logging probes. Hosted tests passed 97, publisher tests passed 19, and the
isolated repository suite ran 116 with two optional skips. A separate local
probe still exported synthetic baggage through AgentServer logs and native
spans. Candidate `b295634a049df2b410e24ef5e0cf8c36d96aa6cc` passed 8/8 in
[run 46309589933](https://github.com/ppenumatsa1/agent-blueprints/actions/runs/46309589933)
and was deployed as hosted version 15 at 100%. Synthetic ORS-001 completed
with one claim, effect and terminal event. Checked query-bearing dependency
URLs fell from 90 to zero and HTTPX request messages from five to zero, while
dependency counts remained 119 in each trace. Fourteen log messages per trace
still matched a query-bearing URL pattern. Five v15 Foundry HTTP dependencies
reported 404 failures. A read-only non-tab comparison of
these older v14 and v15 traces found five dependencies in each that shared a
parent with storage-warning logs and were within one second of them. All
five were marked successful in v14 and failed in v15. Neither one-to-one
correspondence nor operational meaning was established. Workflow, HTTP,
request, and database links were observed, but each trace had one HTTP
request whose parent was not observed. Metric buckets
existed in both windows but were not trace-bound, so metric preservation
remains unverified. POC Foundry portal access was denied; its visibility,
full and resumed correlation, noise reduction, and hosted baggage remain
unverified. Do not access the user's Foundry portal tabs or infer portal visibility from
Application Insights. The user deferred the existing
SDK privacy [issue #66](https://github.com/ppenumatsa1/agent-blueprints/issues/66)
for the synthetic-only development POC. Keep it unresolved, not passed,
and use that issue for follow-up. Critical and security-critical checks
still apply.
Keep self-approval disabled and the plan **Approved / Not Validated**. The nine
unresolved policy findings are tracked in
[issue #65](https://github.com/ppenumatsa1/agent-blueprints/issues/65).

### PR #62 post-rollout ORS-001 telemetry

The fresh ORS-001 trace after the web rollout linked API → Foundry →
hosted agent → MAF; one API request had an unmatched upstream parent.
Five of 119 dependencies failed with `404`. The checked dependency URL
fields had zero query, UUID, or callback-path markers; the v14 baseline
had 90 query markers. No failed request or exception rows were observed,
but 14 logs still matched a query-bearing URL pattern.

Trace-readability hardening (verified locally against
`azure-monitor-opentelemetry-exporter==1.0.0b59`, pending live re-verification):
- API server spans record `http.route` and rename the span to
  `f"{method} {route_path}"` only when FastAPI matches a route template
  (preserving `"http.request"` for unmatched paths and logs/metrics); the
  Azure Monitor exporter populates both `RequestData.name` and
  `envelope.tags["ai.operation.name"]` from this route template.
- Hosted HTTPX callback spans retain strictly origin-only `http.url`/`url.full`
  (`https://<host>/`), while `OriginOnlyHttpSpanProcessor` attaches allowlisted
  `http.route` and `blueprint.callback.operation` attributes (`hosted.bindings.start`,
  `hosted.finish`, `hosted.events.append`, etc.). Because the Azure Monitor
  exporter strips standard `http.*` attributes from `RemoteDependencyData.properties`
  and derives `RemoteDependencyData.name` from the origin-only path,
  `blueprint.callback.operation` is the authoritative privacy-safe callback
  label in Application Insights custom dimensions (surfaced by
  `profiles/order-resolution/verification/queries/workflow-transaction.kql`).

These observations are limited to the collected rows and checked fields.
Privacy across all fields, metric preservation, full parentage, and Foundry
portal visibility remain unverified. Continue investigating these gaps via
authorized non-tab sources independently of browser checks.

### PR #62 v15 synthetic scenario evidence

These v15 scenario outcomes are separate from fresh telemetry and
authenticated UI verification.

| Scenario | Outcome | Claims | Effects | Decisions | Terminal events |
| --- | --- | ---: | ---: | ---: | ---: |
| ORS-001 | Completed with an authoritative USD $7.90 partial-refund proposal | 1 | 1 | 0 | 1 |
| ORS-004 | Unverified: the first response was already terminal, so the required pre-completion replay was not observed and no replay was attempted | — | — | — | — |
| ORS-006 | Expected missing-policy failure | 0 | 0 | 0 | 1 |
| ORS-007 | Expected conflicting-policy failure | 0 | 0 | 0 | 1 |
| ORS-008 (all three invalid variants) | Expected explicit failure in each variant | 0 each | 0 each | 0 each | 1 each |

The existing runner has no supported control to hold ORS-004 at a
pre-completion boundary. Next: determine a safe, observable replay window
before repeating the check.

### PR #62 Workflow Studio web rollout

The development POC web image was built from exact source
`fd99bc78d0a8c1ac8c63bd555caebbf66cb3e1ec`, which passed all eight jobs in
[CI run 46317965048](https://github.com/ppenumatsa1/agent-blueprints/actions/runs/46317965048).
ACR build run `ch13` reported a push digest matching the registry manifest:
`sha256:7780603fcea3f08099b612fee459a2079673b01bfbf7a33b5ff730906da0926d`.
Web revision `aborsfoundpv2n45-web--pr62-fd99bc7` is ready and receives 100%
of traffic through the latest-revision target. Protected settings, identities,
and secrets were unchanged for both apps; API revision
`aborsfoundpv2n45-api--pr62-b295634-v15` and hosted agent v15 did not change.

The new web revision passed isolated signed-out Playwright smoke (1/1), and
unauthenticated `GET /api/cases` returned `401`. Authenticated UI and
distinct-reviewer checks remain unverified. The
[v15 synthetic scenario evidence](#pr-62-v15-synthetic-scenario-evidence)
is separate from browser evidence. Next: verify authenticated UI and
distinct-reviewer behavior using authorized, isolated sessions. PR #62
remains draft and the plan **Approved / Not Validated**.

## Compatibility matrix

| Capability | Result | Evidence / limitation |
| --- | --- | --- |
| Native MAF request-aware workflow hosting | Verified locally | `ResponsesHostServer(workflow=..., parse_response=...)` signature and mocked protocol tests |
| Standard hosted checkpoint provider | Verified locally | Public `CheckpointStoreProvider(allowed_checkpoint_types=...)`; no custom provider or local file storage in hosted composition |
| Responses protocol `2.0.0` manifest | Verified locally | Deterministic publisher contract and SDK model construction test |
| Structured native approval resume | Verified locally | Generated package tests validate platform-managed session scope, decision recording, business completion without a local checkpoint ID, and exact conversation/channel binding |
| Authenticated API-to-Responses bridge | Verified in exact A/C local composition | Explicit factory creates/reconciles the conversation, prebinds authenticated owner/reviewer authority before dispatch, omits caller-supplied `agent_session_id`, and uses only `/conversations` plus `/responses`; C `2a04d5be3013e782a7c1222b2a16a7047cbb15cd` proves normal API startup, terminal exact-intent replay with no new Responses dispatch, and conflict/unauthorized refusal |
| Conversation-to-session routing | Official contract and public SDK guard verified locally | Microsoft Learn documents that a Responses conversation automatically reuses one stable `agent_session_id`; the pinned public `FoundryRequestScope` test rejects a conflicting request session |
| Application-owned hosted business seam | Verified locally against corrected C integration | Exact C revision `2a04d5be3013e782a7c1222b2a16a7047cbb15cd` keeps PostgreSQL state application-owned, prebinds human authority from authenticated API commands, and treats hosted platform identity only as workload correlation |
| Protected API business port | Verified locally | Exact C revision `2a04d5be3013e782a7c1222b2a16a7047cbb15cd` passed verification-only binding plus read/prepare/decision/effect/finish over loopback HTTP and PostgreSQL 17, including identical terminal replay, conflicting intent, and unauthorized actor negatives |
| Managed-identity token acquisition | Verified locally | Mock credentials verify `https://ai.azure.com/.default`, the dedicated internal API `api://.../.default` scope, and Authorization headers |
| Source-code publishing API | Verified locally | Public signature/model test and no-retry mocked publish test |
| Digest-pinned image publishing | Verified locally; Azure unverified | Public SDK model and guarded mock create; image/configuration GET is not runtime or source provenance |
| Hosted version identity query | SDK surface verified; live identity unverified | Public `get_version` returns `AgentVersionDetails.instance_identity.principal_id/client_id`, `id`, `agent_guid`, and provisioning status |
| Exact dependency compatibility | Verified locally | Pinned environment imports and SDK-drift assertions |
| Hosted per-user/session checkpoint isolation | Documented, not live verified | Platform behavior is relied on only after application mapping; no Azure deployment was performed |
| Live MI/RBAC access and secret delivery | Unverified | Requires authorized deployed identities and least-privilege role validation |
| Live pause, restart and cross-instance resume | Unverified | Requires a deployed hosted agent and controlled recovery test |
| Lost Responses/conversation create negative proof | Unsupported/unverified | No documented idempotency key or bounded negative read-after-write guarantee; remain `unknown` |
| Restart/concurrent pending client claim | Verified locally | Existing pending claims are not resent; only the atomic original claimant may complete the one in-flight POST |
| Malformed successful create acknowledgment | Verified locally | Malformed 2xx JSON becomes `unknown` without response-body evidence and cannot be replayed |
| Publication target/configuration identity | Verified locally | Digest covers project endpoint/ID, agent, archive, runtime, entry point, protocol, model and hosted configuration; conflicting reuse fails |
| Model response quality and catalog availability | Unverified | Model name is injected; no model was deployed or invoked |
| Telemetry export and hosted trace correlation | Remediation implemented locally; live gate failed/unverified | Version 4 proved Entra-authenticated export, W3C trace continuity, native/business spans and zero raw-content rows, but the pinned platform emitted no hosted root. The supported create-span hook bridge and verifier are locally tested; immutable redeployment and live proof remain required. |

## Local validation evidence

- 53 generated hosted-runtime tests passed, including the supported hook
  lifecycle, remote-parent and child graph, concurrent request isolation,
  privacy allowlist, error status, and end-before-flush behavior, plus absent and mismatched
  pre-established owner/reviewer binding refusal, platform-session conflict
  rejection, API-workload/human identity separation, and API bridge
  conversation/prebind/dispatch ordering. The added bridge regression proves an
  acknowledged identical terminal resume performs one Responses POST while a
  conflicting payload is refused without redispatch.
- 16 publisher/generator tests passed, including restart/concurrent publish
  exclusion and complete publication identity conflicts.
- Generated Ruff check and format check passed across 93 Python files.
- 39 focused generated backend tests passed on PostgreSQL 17.
- ORS-001 through ORS-009 passed without skips on PostgreSQL 17.
- The repository contract suite passed 68 tests with the two documented
  adapter-selection skips.
- Exact Workstream C revision
  `2a04d5be3013e782a7c1222b2a16a7047cbb15cd` passed the composed PostgreSQL 17
  protected-API and native `/conversations` plus `/responses` wire proof in
  6.204 seconds against freshly generated Agent A output. Normal `create_app`
  constructed the backend-native `ResponsesWorkflowHost`; the proof used A's
  exact `OperationClaim(record, acquired)` types, omitted `agent_session_id`,
  repeated acknowledged creates with zero replay, returned an identical
  terminal command through the bridge with no additional Responses dispatch,
  refused conflicting intent and an unauthorized actor, recorded one
  decision/action, and left both business checkpoint fields null.
- Draft PR #48 at that C revision passed all six CI jobs in run
  `45084615221`; its generated backend suite reports 159 passing tests.
- Two independently built source archives matched SHA-256
  `3becbb28da4eae014a47d20fe5d8f93d7b56c2f93d9558f0afdf2218868d44ca`
  and contained 56 files.
- A generated backend image built from its normal backend-only context using
  the configured Python package proxy. An in-container import resolved
  `order_resolution_hosted.bridge`, `order_resolution_hosted.client`, and
  `order_resolution_hosted.credentials` from `/app/order_resolution_hosted`,
  verifying that the complete API-side import graph is present without a
  sibling source path or hosted SDK dependency.
- The packaging-blocker correction passes 17 focused generator/infrastructure
  contracts, 164 independently generated PostgreSQL 17 tests, and the normal
  generated backend image build/import/composition smoke. The failed cloud
  revision is not counted as repaired until exact-head CI and a separately
  authorized immutable deployment pass.
- Normal API startup with C's concrete backend-native `WorkflowHost`
  composition is locally verified at the exact C revision above. This does not
  verify a deployed Foundry host, managed identity, RBAC, network, or live
  checkpoint behavior.

## Pinned SDKs

The hosted source pins:

- `agent-framework-core==1.26.0`
- `agent-framework-foundry==1.16.2`
- `agent-framework-foundry-hosting==1.0.0b261112`
- `azure-ai-agentserver-core==2.3.1b1`
- `azure-ai-agentserver-responses==2.4.0`
- `azure-ai-projects==2.11.0`
- `azure-identity==1.27.0`

The hosted package is prerelease and installation requires prerelease
resolution. Tests fail on missing versions or public method drift rather than
using private SDK patches. In particular, the reference implementation's
private `_platform_headers` mutation is rejected.

## Official sources

- [Host a Microsoft Agent Framework workflow in Foundry](https://learn.microsoft.com/en-us/agent-framework/hosting/foundry-hosted-agent)
- [Deploy a hosted agent from source code](https://learn.microsoft.com/en-us/azure/ai-foundry/agents/how-to/deploy-hosted-agent-code?view=foundry)
- [Foundry hosted agents concepts](https://learn.microsoft.com/en-us/azure/ai-foundry/agents/concepts/hosted-agents?view=foundry)
- [Foundry agent runtime components](https://learn.microsoft.com/en-us/azure/ai-foundry/agents/concepts/runtime-components?view=foundry)
- [Manage hosted agent sessions](https://learn.microsoft.com/en-us/azure/foundry/agents/how-to/manage-hosted-sessions)
- [Azure AI Projects Python API reference](https://learn.microsoft.com/en-us/python/api/azure-ai-projects/azure.ai.projects.aiprojectclient?view=azure-python)
- [Azure Identity `DefaultAzureCredential`](https://learn.microsoft.com/en-us/python/api/azure-identity/azure.identity.defaultazurecredential?view=azure-python)
- [Foundry agent networking options](https://learn.microsoft.com/azure/foundry/agents/concepts/networking-options)

The requested `ppenumatsa1/maf-monorepo` reference commit
`45430753c5f3e75716ea3822d2b52fbb4f1c34` was unavailable. The inspected local
main and this repository's prior link use
`45430753c5f3e75716ea3822d2b2b52fbb4f1c34`; this report treats the requested
SHA as a transposition and reuses only public composition/wire patterns.
