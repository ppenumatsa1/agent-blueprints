# Order Resolution profile

This generated application owns an explicit Order Resolution implementation on
the copied MAF workflow blueprint. It has no import, mount, symlink, or runtime
read back to the blueprint repository.

## Runtime selection

Compose selects
`app.order_resolution.application:build_application` by default. The profile
retains the copied FastAPI authentication and authorization boundary, React
client, PostgreSQL business store, local MAF checkpoint host, and canonical
backend and frontend lock files.

## Planned approval modes

**In progress; not yet verified or deployed.** The selected isolated
synthetic MVP plans server-selected `assigned_reviewer` (default) and
`app_users` (opt-in) policies. `app_users` requires server-verified app
admission, preferably the existing `Workflow.User` entitlement when verified
suitable, and delegated read/write/approve scopes. An admitted user may
submit and decide shared cases, including their own; tenant membership or
login alone is insufficient. Shared mode needs no separate reviewer,
`Workflow.Approver` assignment or legacy operator database grant.

Persist mode and policy version with each case and proposal at submission.
Existing strict and legacy cases keep their original policy even if the
deployment default changes; missing, unknown or inconsistent new-policy
bindings fail closed, while unbound legacy cases retain strict interpretation.
The proposed reviewer field is nullable only for shared cases. Decisions
remain bound to the authenticated human, tenant, proposal version, handle,
channel and expiry. The UI must use server capability and per-case decision
eligibility, not a caller-supplied mode. Keep
`ORDER_RESOLUTION_POC_SELF_DECISION` disabled; reject conflicting settings.
Before shared submissions, prove mixed-revision safety or quiesce and drain
old API/hosted sessions and queued effects, including during rollback.

Next: integrate the candidate and verify focused authorization, persistence,
callback, replay and effect tests, full local checks, exact-head CI and
security evidence, then separately record live synthetic outcomes. Existing
tests below describe strict behavior and do not establish this new mode.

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
and apply operations require a separately authorized operator. Supply the
tenant ID, existing API application **client ID**, requester's Entra **object
ID**, and a generic reviewer UPN such as `reviewer@<tenant>.onmicrosoft.com`
at runtime; do not put those values in this public repository. The UPN must
belong to a verified managed domain. The tool checks the selected tenant,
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

Run `python -m app.order_resolution.migrations upgrade` with the schema-owner
database identity before application startup. Runtime startup validates the
profile schema and does not create it. Existing deployments need a separately
verified, firewall-preserving path for both the hosted response-outcome and
hosted start-claim migrations. The latter records the initial HTTP request ID
for an acknowledged start claim; it is not proof of outbound dispatch.

For an existing deployment already through the observation migration, use
`python -m app.order_resolution.migrations inspect-existing` for a read-only
check. After separately authorizing and coordinating the migration, set
`ORDER_RESOLUTION_RUNTIME_DATABASE_ROLE` to the existing API database role
and run:

```sh
python -m app.order_resolution.migrations upgrade-existing --confirm-authorized
```

It verifies pinned SQL, applies only missing `0007` and
`0008` in one bounded transaction, and rolls back if the runtime role lacks
the required existing privileges. Independently match that role to the API's
actual database identity; checking a different role does not prove API access.
It does not configure the database,
firewall or grants; the flag does not itself grant authorization. Resolve
unknown outcomes by inspecting the live schema before retrying. These actions
have local PostgreSQL coverage and have not been verified against the live
POC. PostgreSQL owns requests, proposals, decisions, effect state, audit
records, and the synthetic downstream; native
MAF checkpoint files remain separate and unmodified.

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
