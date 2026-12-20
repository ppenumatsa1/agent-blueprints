# Delegated API test authentication

Use this standard when a selected POC or Prototype case must call a Golden
Path's own protected API as the signed-in operator from a script instead of a
browser, for example a same-key replay, a negative authorization check, or a
read-only smoke test. It defines one reusable, least-privilege mechanism and
adds no maturity gate. It authorizes nothing by itself: the selected plan and
the [engineering standards](engineering-standards.md#authorization-and-change-control)
decide whether a case runs, and the cloud change needs scoped authorization.

## Pattern

- Name one test client in configuration. The default is the public Azure CLI
  client (`04b07795-8ddb-461a-bbee-02f9e1bf7b46`), whose sign-in the operator
  already holds. Do not discover a client at run time. Do not create a
  service principal, secret, certificate, or federated credential for it, and
  do not add another token-handling mechanism.
- Authorize the client on the API's own app registration with
  `api.preAuthorizedApplications`, listing only the API's own delegated scope
  IDs that the selected cases need. Resolve the IDs from the registration's
  enabled `oauth2PermissionScopes`; do not hard-code them. Pre-authorization
  removes the consent prompt only. The API still authorizes the signed-in user
  by role, binding, and case on the server, so it adds no data access.
- Acquire the delegated token from the operator's existing sign-in with
  `az account get-access-token --subscription <id> --scope api://<api-client-id>/<scope>`.
  Never run `az login`, switch the shared default account or subscription, or
  script an interactive prompt. Keep the token in process memory, acquire it
  again for each call, and never log, print, store, or place it on a command line.
- Print claims only: `aud`, `azp`, `ver`, `oid`, `scp`, `roles`, and expiry.
  Before the first write, assert that the audience is the API, the authorized
  party is the named test client, `oid` is the expected operator, and the
  scopes and roles include what the case needs.
- Call from a private script kept outside Git. Use bounded timeouts. Warm a
  scale-to-zero API with a read-only call first, because the first request
  after idle can take longer than 30 seconds. Send each write once with its
  idempotency key. Never resend after a 503 or a timeout and never mint a
  replacement key; reconcile with a read-only status call or database readback.

## Least privilege

- Authorize one named client and only the API's own scopes. Do not add
  downstream, Toolbox, connection, Graph, `.default`, wildcard, tenant-wide,
  or `AllPrincipals` permissions, and do not change personas, roles, or
  existing consent.
- Verify the operator's enrollment read-only. The reconciler never assigns a
  role, group membership, or consent; an unenrolled operator reports blocked.
- Keep secrets, tokens, tenant and subscription IDs, case IDs, idempotency
  keys, and raw readbacks out of Git, logs, and PR text. Keep private notes
  outside the repository.
- Treat the pre-authorization as temporary test access. Revoke it when the
  acceptance window ends unless the plan keeps it, and record that decision.

## Preview, apply, readback, roll back

Implement the reconciler with the same behavior in every Golden Path:

1. Preview by default and write only with an explicit apply switch.
2. Verify the credential's tenant and subscription, and the target
   registration's identity, before any Graph call. Refuse a multi-tenant API
   registration.
3. Preserve unrelated pre-authorized applications and their order, and every
   other API setting. Refuse duplicate or broader entries for the test client
   instead of guessing.
4. Re-read immediately before the write and stop if the state changed after
   the preview. Save a private snapshot of the prior state, then update only
   `api.preAuthorizedApplications`.
5. Read back the exact entry and confirm that nothing else changed. Treat an
   unconfirmed write as unknown: inspect and preview again, never retry blind.
   Re-running a completed configuration makes no writes.
6. Roll back with the same reconciler's revoke mode, again preview first, then
   explicit apply. The private snapshot is the reference for the prior state.

## Not allowed

Stop and ask for authorization instead of proceeding when any of these apply:

- the tenant, subscription, or environment is shared, customer, or
  production without explicit scoped authorization for this change;
- the API registration is multi-tenant, or the scope is not owned by that API;
- the work needs tenant-wide or admin consent, a role or group assignment,
  a new service principal or credential, or a downstream permission;
- the operator is not already enrolled for the API, or the test would
  impersonate another person (distinct-user or independent review evidence
  needs that person's own browser sign-in);
- a coordinated service change, drain, or shared-service interruption would
  be required.

## Observed behavior to plan for

- `scp` lists every scope the client is authorized for on that API for the
  user, not only the scopes requested, and the CLI token cache can return a
  cached token with more scopes. Requesting fewer scopes did not produce a
  reduced-scope token. A missing-scope negative case, which needs a token
  without an approval scope, therefore requires a separately authorized,
  temporary narrower pre-authorization or a dedicated test client. Defer it
  until that authorization exists. A role-based denial, where an enrolled user
  whose role cannot decide the case attempts the decision, does not require
  changing the test-client authorization or the user's grants. Record the two
  denials separately. Neither a malformed handle nor a role-based denial is
  missing-scope evidence.
- A first call after idle can fail by client timeout while the replica starts.
  The warm-up read and a timeout of at least 120 seconds avoid that without
  retrying a write.
- Confirm the pre-authorization from token claims after the write instead of
  assuming propagation.

## Evidence

Record the sanitized preview, apply, and readback results, the offline test
result, the claim allow-list, status codes, and case outcomes with read-only
database counts. Report offline fixtures separately from the live run and mark
unrun or blocked cases as unverified. Do not describe a token or
configuration probe as proof of an approval, denial, or effect.

## Reference implementations

- LangGraph Order Resolution:
  [reconciler](../../golden-paths/workflows/langgraph/order-resolution/deployment/configure-test-client-preauthorization.ps1),
  [offline tests](../../golden-paths/workflows/langgraph/order-resolution/deployment/tests/configure-test-client-preauthorization.Tests.ps1),
  and its
  [release steps](../../golden-paths/workflows/langgraph/order-resolution/deployment/applications.md#authorize-the-azure-cli-as-the-delegated-api-test-client).
- MAF Order Resolution:
  [Entra configuration](../../golden-paths/workflows/maf/order-resolution/deployment/azure/configure-entra.ps1)
  (`OperatorClientApplicationIds` and pre-authorized applications) and
  [live acceptance](../../golden-paths/workflows/maf/order-resolution/verification/tests/backend/live_acceptance.py)
  (token consumption and claim assertions).
