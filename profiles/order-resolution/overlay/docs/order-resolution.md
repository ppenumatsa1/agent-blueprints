# Order Resolution profile

This generated application owns an explicit Order Resolution implementation on
the copied MAF workflow blueprint. It has no import, mount, symlink, or runtime
read back to the blueprint repository.

## Permissioned read-tool increment

**Historical local implementation checkpoint, not a current deployment
selection or live acceptance result.** The opt-in hosted path uses an
authenticated-start human grant, immutable platform-context
claim, independent workload authentication and durable server receipts. A
generated backend run covered 541 tests with two explicit skips; the skipped
hosted-source loopback test passed separately. All 148 hosted SDK tests passed
locally and in an offline non-root image. Scripted models and fixture
identities are not live Foundry or Entra evidence. See the repository's
change history for exact boundaries and remaining release checks.

### Scope and actor policy

Studio accepts an optional Order summary or Payment summary intent. The API
validates the two values and leaves deterministic resolution and approval
unchanged. In the opt-in local graph, the selection supplies bounded model
input; no selection skips model and tool calls. The selection grants no access.
Hosted execution is connected behind explicit opt-ins; the default remains
disabled and delegated MCP remains default-deny without a verified resolver.

The bounded model stage may request only `get_order_summary` and
`get_payment_summary`. These are read-only synthetic-data tools; no refunds,
replacement writes, threshold changes, arbitrary remote tools, new gateway,
database server, deployment unit or generic policy service are in scope.
Demo aliases below are not real account identifiers.

| Actor | Admission | Order summary | Payment summary |
| --- | --- | --- | --- |
| Alice | `Workflow.User` + `Order.Support` | Allow | Deny |
| Bob | `Workflow.User` + `Order.Supervisor` | Allow | Allow |
| Charlie | `Workflow.User`, no tool role | Deny | Deny |
| Dana | Disabled, no roles | No fresh sign-in | No fresh sign-in |

Tool roles do not grant approval. Existing scopes, case access and per-case
approval policy still apply. Strict/default cases require their assigned
reviewer, separately from these four actors; do not switch approval mode or
enable protected self-decision for the demo. Admission and a tool denial are
different checks: Charlie must be admitted before a denial is demonstrated.

The intended policy is a single safely loaded, immutable, versioned YAML
snapshot with default deny: support and supervisor may read orders, only
supervisor may read payments. Reject duplicate keys, unknown fields, tools,
roles and unsupported versions; unknown roles/tools and empty grants confer
no permission. Orchestrator and server must validate the same version and
digest; mismatches fail closed. Policy never substitutes for authentication,
scope, tenant, case or resource checks, and changes require controlled restart.

### Architecture and trust boundaries

```mermaid
flowchart LR
  UI[Existing Studio] --> API[Authenticated API and case access]
  API --> WF[Native MAF workflow]
  WF --> MODEL[Bounded model stage]
  MODEL --> MW[Native function middleware]
  POLICY[Versioned policy snapshot] --> MW
  MW -->|allowed only| MCP[FastMCP in existing API]
  POLICY --> MCP
  MCP --> AUTH[Independent principal and resource checks]
  AUTH --> DB[(Existing PostgreSQL)]
  MW --> EVENTS[Durable typed events]
  MCP --> EVENTS
  EVENTS --> UI
```

Insert information gathering after triage and before deterministic policy,
without introducing a second agent loop. Native MAF middleware must intercept
every model-requested tool invocation before dispatch, including relevant
streaming, retry and resume paths. A provider-managed remote tool must never
execute around the interceptor; if native registered MCP functions cannot
prove that property, a thin native registered function may delegate to the
authenticated MCP client under the same middleware. If neither path proves it,
stop rather than bypass it. Start sequentially, with at most two executions
and three model responses per turn, bounded inputs/results and transport and
overall deadlines; revisit limits only with measured latency.

Model text, arguments, tool results and transport metadata are untrusted. The
model cannot select identities, roles, credentials, tenant, policy, endpoint or
SQL. Local calls require a validated human principal using a same-audience
credential or server-owned authenticated boundary. Hosted calls authenticate
the workload separately and resolve the verified **start** human from an
active tenant/case/conversation/channel/run binding, checking caller, purpose,
freshness and expiry for every invocation. A workload token, case identifier,
client role list or reviewer/resume identity is not human authority. Never
forward a bearer token across audiences; independently prove audience and
binding isolation for concurrent requests. Fail closed if these cannot be
established. Roles can remain stale for token and binding lifetimes: require a
fresh sign-in and binding in live tests, not a claim of instant revocation.

The server independently rechecks policy and resource access. Reads are scoped
to a validated tenant and case-to-order association, not a model-selected
order. Order summaries exclude payment and payment-derived fields. Use
synthetic customers, orders and payments with composite tenant constraints,
integer minor units and currency, and fake references only; no card data.
Use ordered migrations and explicit idempotent seeding, never startup writes
or a reset of case, approval or audit history.

An actual no-call or refusal is distinct from a denial. Denial returns a safe
typed outcome and dispatches no MCP tool request. A model or transport timeout,
malformed result or server denial is explicit and bounded, never fabricated
success or a fixture fallback. Only a verified server result can support a
summary. Continue the existing workflow after these outcomes only when its
original validated inputs independently suffice; otherwise report incomplete
or failed through the existing lifecycle. Model text and newly read payment
data must not drive existing approval, refund, recovery or effect rules.
Preserve legacy checkpoint semantics; prove compatibility or route/drain before
enabling the changed graph. Do not redispatch on approval resume merely to
reconstruct evidence.

### Evidence and acceptance

The existing durable event stream and timeline should display server-backed,
correlated requested, authorization and execution outcomes, as well as no-call,
failure and refusal where applicable. Preserve typed event versions, ordering,
deduplication and replay. Safe reason codes and policy digest may be shown;
do not expose prompts, credentials, private identities, roles or payment
values in telemetry. No model claim or uncorrelated missing log is proof of
execution or zero dispatch.

| Acceptance | Measurable evidence required; current status unverified |
| --- | --- |
| Tool path | Controlled actual function requests exercise native middleware and real MCP/PostgreSQL. Alice order and Bob order/payment succeed; Alice payment and Charlie both deny with zero downstream tool dispatch and protected reads. |
| Isolation | Forged roles/arguments, wrong tenant, unrelated order, expired or swapped bindings and simultaneous Alice/Bob calls cannot leak or borrow authority. Direct unauthenticated and workload-only MCP calls deny. |
| Failure handling | Missing/mismatched policy, invalid YAML, empty grant, no-call, refusal, timeouts, malformed results, bounded retries and duplicate calls have explicit outcomes; no synthetic fallback. A missing model call is inconclusive, not a denial pass. |
| Existing behavior | Golden deterministic results, strict/legacy approvals, checkpoints, recovery, replay and single idempotent effects pass without using model output to change rules. |
| Observability | Actual call ID, policy decision and correlated server execution support durable ordered replay and compatible clients; denial is distinguished from failure and no-call. |
| Generation | Independently generate and build default and profile projects without checkout imports; verify pinned dependencies, ordered migrations, policy/prompt asset digest and documentation links in generated and hosted artifacts. Default behavior must remain unchanged. |
| Identity | Test plan/apply, collisions, explicit adoption, pagination, lost acknowledgments, redaction, role preservation and cleanup ownership; a second unchanged apply has zero writes or password resets. Live read-back and fresh sign-in are separate evidence. |
| Live demo | Within applicable scoped authorization, capture actual model requests and correlated allow/deny and server observations for Alice and Bob; verify Charlie's admission/denial and Dana's fresh sign-in failure. Repeat an allow and denial with predeclared scoring; record exact revision, environment and sanitized correlation. |

The earlier four-case disposable proof covered Bob payment allow, Alice payment
deny, concurrent Alice/Bob isolation, and a forged Bob claim. It used fixture
model responses, identities and policy with real loopback MCP transport and
PostgreSQL, not live inference or Entra. It does not verify the integrated
candidate. At PR #62 baseline `8166f213`, readiness CI succeeded and Dependency
Review initially returned HTTP 403, failing the security gate. The unchanged
security gate passed on attempt 3 after the owner updated the correct
repository's settings. Neither result applies to this candidate; exact-head CI
and security checks have not run for this work.

**Partial local integration evidence, not a final-candidate attestation:**

- Generated default backend: 189 tests passed with 22 psycopg
  `ResourceWarning`s. Generated profile backend: 473 passed with one explicit
  real-provider skip and 119 psycopg `ResourceWarning`s. Their cause remains
  unverified.
- Generated profile canonical Order Resolution contract/adapter suite passed
  9 tests against disposable PostgreSQL with no skips. This is deterministic
  local scenario evidence, not live model or hosted-tool evidence.
- Hosted tests: 142 passed. Generated frontend tests passed serially: 191
  default and 221 profile; builds and CSP checks passed. An initial concurrent
  frontend run failed/timed out, was fixed and rerun.
- An earlier Chromium history v3-version assertion failed and was fixed.
  Latest isolated fixture history (8 tests) and studio (1 test) each passed
  for both generated default and profile. Separate isolated origin-security
  browser tests (3) and profile signed-out browser test (1) passed.
- Generated default Compose smoke passed migration, synthetic seed, health
  `204`, unauthenticated `401`, CSP and non-root checks, with teardown.
- **Offline hosted image build failed:** the approved package proxy did not
  expose locked `httpcore2` `2.17.0`; a separate official-index build failed
  the TLS handshake to `files.pythonhosted.org` inside Docker. Startup was not
  run for either failed build.
- **Owner-approved downgrade:** a generated hosted image built without cache
  through the approved proxy using `httpx2`/`httpcore2` `2.16.2` and three
  additional proxy-available transitive versions. TLS, hashes, the approved
  core wheel and `certifi` `2026.10.23` remained intact. `pip check`, non-root
  offline mock-server construction and 142 hosted SDK tests passed; the tests
  used a writable temporary working directory. A focused OSV query found no
  matches for the five changed versions. The worktree remains uncommitted;
  exact-head and live-hosted checks have not been performed.
- **Stock offline profile build:** the unchanged Dockerfile and stock base built
  through the approved proxy with a portable downgraded lock. Both isolated
  synthetic decisions and `pip check` passed; the generated script suite ran
  66 tests with one PowerShell-unavailable skip. Public inherited-pip
  advisories require assessment and are not an established security pass.
- **Separate alternate local proof:** a private Dockerfile using a host-downloaded,
  `--require-hashes` verified Python 3.13 wheelhouse built with
  `docker build --network none`. Its container passed non-root Responses-server
  startup under `--network none`, with an expected offline telemetry-export
  retry warning. This is not a successful build of the unchanged repository
  Dockerfile; exact-head image verification remains unverified. No cloud
  requests occurred.
- **Local working-tree secret scan:** a clean snapshot of tracked and untracked
  candidate source, excluding the pre-existing unrelated
  `.hosted-validation-check` directory, plus a freshly generated profile, had
  zero findings with CI-pinned Gitleaks 8.30.1 and official configuration,
  verified checksums, redaction and ignore bypass. An initial tar snapshot
  command had invalid option order and was discarded; the corrected snapshot
  used pipefail and excluded that directory. This is not the exact-head GitHub
  security gate, Dependency Review, a final-candidate attestation, or evidence
  about live resources.
- **Bounded toolbox experiment:** on Python 3.12.3 with MAF Core 1.26.0,
  Foundry 1.16.2, Foundry Hosting 1.0.0b261112, AgentServer Responses 2.4.0
  and MCP 2.3.0, controlled model and identity fixtures and a loopback MCP
  server exercised actual public FoundryToolbox construction/discovery and
  native MAF middleware. An allowed zero-argument call produced one MCP
  dispatch and one terminal execution; denial produced zero of each; the
  current nested profile request was rejected before dispatch, also zero of
  each. This did not exercise the Foundry service, delegated or workload
  authentication, or API-side run binding. It indicates that an adapter may
  be feasible, not that an architecture or solution is authorized. Hosted
  authority and model-input blockers remain.
- Real HTTP MCP and disposable PostgreSQL passed with fixture identities; this
  is not evidence of hosted authority, a live model, or Entra sign-in.

These are observed local runs, not proof for a final source snapshot or all
paths. Record their exact candidate and commands when assembling evidence; rerun
affected checks after changes, and classify checks as passed, failed, blocked
or unverified without relabeling failures or skips. Exact-head readiness evidence
has not been produced because this worktree is uncommitted.

### Identity provisioning and generated ownership

Identity provisioning is explicit, disabled by default and separate from
runtime. Extend the existing manifest-driven Graph reconciler and canonical
role bootstrap, not a second provisioning stack. The checked-in manifest holds
aliases, enabled state and desired app roles only; private operator inputs
identify the target. Default to read-only planning; validate target and
collision-safe prefix before an apply covered by scoped authorization.
Preserve stable role IDs, unrelated roles, scopes, redirects and assignments.
Read paginated state; adopt only with explicit expected object identity and
operator intent. Journal intended and observed writes privately, reconcile
ambiguous outcomes before retrying, and make repeated apply a no-op. Handle
first-use credentials securely, require password change, keep Dana disabled
and respect MFA and Conditional Access. Runtime receives no Graph provisioning
permissions.
For explicitly authorized automated demo creation,
`demo --apply --discard-generated-passwords` generates a unique random initial
password per new account without displaying or journaling it. An administrator
must reset each new active account's password through an approved channel
before its first sign-in; a new account without registered methods cannot be
assumed eligible for self-service reset. This does not register MFA, change
authentication policy, or issue a Temporary Access Pass.
Choose `--generic-names` instead of `--prefix` to use the reusable Alice, Bob,
Charlie and Dana accounts on the verified domain. This profile's app-role
matrix remains specific to its API; other applications need their own
authorization and assignment process. Existing accounts still require explicit
object-ID adoption. Generic-mode cleanup retains the accounts and only removes
owned assignments for this API, so other projects are not disrupted.
For explicitly authorized removal of previously journal-owned prefixed users,
`scripts/identity/delete_owned_demo_users.py` plans by default. It requires a
private source and deletion journal, explicit selected aliases, isolated
development and personal single-writer confirmations, and a separate `--apply`
to soft-delete. `--reconcile` verifies pending deletions by exact owned object
ID and deleted timestamp without repeating them. It does not hard-delete or
delete generic-mode accounts. Complete hidden memberships, PIM eligibility and
future assignments are not established by its inventory; Graph state can also
change between reads. Never replay a pending operation.
Cleanup is an explicit dry-run-first operation limited to owned receipts and
accounts; never automatically delete or disable an adopted real account.
Assignment read-back does not prove sign-in.

Profile-owned source should contain policy, prompt, stage, MCP/data boundary,
synthetic migrations and seeds, identity manifest/reconciler extensions, tests
and documentation. Generation must copy required assets into independently
buildable backend and hosted images, without reading the source checkout or
introducing a shared runtime dependency. These assets are independently
packaged; successful generation does not prove live authorization or deployment.

**Historical next actions for this tool increment:** verify exact-head
CI/security and immutable image provenance, complete scoped synthetic
role/account setup and reviewer readiness, then follow the existing-resource
rollout procedure and record live model, policy, receipt, approval and
telemetry evidence separately. The bounded order/payment intent is request
metadata, not a permission grant.
AgentServer persists forwarded headers; never place bearer tokens or
capabilities there. A committed receipt can be reconciled after grant expiry
within the bounded window, but no new read or model call is authorized by
expired authority.

## Reading dependency telemetry

Use the full Foundry trajectory and Application Insights transaction for
parent/link and failure diagnosis. For a compact Application Insights review,
scope `dependencies` to the matched runs and summarize by `name`, `resultCode`
and `success`, showing call count and maximum duration per group. Keep the
unsummarized rows available for drill-down; the compact view does not remove
spans or turn a 404 into success. State and task 404s can look identical for
optional and required reads. Interpret them alongside the caller stage and
authoritative workflow outcome, not the route alone.

## Runtime selection

Compose selects
`app.order_resolution.application:build_application` by default. The profile
retains the copied FastAPI authentication and authorization boundary, React
client, PostgreSQL business store, local MAF checkpoint host, and canonical
backend and frontend lock files.

## Planned approval modes

**Historical implementation checkpoint; this section is not live deployment
evidence.** The isolated synthetic MVP has server-selected
`assigned_reviewer` (default) and `app_users` (opt-in) policies. `app_users`
requires server-verified `Workflow.User` admission and all three delegated
scopes: `workflow.read`, `workflow.write` and `workflow.approve`. An admitted
user may submit and decide shared cases, including their own; tenant
membership or login alone is insufficient. Shared mode needs no separate
reviewer, `Workflow.Approver` assignment or legacy operator database grant.

Persist mode and policy version with each case and proposal at submission.
Existing strict and legacy cases keep their original policy even if the
deployment default changes; missing, unknown or inconsistent new-policy
bindings fail closed, while unbound legacy cases retain strict interpretation.
The proposed reviewer field is nullable only for shared cases. Decisions
remain bound to the authenticated human, tenant, proposal version, handle,
channel and expiry. The UI must use server capability and per-case decision
eligibility, not a caller-supplied mode. Keep
`ORDER_RESOLUTION_POC_SELF_DECISION` disabled; reject conflicting settings.
For a selected update or rollback, assess compatibility with affected shared
cases, API/hosted sessions, and queued effects. Quiesce or drain only when
needed and authorized.

Historical next action: integrate the candidate and verify focused
authorization, persistence, callback, replay and effect tests, full local
checks, exact-head CI and security evidence, then separately record live
synthetic outcomes. The tests described below covered strict behavior and did
not establish the new mode at that checkpoint.

## Request shape

Submit an `order` object and exactly one `policy_evidence` item. The synthetic
profile accepts `late_delivery` with an integer `delay_days` greater than 3, or
`damaged_item`. Amounts are decimal USD strings. Evidence must name the
applicable `POLICY-LATE@1` or `POLICY-DAMAGED@1` policy and explicitly mark
`current`, `applicable`, and `digest_valid` as `true`.

The application calculates and persists a versioned proposal before workflow
execution. Low-risk late-delivery refunds complete through the native MAF
workflow without a human pause. High-value refunds and replacement shipments
create a native approval request and use the existing authenticated,
server-authorized decision endpoint.

For a pending request, the case response includes its decision handle and the
selected host channel (`api` locally or `foundry-responses` for hosted mode).
The UI returns both with the proposal binding; the service still validates
the reviewer, proposal, handle and channel. Existing pending cases whose
stored channel differs from the currently selected host fail closed.

Missing, conflicting, or invalid policy evidence creates a persisted terminal
failed case with its explicit failure code. It creates no proposal, native
pause/checkpoint, decision, action claim, or effect. Other malformed or
unsupported request data remains an HTTP validation failure.

The action targets a synthetic PostgreSQL destination and records the verified
resolution projection in `order_resolution_actions`. Its effect key binds the
case, proposal version, action, and destination; conflicting reuse fails
closed. One bounded deadline is shared by authoritative observation and send.
A timeout or process exit after send is an unknown outcome, so recovery
observes the destination before retrying. This proves only the generated
synthetic adapter and is not evidence for a real refund or shipment service.

Local regression coverage exercises a lost hosted acknowledgment across a
new PostgreSQL store, a concurrent first-use journal claim, legacy-unbound
hosted and local approvals, and local crash/resume recovery. A stored
self-approval is also rejected at the effect boundary. These tests use
synthetic identities and a disposable database; they do not prove downstream
transport or cloud isolation.

For a new hosted decision, the client can retry the pinned server's exact
`conversation_locked` / `in_progress` admission rejection within the original
active journal claim and a bounded deadline. The server rejects that request
before the handler runs. Completed locks, other errors, lost acknowledgments,
and operations already recorded as rejected are not replayed. A rejected
operation whose specific upstream response was not retained has no automatic
recovery; reconcile it and use an authorized resolution rather than resetting
the journal or bypassing it with a replacement.

## Optional generic development reviewer

The existing strict-mode POC requires distinct requester and reviewer
identities. This reviewer setup is not needed for the planned shared-mode
milestone. Leave `ORDER_RESOLUTION_POC_SELF_DECISION` disabled on both
workloads. The generic
reviewer may be reused across isolated nonproduction projects, but this
profile's setup adds only the existing Order Resolution API
`Workflow.Approver` app role. It neither creates an app registration nor
changes other projects' assignments. A member can still have tenant-default,
group-derived, or previously granted permissions elsewhere; review those
separately rather than treating this assignment as a tenant-wide sandbox.
For the personal, single-operator exception below, use one dedicated test
reviewer for this POC. The owner may operate both accounts, but the requester
and reviewer must be separate Entra accounts, with self-decision disabled;
this is not independent human oversight. The requester may be an enabled
guest in the target tenant for this exception; the reviewer must still be an
enabled cloud-only member. Existing API authentication and authorization
requirements apply to both.

The disabled-by-default `scripts/identity/reviewer.json` is the desired-state
specification. `scripts/identity/reconcile_reviewer.py` uses Python's standard
library and the existing signed-in Azure CLI to reconcile it with Microsoft
Graph in Azure public cloud; it is not an ARM deployment or a full Terraform
provider. A signed-in user is required; application-only credentials and
sovereign clouds are not supported. Existing ARM
Bicep cannot create Entra users, and the Graph Bicep user type is
[existing-only](https://learn.microsoft.com/graph/templates/bicep/reference/users?view=graph-bicep-1.0).
The Graph extension supports app-role assignments, but adding it solely for
that step would still require a separate user-creation path and would not
provide an end-to-end preview. Graph Bicep resources do not support
[what-if](https://learn.microsoft.com/graph/templates/bicep/limitations#unsupported-deployment-features).
The preview [Graph Terraform provider](https://registry.terraform.io/providers/microsoft/msgraph/latest/docs/resources/resource)
accepts the user password in an ordinary request body, while Terraform
[stores ordinary sensitive values in state](https://developer.hashicorp.com/terraform/language/manage-sensitive-data).
It is therefore not used for initial password creation.

Run this credential-free conditional preview from the generated project:

```sh
python3 scripts/identity/reconcile_reviewer.py --enable
```

It does not contact Graph or show actual tenant drift. All connected inspection
and apply operations require an operator authorized for the selected
operations. Supply the tenant ID, existing API application **client ID**,
requester's Entra **object ID**, and a generic reviewer UPN such as
`reviewer@<tenant>.onmicrosoft.com` at runtime; do not put those values in
this public repository. The UPN must belong to a verified managed domain.
The tool checks the selected tenant,
single-tenant app and enterprise application,
the enabled user-assignable `Workflow.Approver` role, and that requester and
reviewer are distinct. An existing reviewer must be an enabled, cloud-only
member; it is never modified or given a new password. Before adopting one,
confirm through a separate read-only check that it is a test identity without
privileged directory roles; the tool does not establish that fact. The owner
may perform this check under the personal POC exception; other applicable
cases retain independent human review.

For a future read-only inspection, after separately signing in to Azure CLI:

```sh
python3 scripts/identity/reconcile_reviewer.py --enable --inspect \
  --confirm-isolated-development \
  --tenant-id "$DEVELOPMENT_TENANT_ID" \
  --api-client-id "$ORDER_RESOLUTION_API_CLIENT_ID" \
  --requester-id "$REQUESTER_OBJECT_ID" \
  --reviewer-upn "$REVIEWER_UPN" --show-reviewer-id
```

Before any connected inspection or later apply, establish that this is an
isolated **nonproduction** tenant and the selected API is the development
POC. For a personal tenant operated by one owner solely for this synthetic
Order Resolution POC, the owner may explicitly attest those facts instead of
independent human review. Record the confirmation and a binding to the target
privately outside the checkout as **owner-attested**, not independently
verified; do not record tenant IDs, credentials or tokens in the repository
or chat. Add `--owner-attested-personal-poc` to the inspection and apply
commands only for this exception. The flag labels the assertion; it does not
verify ownership, isolation, permissions or the private record.

Shared tenants and workflows requiring two different people still require
independent human review and independent nonproduction verification.
Production provisioning requires independent review under its own policy and
is outside this development-only tool. Matching IDs and the
`--confirm-isolated-development` flag are safeguards, not proof of isolation.
Before applying either path, perform a read-only check of the target tenant,
development API, requester, proposed reviewer and existing permissions. The
reconciler inspects the selected API and its assignments, not all tenant,
group-derived or other application permissions. Review the operator's existing
delegated scopes and directory roles, tenant defaults, and any existing test
reviewer's directory roles, groups and other assignments separately. Stop if
the reviewer is not a dedicated, unprivileged test identity or access cannot
be established. Provisioning needs separately
approved delegated Graph permissions for `User.Read`, `User.Create`, `User.Read.All`,
`Application.Read.All`, and `AppRoleAssignment.ReadWrite.All`, plus an
appropriate Entra directory role, such as User Administrator for a nonadmin
member and this application-role assignment. Existing tenant policies and
admin-consent requirements may impose additional restrictions; the tool
does not grant these permissions or alter those policies. Microsoft documents
`User.EnableDisableAccount.All` together with `User.Read.All` for reading and
writing `accountEnabled`; if the tenant requires it for these reads, review
that broader permission separately. The tool never updates `accountEnabled`
on an existing user. `AppRoleAssignment.ReadWrite.All` itself is tenant-wide
and powerful even though this tool limits its own write to one API role.
See the Graph [create-user](https://learn.microsoft.com/graph/api/user-post-users?view=graph-rest-1.0#permissions)
and [app-role assignment](https://learn.microsoft.com/graph/api/serviceprincipal-post-approleassignedto?view=graph-rest-1.0#permissions)
permission references.

After review and explicit authorization, use a private, operator-owned
directory outside the checkout for the journal. POSIX permissions are
checked; on Windows, use `py -3` and separately verify the directory's
private ACL.

```sh
mkdir -p -m 700 "$HOME/.local/state/agent-blueprints/reviewer"
python3 scripts/identity/reconcile_reviewer.py --enable --apply \
  --confirm-isolated-development \
  --tenant-id "$DEVELOPMENT_TENANT_ID" \
  --api-client-id "$ORDER_RESOLUTION_API_CLIENT_ID" \
  --requester-id "$REQUESTER_OBJECT_ID" --reviewer-upn "$REVIEWER_UPN" \
  --journal "$HOME/.local/state/agent-blueprints/reviewer/order-resolution.json" \
  --show-reviewer-id
```

For an existing reviewer, add `--expected-reviewer-id` with its object ID
verified through a separate read-only check. Use the same private journal for
every attempt against this target and coordinate a single writer; use a
different journal for a different project's API or reviewer. The journal binds the tenant, API and
reviewer UPN and contains only target/binding hashes and operation status, not
passwords or tokens; the hashes are not anonymization, so keep it private.
A pending ambiguous write is never automatically repeated: inspect the
actual user and assignment first, and do not discard the journal until its
outcome is independently reconciled. A Graph HTTP 400 response to user creation
is recorded as rejected; inspect the failure and the tenant before explicitly
retrying with a policy-compliant password. Other unconfirmed outcomes remain
pending. If a previously confirmed assignment is later absent, the reconciler
stops by default. Only after independently verifying its removal and obtaining
authorization to restore it, add `--confirm-removed-assignment`; this cannot
override a pending ambiguous write. User creation and role assignment are
separate Graph calls, so a failed assignment can leave a created user without
the role; it is not automatically deleted. If a crash leaves the journal's
`.lock` directory, verify no writer remains and reconcile the journal before
removing that exact lock directory. The tool never deletes users, removes
other roles, updates app registrations, resets an existing password, or changes
tenant authentication policies. Microsoft Graph replication, cross-machine
concurrency, and live behavior are not verified by local tests. Assignment
inspection requests Graph's count and eventual-consistency header, checks all
pages and rejects an incomplete count; it cannot eliminate replication delay.
After an authorized apply, verify the corresponding Entra audit events without
committing private identity details.

For a new account only, the tool prompts twice in an interactive terminal for
an initial password and requests a password change at first sign-in. It does
not put that password in arguments, source, journal, outputs, or logs, and
refuses input if terminal echo cannot be disabled. Avoid terminal recording,
transcripts, or debug HTTP logging; the password exists in process memory and
the TLS request. Use an approved secure channel or
password manager for first use, then change it and register an allowed MFA
method in the reviewer's separate browser profile. If tenant policy requires
an administrator-issued Temporary Access Pass, use the existing approved
policy and an authorized Authentication Administrator; see
[Temporary Access Pass guidance](https://learn.microsoft.com/entra/identity/authentication/howto-authentication-temporary-access-pass).
Do not enable or change the policy as part of this setup. Verify MFA and
Conditional Access before using the reviewer. Two accounts controlled by the
same person are distinct identities, not independent human oversight.
If the automation environment has no interactive TTY, the operator must run
the apply command in their own trusted terminal; do not pipe a password or
send it through chat to work around that limitation.

For a later authorized test, sign in with the existing requester in one browser
profile, create a fresh synthetic approval-required case, and enter the
reviewer's object ID as the reviewer. Sign in as the reviewer in a separate
browser profile, open the assigned case and approve it. Verify the persisted
decision, one synthetic effect, and terminal outcome. The reviewer needs the
existing delegated `workflow.read` and `workflow.approve` scopes as well as
the app role. The current SPA requests `workflow.write` too; an app-role
assignment alone does not remove that delegated scope. Existing SPA access,
delegated consent and tenant policies must also permit the reviewer; this
setup does not change them. Do not claim a live approval, MFA or downstream
effect until independently observed.

An immediate failed hosted start or resume records the operation outcome,
case failure, and audit event atomically. Existing failures are preserved,
the failed operation is not replayed, and a new hosted decision is denied
while that failure remains unresolved. Delayed callbacks preserve the failure
until the hosted completion transition verifies matching business state,
including when callbacks precede the failed journal update. Failed nonterminal
cases continue to refresh without exposing approval. The case retains its
actual business status; no hosted checkpoint is fabricated.
Later background failure detection and authoritative hosted recovery remain
unverified.

## Verification assets and current integration limits

`verification/scenarios/order-resolution/acceptance-contract.json` and
`verification/scenarios/order-resolution/golden-cases.json` are copied into
this project at generation time with
`verification/tests/test_order_resolution_contract.py`; they are not read by
the runtime. The canonical nine-case fixture and its acceptance test remain
owned by merged PR #42 and are not duplicated in the profile.

Before starting a database-backed component, verify that its existing base,
profile and enabled-feature schemas and runtime privileges are compatible.
Runtime startup validates the profile schema and does not create it; do not
reapply compatible migrations or require a schema owner for ordinary case
writes. For a new database, use
`python -m app.order_resolution.migrations upgrade` with the schema-owner
identity only when authorization covers that bootstrap and all affected
revisions, including the tool schemas. Existing deployments need a reviewed,
separately verified, firewall-preserving path for required migrations,
including the hosted response-outcome and hosted start-claim migrations. The
latter records the initial HTTP request ID for an acknowledged start claim; it
is not proof of outbound dispatch.

For an existing deployment already through the observation migration, use
`python -m app.order_resolution.migrations inspect-existing` for a read-only
check. When a migration is needed and covered by scoped authorization, set
`ORDER_RESOLUTION_RUNTIME_DATABASE_ROLE` to the existing API database role
and coordinate writers before running:

```sh
python -m app.order_resolution.migrations upgrade-existing --confirm-authorized
```

It verifies pinned SQL, applies only missing `0007`, `0008` and `0009` in one
bounded transaction, and rolls back if the runtime role lacks the required
existing privileges. Independently match that role to the API's actual database
identity; checking a different role does not prove API access. It does not
configure the database, firewall or grants; the flag does not itself grant
authorization. The separate `0010`, `0011` and `0012` feature migrations are
not included; inspect and apply only those required and authorized. Resolve
unknown outcomes by inspecting the live schema before retrying. Local
PostgreSQL coverage does not verify live permissions or schema. PostgreSQL owns
requests, proposals, decisions, effect state, audit records, and the synthetic
downstream; native MAF checkpoint files remain separate and unmodified.

The generated runtime adapter executes all nine canonical scenarios without
reading expectations into runtime output. Focused process tests terminate
before and after decision persistence and synthetic send, then recover with a
new application lifecycle. Real downstream idempotency, authoritative
reconciliation, and transport deadline enforcement remain unverified and
blocked by [#32](https://github.com/ppenumatsa1/agent-blueprints/issues/32).

The generated project also owns
`backend/evaluations/order-resolution-0.1.0.json`, native MAF deterministic
evaluators, and `tests/order_resolution_evidence_runner.py`. The dataset groups
the nine canonical scenario IDs without copying their expected outcomes. The
runner reads the copied golden cases, executes the real generated adapter,
evaluates separate `business_outcome` and `technical_execution` payloads
through `LocalEvaluator` and `evaluate_agent()`, and normalizes results with
the application-owned #39 readiness mapper.

Run the local evidence path after starting an isolated PostgreSQL database:

```text
python -m tests.order_resolution_evidence_runner \
  --verification-root ../verification \
  --output ../verification/evidence/order-resolution \
  --revision <git-sha> \
  --environment <environment>

python -m readiness \
  --contract scenarios/order-resolution/verification-contract.json \
  --baseline scenarios/order-resolution/verification-contract.json \
  --input evidence/order-resolution/readiness-input.json \
  --trust scenarios/order-resolution/example-trust.json \
  --evidence-root evidence/order-resolution \
  --output evidence/order-resolution/readiness-report.json
```

Use a new empty output directory for each run so evidence from different
revisions or environments cannot be combined.

The empty example trust root intentionally leaves the independent report
`unverified`: local digests are not producer attestation. Real provider/model
quality, actual browser evidence, trusted provenance, hosted execution, and
real consequential downstream effects are not established by this path.
