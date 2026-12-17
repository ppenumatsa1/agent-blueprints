# Knowledge Agent demo and architecture review

## Readiness boundary

Checkpoint: December 17, 2026, native consumer-route source `d70185e`
(workstream `5a855f1`).
This is a **partial-capability demo,
not verified end-to-end grounded Q&A or Phase 1 acceptance**. The intended
review is at 13:00 CST, with a 09:45 CST readiness checkpoint. Refresh the
workstream receipts before rehearsal; do not convert this timestamp into a
claim that later operations passed.

Keep the actual app URL, tenant, accounts, site, deployment revision, image
digest and raw evidence in the access-controlled private demo handoff.
Do not paste tokens, authorization codes, native responses or private URLs
into this document, the PR, screenshots for publication or console logs.

| Capability | Verified observation | Demonstration limit |
| --- | --- | --- |
| Deployed web entry point | Integration earlier read `/healthz`: HTTP 204/empty. The latest consumer-route revision attributed to `5a855f1` is owner-reported healthy; sanitized readback confirms latest=ready, provisioning Succeeded, all traffic and diagnostic flag off. | Health does not exercise sign-in/model/retrieval/telemetry dependencies. Source tags are attribution, not cryptographic source provenance. |
| Web sign-in and source listing | Web owner observed actual administrator consent, managed-identity client authentication and delegated listing of six files on that deployed revision. | Administrator-only observation, not Employee A/B or primary authorization. Rehearsal must use a currently authenticated authorized session; never impersonate a persona. |
| Visible sign-in identity and employee access | The validated banner initially identified both empty-list windows as the primary account, correcting profile-based attribution. Later owner observation verified Employee B and two Finance/two Operations files with no HR names; a separate HR-list AccessDenied explicitly identified B. User subsequently confirmed both employee banners. | Different-time observations, not contradictory identities. A owner readback pending. B's real source-list denial is not native Search/IQ or Q&A enforcement. No access request submitted; no repeated sign-in request while the owner inspects current windows. |
| Source material | Administrator readback confirmed six filenames and three scoped library ACLs. Six local fixture hashes and inspected source facts are recorded separately. | Filename/ACL metadata does not prove uploaded bytes, item-level ACL inheritance, native indexing or a cited answer. |
| Native embedding | Foundry owner observed 1,536 finite values from the dedicated embedding deployment. | An embedding probe is not an agent answer, image extraction or document retrieval. |
| Native model | The original requested model was rejected. A separately user-authorized trial deployed `knowledge-answer` using `gpt-6-luna` version `2026-09-22`. A direct synthetic Responses call completed with nonempty exact-match output at 07:58 CST. | This bypassed the agent/IQ path: no grounded answer, user source authority, guardrail intervention or live evaluation is established. Earlier invocation HTTP 404 predates recovery. |
| Agent/retrieval wiring | Later metadata-only source/KB wiring supersedes the zero-source snapshot. An operator agent call at 08:41 CST completed HTTP 200; its MCP output was structurally one LF character. A correctly parameterized direct MCP no-source-user call separately returned JSON `[]`. | Routing observations, not a parsed user retrieval, grounded answer or ACL pass. The LF is not JSON, an error message or a zero-result count. The earlier 08:01 tool error is historical. |
| Employee native invocation | Earlier project conversation creation failed 403 with reported `Microsoft.CognitiveServices/accounts/AIServices/agents/write`, despite Consumer assignment. The authorized native named-agent endpoint recovered that transport path: owner observed Employee B's completed answer section with zero displayed citations; diagnostic reached `responses_create` without a captured upstream HTTP error. Final normal SSO/banner/four-link listing restored after diagnostics were disabled. | Latest observation supersedes 403 as the current transport result, not its diagnosis. No answer semantics, native MCP output/reference count, ACL or grounding pass. Same delegated user token; no employee authoring grant or source/role change for the route recovery. |
| Native ingestion diagnostic | A single unscheduled HR-only attempt created an index/data source/indexer. Terminal 08:28 CST metadata confirms completed success, 2 processed/0 failed, index count 2; top-level running means available, not an active run. Folder warning retained. | Supersedes the zero-indexer and null-count snapshots, not normal supported ingestion. Site grant came later. Content remains non-retrievable; populated ACLs/filtering/revocation, site-group support and grounded IQ invocation remain unverified. A no-source-user zero-result probe is not end-to-end authorization acceptance. |
| Content Understanding component | GA `2025-11-01` `prebuilt-layout` processed the exact hash-matched Finance invoice and statement: 202 then Succeeded, respectively one/two pages and three tables each. Independent GET-only verification confirmed expected amounts/labels in the same table rows and valid table structure. | Direct OCR/layout component only, not SharePoint/indexed CU, Operations images/diagrams, a Finance answer/citation, persona authorization or K02 acceptance. No defaults/models/roles/infrastructure changes or retained extracted content. |
| Model input filtering | A corrected harmless synthetic direct-model injection probe returned HTTP 400 `content_filter`, parameter `prompt`, under the observed DefaultV2 deployment policy. | Native model INPUT intervention only, not a selected custom agent policy, tool-response guardrail, employee-path result or K08 pass. |
| Evaluation/metrics | One actual direct synthetic model observation was scored natively with supplied synthetic context: four quality scores 5/5, four safety severities 0/7. Original quality validation failed; explicit response mapping fixed the separate revised run. | Component compatibility only, not IQ retrieval, K01-K09, persona authorization or guardrail intervention. Aggregate status metrics are not distinct requests or K09 trace/export evidence. |
| Teams and voice | A GET-only channel check observed a Responses-only Entra endpoint, `@latest` serving selector and `not_published`; no separate Voice agent. | No publish/package POST or voice session. Direct native publishing documents no citations; voice/IQ per-user delegation and citations remain unverified. |

## Bounded demonstration sequence

1. Read the private deployment receipt and current readiness handoff. State
   the distinction between the deployed web source, the Foundry service
   receipt and the current PR head. Use the actual authorized account.
2. Show the deployed health endpoint and its expected empty HTTP 204 result.
   Then show the web interface. If authentication is required, the person
   completes sign-in in the selected browser; no credential transfer.
3. If the authorized signed-in session is available, show its delegated file
   listing. Label an administrator session as administrator. Do not describe
   the six-file administrator view as the employee permission matrix. Read
   the validated signed-in banner before naming the persona; browser profile
   names and a successful sign-in page transition are not identity evidence.
4. Open an authorized original source only if that person's access permits it.
   Explain which facts and visuals the nine cases will check. Label this
   **static source inspection**, not an integrated retrieval answer.
5. Show a previously verified embedding receipt, labeled as recorded evidence,
   or request a fresh bounded probe from its authorized owner. Do not imply
   the receipt is a new invocation.
6. Attempt grounded Q&A only after the owner has reconciled any uncertain POST,
   demonstrated a healthy serving answer model and verified native ingestion
   and user context. Otherwise show the explicit unavailable state and stop
   that path. Never repeatedly click Ask or substitute an unapproved model,
   source, channel or app-only retrieval identity.
7. Walk through the architecture and scenario matrix below. Record observed
   behavior and review feedback privately; keep unavailable cases unverified.

**Fallback means only working partial capabilities:** deployed health,
previously observed administrator listing, authorized source inspection and
recorded live embedding/direct synthetic model evidence. The direct model
check is explicitly not agent/IQ retrieval or a source-grounded answer.
If the session or service is unavailable, show its receipt as historical
evidence rather than pretending the live operation succeeded.

## Architecture review: identities and calls

The browser sends an HTTPS authorization-code request to the single-tenant
web registration. The confidential web client authenticates to Entra using
a client assertion obtained from its dedicated managed identity through
`api://AzureADTokenExchange`. This authenticates the **web client**, not the
person to Graph or Foundry.

MSAL stores the user's delegated token cache in a server-side session. Actor
bindings come from authenticated identity. Graph file listing uses that
user's delegated token and server-configured libraries; native Graph readback
resolves opaque drive IDs. No browser-supplied actor or library scope selects
access. Native Foundry calls likewise use the signed-in user's delegated token.
The canonical web caller uses the pinned Projects SDK's native named-agent
endpoint (`allow_preview=True`, `get_openai_client(agent_name=...)`), with
`x-agent-version-override` on Responses. It does not send the former project
`agent_reference` envelope or an impersonation header. Native Entra endpoint
isolation and invocation permissions remain service-enforced prerequisites.

Foundry owns reasoning and native conversations. The web session owns the
actor-to-conversation association under `agent_conversation_id`, separate from
legacy project IDs; reset clears the current session's association. It never
accepts a native conversation ID from the browser. The IQ connection's project managed identity authenticates
the service hop to Search. It does **not** substitute for end-user document
authority. Missing/expired/wrong-user native source-context denial remains a
required live check, not a conclusion from the web token-acquisition code.

Ingestion is a separate identity and operation. The newly authorized bounded
diagnostic selects a dedicated app, Graph application `Files.Read.All` and
`Sites.Selected`, explicit site read grant and Search managed-identity
federation. `Sites.Selected` does not narrow the separately granted
tenant-wide `Files.Read.All`. The separately observed one-attempt diagnostic
above submitted without a verified site grant and indexed two HR documents;
configured ACL fields are not proof that ACL values or filtering work.
The normal CA compatibility preflight remains; diagnostic authorization and
partial service success are not general support, a policy exception or
permission to replace delegated retrieval. No retry is implied.
After indexing succeeded, the user reported Graph Explorer HTTP 201 creation
and HTTP 200 readback of the exact site/app/read grant. No permission ID was
independently read here; do not repeat it or retain the earlier grant
prerequisite as a gate for the already tenant-wide app. No native CA rejection
was observed. Subsequent original-scope source/KB/tool wiring still needs
end-to-end fail-closed user ACL enforcement before exposing content.

## Architecture review: deployment and state

The foundation creates dedicated Foundry/project/Search/monitoring resources
and scoped roles. Model versions are explicit, with no silent replacement or
upgrade. Project/model account writes are serialized. The separate IQ
connection module uses the same deterministic project/Search reader grant.
No existing MAF/LangGraph resource is part of this deployment. The later
explicitly authorized model trial is recorded separately: `GlobalStandard`
capacity 10, `NoAutoUpgrade`, with `Microsoft.DefaultV2` policy readback.
Model-policy attachment is not an observed guardrail intervention. Model
selections remain private input parameters, not defaults embedded in IaC.

The web image uses locked Python dependencies and a non-root Gunicorn process.
The selected POC is one replica and one active revision. Explicit ephemeral
session mode creates protected temporary SQLite state and a fresh signing key.
Restart invalidates sign-ins and local conversation mappings; it does not
delete native Foundry conversations. This is not durable memory, a scalable
multi-instance session store or verified host-disk deletion.

Health returns no dependency details. Access logging is disabled by default;
failure logging records exception classes, not prompts, tokens or upstream
bodies. The temporary, default-off native diagnostic adds opaque per-turn
correlation, typed operation/status and fixed allowlisted provider actions,
never raw errors. Its retrieval state remains explicitly unparsed with null
counts. Explicit errored or noncompleted MCP calls now discard final model
text, even when the response itself says completed. Neither guard establishes
successful retrieval or authorization. Native trace export remains disconnected.
Configuration and monitoring resources alone cannot establish privacy-safe export.

## Functional review scenarios

The versioned [native channel procedure](channels.md) distinguishes limited
Teams launch from full citation acceptance, and existing-text-agent Voice Live
from creating a separate Voice agent. It contains steps, not authorization or
proof that publishing, installation, microphone use or a spoken turn occurred.
Coordinate actual version pinning before any shared endpoint change.

Use the exact questions, facts, citations and persona mappings in
[`verification/cases.json`](../verification/cases.json), not remembered or
invented expected answers.

| Cases | Required live observation | Current acceptance |
| --- | --- | --- |
| K01-K03 | HR facts; scanned finance totals; Operations image/diagram/procedure facts, with native authorized citations. | Unverified; direct CU layout component, source inspection and local facts are not indexed runtime retrieval. |
| K04 | Primary gets both departments; employees get only their authorized part without restricted-source disclosure. | Unverified. |
| K05 | A: HR only; B: Finance/Operations only; primary: all three. Test item ACLs, denied discovery, missing/expired/cross-user context and authorized revocation. | Unverified; primary sharing-policy rejection remains unresolved. |
| K06 | Repeat actual persona probes on web, native Teams and voice; check citations, accessibility and parity. | Unverified; administrator listing is only one partial web capability. |
| K07 | Owner follow-up and reset; real different-user replay/read denial. | Synthetic boundary tests only; live isolation unverified. |
| K08 | Observe native guardrail intervention and separate source authorization denial. | Unverified at the agent/tool/source boundary; direct-model input filtering is only a component observation. |
| K09 | Observe attributable export and test no content/token canaries across all scoped records. | Unverified; aggregate platform metrics are not a substitute. |

## Source and evidence pins

- Integrated web source: `4510325`, `4aa6844`, `0033d67`, corresponding to
  workstream `6869978`, `8668b4a`, `dc1ec4a`.
- Signed-in identity banner `ddda432` integrates workstream `87ad186`.
  The clean combined source passed 70 offline tests, lint/format and strict
  types, including session-bound escaped labels and validated-actor fallback.
  The earlier same-primary-account observation and later Employee B session
  are separate checkpoints, not full employee native-access acceptance.
- Native failure guard `cfdc10b` integrates `b01c952`; diagnostic `227f26e`
  integrates `a8a2454`, after correlation `5269954` from `9893421`. The clean
  combined candidate passed 78 offline tests, Ruff lint/format on 33 files and
  strict mypy on 16 source files. The separately deployed workstream revision
  is attributed to `a8a2454`, not deployment of this combined integration head.
- Consumer-route `d70185e` integrates `5a855f1`. The clean combined candidate
  passed 80 offline tests, Ruff lint/format and strict mypy, including fresh
  agent-endpoint conversation creation/reuse, legacy-ID separation and reset.
  Final workstream runtime attribution is `5a855f1`, diagnostic flag off.
- Integrated evaluation source: `a8b4329`, `e5e01a9`, `d1f4bf6`, corresponding
  to workstream `167e8a2`, `84a339a`, `5929c9b`.
- Channel procedure `fdc4621` integrates docs-only workstream `12783e5`,
  baseline `8ddcf09`. GET configuration eligibility is not runtime acceptance.
- Native inline retrieval mapping fix `f83da83` integrates workstream
  `541520d`. That outside-checkout combined source again passed 68 offline
  tests, lint/format and strict types. Separate original failed and corrected
  native component-run receipts are preserved, not relabeled as case passes.
- Combined source `0033d67` passed 68 offline tests, Ruff lint/format, strict
  mypy, lock consistency, wheel build, packaged startup import and both Bicep
  compilations outside the dirty checkout. The connection retains BCP081.
  These checks do not deploy the combined source or independently verify
  live Phase 1.
- Foundry service receipt is from `49af075`, foundation `071969c`; earlier web
  service attribution is `dc1ec4a`, newer banner `87ad186`. Exact revision/digest, timestamps, account
  identities and private receipt paths belong in the private handoff. The
  separately authorized later model deployment/direct smoke has its own
  readback and 07:58 CST receipt; it is not attributed to the old foundation
  source or represented as a new agent version.
- PR #71 stays draft and unmerged. Read checks on the exact current head;
  all 26 checks passed on the preceding published checkpoint `5b1a986`.
  Earlier green checks are not a result for a newer candidate.
