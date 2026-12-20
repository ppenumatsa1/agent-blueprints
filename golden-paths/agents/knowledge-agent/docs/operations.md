# Operations and recovery

## Current boundary

The [delivery plan](delivery-plan.md) selects the current POC scope: Daisy,
Elvia and Primary/Admin for K01-K05/K07-K09. K07 same-valid-session
history, return, recall and the web ownership boundary remain selected.
Basic reset is preserved; exhaustive reset/revocation, long-term memory and
sign-out/sign-in persistence are deferred, not new POC exit gates.
K06/Teams/Voice are deferred until web acceptance and stabilization. Preserve
their implementation and findings; deferral is not a waiver or pass. Current
case status is maintained only in the
[five-column core acceptance table](../verification/core-acceptance-report.md#result-at-a-glance).
No current POC acceptance is inferred from this operations guide. Do not disable/exclude
Conditional Access, substitute Blob/remote SharePoint, change host/SKU/region,
or weaken per-user authorization
to make a check green. Preserve unrelated environments, CLI defaults, consent
and role assignments. Keep all real configuration, state and evidence outside
the public checkout.

## Read-only target preflight

External JSON contains `tenant_id`, `subscription_id`, and `personas` with
exactly `employee_a`, `employee_b`, `primary` UPNs. Also supply
`preserved_deployments`, an explicit list of objects with `name`,
`tenant_id`, `subscription_id` for each environment to preserve. An empty list
does not prove isolation. The observer uses explicit-tenant Azure CLI
credentials and validates successful service plans, not a marketing SKU label.

```powershell
knowledge-agent --config C:\private\knowledge-preflight.json
```

An unreadable CA/publishing policy is **unverified**, not an inferred permission
denial. Successful authentication does not override documented product support.
Do not run login, switch accounts, or broaden grants automatically.

## SharePoint preparation — operator sign-in required

This is separate from application/query identity and from the future
site-scoped **application ingestion** grant. The attempted live empty-library
creation returned `403 accessDenied`; read-only reconciliation found no matching
library. No source was uploaded and no ACL changed.

The current CLI token lacks the documented `Sites.Manage.All` creation scope.
Requesting it returned **AADSTS65002**: first-party CLI→Graph consent requires
API-owner preauthorization. Retrying that first-party client or ordinary admin
consent is not a remedy. A dedicated supported provisioning client, approved
delegated permissions, actual operator sign-in/consent, and site write authority
are needed. None was created or granted automatically.

`tools\provision_sharepoint.py` uses Azure Identity `DeviceCodeCredential` for
an **already approved dedicated public client**, never CLI/app-only fallback.
Its documented Graph scopes are `Sites.Manage.All` (library creation),
`Files.ReadWrite.All` (fixture upload/sharing) and `User.Read` (operator binding).
Validate the organization's approved least-privilege client configuration and
the operator's actual site rights before executing. A directory admin role
does not prove site rights. Do not preauthorize Microsoft's CLI client yourself.

External preparation JSON keys:

| Key | Meaning |
| --- | --- |
| `tenant_id`, `provisioning_client_id` | Approved target directory and dedicated delegated client |
| `site_id`, `sharepoint_host` | Exact approved fixture site and canonical host |
| `fixture_id` | A new stable UUID for these new fixture libraries |
| `primary_object_id` | Target-tenant operator identity; all departments |
| `employee_a_object_id` | Target-tenant Employee A identity; HR only |
| `employee_b_object_id` | Target-tenant Employee B identity; Finance + Operations |

Without `--apply`, the tool performs no sign-in or writes:

```powershell
python tools\provision_sharepoint.py --config C:\private\sharepoint.json --state C:\private\fixture-state.json
```

After the required approval, consent and operator interaction, explicitly add
`--apply` to create the **three new empty libraries**. Add
`--corpus C:\private\knowledge-corpus` only for a separately reviewed corpus
upload. The current manifest has four documents; this is partial preparation,
not the required six-file acceptance. The agent cannot invoke this operator tool.

The tool checks the authenticated `/me` object and site host, refuses unowned
name collisions, binds private state to the exact configuration, journals each
intent before writing, and serializes operators with an exclusive local lock.
Root and file `invite` calls target only the agreed users: a separate first
grant preserves the provisioning operator's fixture write access; the employee
grant is read-only. They require sign-in, send no email, and set
`retainInheritedPermissions:false`. Each receipt must identify exactly the
requested Entra objects and role; incomplete/unidentifiable grants remain pending
and stop uploads.
Uploads use conflict behavior `fail`, not overwrite. Each file receives an
explicit ACL. An API receipt is **not proof** of effective source permissions.

After preparation, independently sign in as all three people and check direct
source reads, library enumeration, unique ACLs, inherited/site-wide rights,
deleted/revoked access, native ingestion projection and native retrieval.
Graph permission enumeration alone does not establish effective denial.
Do not load confidential data into these synthetic fixtures.

### Uncertain effects

No mutation is automatically retried. A pending intent stops subsequent runs.
Retain the state and inspect the exact site/list/item/permissions through
supported reads. Match the library ID, fixture description, creator, file bytes
and expected grants. Record the real outcome privately before an authorized
operator repairs state or deliberately retries a confirmed-absent effect.
Do not delete the journal or invent IDs to get past uncertainty. Leftover
`.lock`/`.pending` files require process/state reconciliation, not blind removal.
Do not rename/delete existing libraries or change root-site permissions.

## Web runtime configuration

The last recorded isolated web host state is deployed; this table describes
its configuration interface, not a fresh runtime read, new deployment
authorization or live acceptance.
Set the following privately; there are no production identity defaults:

| Variables | Purpose |
| --- | --- |
| `KNOWLEDGE_TENANT_ID`, `KNOWLEDGE_CLIENT_ID` | Single-tenant web app registration |
| `KNOWLEDGE_MANAGED_IDENTITY_CLIENT_ID` | Dedicated user-assigned managed identity supplies the confidential web client's federated assertion; it is not the employee's Graph or Foundry token |
| `KNOWLEDGE_REDIRECT_URI`, `KNOWLEDGE_ALLOWED_HOSTS` | Exact HTTPS callback and comma-separated hosts |
| `KNOWLEDGE_SESSION_SECRET`, `KNOWLEDGE_DATA_DIR` | Protected Django signing key and app-identity-only persistent state directory |
| `KNOWLEDGE_PROJECT_ENDPOINT`, `KNOWLEDGE_AGENT_NAME`, `KNOWLEDGE_AGENT_VERSION` | Resolved native project and exact served prompt-agent version |
| `KNOWLEDGE_SHAREPOINT_HOST`, `KNOWLEDGE_DRIVE_IDS` | Fixed SharePoint HTTPS host and the three private library drives |
| `KNOWLEDGE_TRUSTED_TLS_PROXY` | Set to `1` only behind an ingress that strips/overwrites `X-Forwarded-Proto`; never trust arbitrary public headers |

For an isolated candidate, the registered OAuth callback,
`KNOWLEDGE_REDIRECT_URI`, `KNOWLEDGE_ALLOWED_HOSTS`, and each readiness/liveness
HTTP probe's `Host` header must agree on the exact candidate hostname. A probe
copied from production can retain its production `Host` and be rejected by
Django before the candidate becomes ready. Correct the candidate probe headers;
do not widen strict host validation, change baseline traffic or rebuild an
unchanged image to mask this configuration mismatch. Probe readiness is not
evidence of SDK or native source-authorization behavior.

Register the exact callback, grant/preconsent the web application's delegated
Foundry AI and Graph file-read permissions, and verify downstream source
delegation using each actual user. The initial authorization request has one
resource's scopes; Graph authorization is acquired separately from the same
user's native MSAL cache. Failure to acquire it requires consent/sign-in;
there is no app-token catalog or admin-token fallback.

The current POC session store is SQLite, **single-instance only**, in the
specified durable, access-restricted directory. Cookies contain only opaque
session keys; token caches and native conversation IDs stay server-side.
Session lifetime is one hour. Schedule Django `clearsessions` for expired
records, include backups in retention/deletion policy, and verify filesystem
protection. Multi-instance hosting needs a supported shared session backend
and its own checks, not multiple independent SQLite copies.

For an explicitly selected Linux WSGI host, run Django migrations first, then
Gunicorn with `knowledge_agent.web.wsgi:application` and
`DJANGO_SETTINGS_MODULE=knowledge_agent.web.settings`. Do not enable HTTP access
logs containing OAuth callback query strings, SDK HTTP-body logging, or
prompt/response capture. The selected isolated candidate has a bounded stored
client-trace, fixed-log and metric privacy baseline; this is not general
exporter error-path, retention or access-audit proof.
Never deploy `tests.settings`, Django's development server, or a mock backend.

## Native deployment and channels

The [foundation](../infra/README.md), indexed sources and isolated web/agent
candidate already exist; do not replay provisioning from historical steps.
The candidate pins agent version 2 and committed runtime source `1dc3ef0`,
with diagnostics/telemetry enabled and read probe off. Production stays pinned
to version 1 with all ordinary traffic and diagnostics/export/probe off.
Preserve earlier candidates and verify any selected change against its private
readback. An uncertain write requires reconciliation, not replay.

The SDK `knowledge_agent.agent.definition` constructs the actual prompt
definition and bounded IQ tool. Definition creation alone does not establish
per-user source-token propagation. Agent Service documents dynamic delegation;
native controls and web observations are concordant by effect, not a direct
wire-header observation. Do not pass access tokens as structured inputs:
the structured-input documentation warns of trace/log exposure.

Native Teams publishing documentation
[states published agents do not support citations](https://learn.microsoft.com/azure/foundry/agents/how-to/publish-copilot-virtual-network#limitations).
This conflicts with the Phase 1 citation requirement and is not solved by a
valid app package. Publishing/package-download POST operations can change
endpoint configuration; they are not read-only probes.

Native voice can connect IQ tools, but actual voice transport→user→SharePoint
authorization and citations are unverified. Teams Phone does not establish
Teams-chat or end-user delegation parity. No browser speech proxy, privileged
voice index, or app-only token is implemented as a substitute.
