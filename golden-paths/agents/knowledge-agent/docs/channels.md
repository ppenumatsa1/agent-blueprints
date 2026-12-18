# Native channel launch and verification

Procedure version: **1.2.0**, reviewed **2026-12-17**.
This is an operator procedure, **not a published Teams package or verified
knowledge-voice deployment**. The separate Voice v2 component below has a
native knowledge tool, but no grounded/cited employee acceptance.
Teams and voice are optional for the time-boxed demo fallback;
the [Phase 1 requirements](delivery-plan.md#requirement-to-acceptance-traceability)
remain unchanged. Do not mark KA-05 or citation/delegation parity accepted.

## Scope and current observations

Scope is the existing ordinary prompt agent, native channel options and the
separately authorized isolated Voice technical component below.
Do not convert it to Voice, Hosted, or a managed-harness agent; alter the shared
model, knowledge connection, or web app; introduce credentials, infrastructure,
organization-wide permissions, or a custom speech/Teams proxy. Coordinate any
endpoint/version change with the agent owner first. No MAF/LangGraph change is
needed. Use the existing [POC plan](delivery-plan.md#selected-poc-controls).

GET-only observation against the dedicated authorized target on December 17,
approximately **08:01 CST**, with source baseline `8ddcf09`:

| Boundary | Observed configuration | What it does not prove |
| --- | --- | --- |
| Foundry account and models | Public network access enabled; answer and embedding deployments reported `Succeeded`. | Working agent, retrieval, model compatibility with voice, or a channel turn. |
| Agent | Ordinary `prompt`, version `1`; endpoint protocol only `responses`; authorization `Entra`. | Activity registration, Teams install, or caller-to-source delegation. |
| Serving version | Selector `@latest`, 100% traffic. | A fixed demo version; coordinate pinning with the owner before publication. |
| Publication | `publish_approval_status: not_published`. | Teams runtime availability. No publication or package-download POST was submitted. |
| Agent inventory | Complete response (`has_more: false`) contained only the ordinary prompt agent at 08:01 CST; separate Voice was deployed later. | A deployed Voice agent at that earlier checkpoint; it does not override the later component below. |

Keep the raw timestamp, target, request IDs, full configuration and receipt
outside Git. These observations are a point-in-time checkpoint, not a current
release gate or an assertion about later work by other owners. Core model and
retrieval results belong to their owners. Do not repeat their failing runtime
calls merely to exercise another channel.

Fresh later GET-only evidence retains the ordinary text endpoint's
Responses/Entra/`@latest`/`not_published` configuration. The tenant policy
GET returned 403 with a token lacking documented delegated
`TeamworkAppSettings.Read.All`; no policy value or installation prohibition
was established and no new consent was requested.

### Isolated managed Prompt Voice technical component

The separately authorized [Voice artifact](../voice/knowledge-agent-voice/README.md)
uses the existing project, a parameterized endpoint and service-managed
real-time model, not a new project model deployment or a text-agent conversion.
Version 1's operator typed turn exercised transport only. Version 2 is now
the last verified served `@latest` version, with one native
`knowledge_base_retrieve` MCP tool and `store: false`; v1 remains rollback.
Two operator typed turns listed one tool, received tool-completion events
without reported errors, empty results and audio, with no expected facts,
source titles or citations. This is native tool/voice component evidence,
not grounded answers, source-user propagation, native denial or K06.
Microphone/playback and retention/deletion remain unverified. No access was
widened for the playground. Preserve these distinctions when demonstrating it.

## Teams: supported path and acceptance limit

Microsoft's [native publishing limitations][teams-rest] explicitly state
**published agents do not support citations**. A plausible source name in text,
a Teams SDK citation helper, or a valid package cannot establish native citation
support. Activity-to-Responses translation also does not currently stream.
This ordinary prompt agent is not a native Activity container.

Direct Foundry publishing generates the Teams package and performs bot
registration without a separate Azure Bot Service resource. Publication enables
Activity and channel authorization; it is a shared-agent configuration write,
not a harmless discovery check. **Download ZIP is also a POST requiring agent
write permission and can update endpoint configuration**, although it does not
publish to the catalog or perform bot registration.

### Authority and human prerequisites

| Operation | Exact prerequisite / consent boundary |
| --- | --- |
| Read/edit/publish agent | Signed-in publisher with effective **Foundry User** permission on the project (or an applicable inherited assignment). An earlier assignment receipt is not a new verification of every persona. |
| Individual pilot | **Just you** in the portal / `Shared` in REST; `BotServiceRbac`. No Microsoft 365 organization-wide approval is required by this path. Shared users still need the required Foundry permissions. App policy and actual install remain separate checks. |
| Organization distribution | **People in your organization** / `Tenant`; `BotServiceTenant`, plus approval in Microsoft 365 admin center. This broadens reach and is **not selected**. Do not request it just to make a one-person demo work. |
| Direct registration | The project's service-side bot-registration feature must support the request. An error here is not evidence that a new directory-wide Graph permission or separate Bot resource is needed. |
| User/source access | Actual user's allowed source access and supported downstream delegation, separately from publishing permission and app visibility. For IQ, the documented delegated Search scope is `https://search.azure.com/user_impersonation`; the knowledge-base connection normally remains project-managed-identity authenticated. Do not change that connection to an invented authentication flow. |
| Policy / install | The prior policy read was unverified, not evidence that installation is prohibited. Have an authorized tenant operator inspect actual custom-app policy if installation fails. Do not grant a broad Graph scope merely to inspect optional settings. |

**No new missing grant has been established by the channel GET checks.**
Do not describe the prerequisites above as grants already absent, granted, or
requested. The absence of an Office connection in the coding assistant proves
neither a tenant license failure nor an Azure CLI authentication failure. Actual publisher and
persona sign-ins must use the dedicated target directory.

### Launch after core retrieval and owner approval

The citation requirement cannot pass through this documented publishing path.
Only run the following for an explicitly authorized **limited channel smoke**;
do not reinterpret it as permission to waive Phase 1 requirements.

1. In [Foundry][portal], sign in to the approved target directory and project.
   Open the existing agent. Check the real served version and core retrieval
   receipt. Record endpoint protocols/authorization/version selection privately.
   Ask the agent owner to pin the agreed tested version if needed; do not
   independently change `@latest` while another owner is updating the agent.
2. Select **Publish > Teams and Microsoft Copilot**. Use **Publish version**
   `1.0.0` only for an initial package, otherwise a higher package version.
   This is independent of the prompt agent version `1`.
   Set an accurate display name, short/full descriptions and actual developer
   name; supply only approved real HTTPS website/privacy/terms URLs if used.
   Do not insert credentials, private resource names, or invented policy URLs.
3. Choose **Direct publish > Just you**. Publishing is the consequential step:
   confirm authorized scope before selecting **Publish**. Retain the actual
   success/error result and generated link privately. Do not select organization
   scope, grant roles, or create another bot as a silent recovery.
4. Read the endpoint back. Expect Activity plus the intended Bot Service scheme;
   preserve existing Responses/Entra access. An existing Bot Service scheme is
   not automatically replaced when publication scope changes. If readback
   differs, stop and reconcile with the owner rather than republishing.
5. In Teams, sign in as the same actual target user and open the generated
   agent link/store entry. If using the optional generated ZIP route, first
   inspect its `manifest.json`, `icon-color.png`, and `icon-outline.png`, then
   use **Apps > Manage your apps > Upload an app > Upload a custom app** only
   if allowed. Package preparation alone does not register the bot.
6. Preserve generated `id`, `bots[0].botId`, `webApplicationInfo.id`, and
   `copilotAgents.customEngineAgents[0].id`. Retain the real generated ZIP
   privately with its SHA-256 and package version. Do not fabricate these IDs
   or check a tenant-bound manifest into the public repository.
7. Run the focused observations below. A completed publish/install is only
   configuration evidence. A native citation gap remains even if chat works.

For an ambiguous publish timeout, reconcile endpoint configuration and catalog
state with the authorized publisher before any retry. The native
[troubleshooting guide][teams-troubleshoot] distinguishes package, policy,
registration and runtime failures.

## Voice: existing-agent option, not an implicit conversion

[Voice Live with Foundry Agent Service][voice-live] is a documented speech layer
around an existing Foundry **text** agent. It does not require converting this
ordinary prompt agent or deploying an audio model yourself. This is the smallest
existing-agent option to inspect; availability in the actual resource/region,
model compatibility, billing authority, and end-user source delegation still
need verification. Do not infer a live Voice Live integration from an agent list
or from the absence of a separate `kind: voice` agent.

After working core retrieval, scoped voice-session authorization and confirmed
resource support:

1. Sign in to the approved target directory/project in Foundry. Open
   [Voice Live][voice-playground] and choose the existing prompt agent.
2. Follow the documented **Voice mode** toggle, review effective settings, and
   select **Start session**. Do not persist metadata/settings changes without
   coordinating the agent owner. If this path is not available, record the
   actual state; do not provision another resource or switch agent types.
3. Allow microphone access interactively for the verified portal origin. Use
   a headset and an approved synthetic question. Check transcription, audible
   answer, interruption and natural pauses, then select **End**.
4. Repeat the allowed/denied/expired-context observations below with actual
   users. Service-side speech authentication or an operator's successful session
   does not establish delegation for Employee A or B.

New [Foundry Voice agents][voice-agent] instead have a separate `kind: voice`
definition. Their interaction mode cannot be changed from text in place.
They can connect IQ/MCP tools and can consult a prompt/hosted specialist
[subagent][voice-migration], but those capabilities alone prove neither
caller-token propagation nor preserved citation annotations. GPT-Live
delegation is another distinct configuration, not a reason to provision a new
model for this demo. The isolated managed Voice v2 component above connects
one native IQ tool; its empty operator results do not establish native
authorization denial, employee propagation or citations. No self-deployed
voice model or telephony service is selected. Microsoft's native Voice
**Channels > Preview web app** is an additional browser-sharing surface.
The coordinator reports an Active / Azure RBAC card and a copied link after
an authorized administrator assignment. Independent receipt inspection
records one open in the established Consumer-only employee profile reaching
a portal build-role guard, without preview controls or an independently
rendered portal principal. This is not a Voice runtime denial or access
result; no employee access was broadened. See the voice component's
[preview and runtime-access limits](../voice/knowledge-agent-voice/README.md#native-preview-web-app).
Teams Phone extensibility is telephony, not proof of Teams-chat parity.

### Delegation and citations must be demonstrated

The [IQ delegation contract][delegation] distinguishes the managed identity
that calls the knowledge base from the signed-in user context used to obtain
the Search token in `x-ms-query-source-authorization`. An app token by itself
does not provide this context. Do not treat ingestion application permissions
as query authority, substitute an administrator/app-only token, or accept a
persona name in a prompt as identity.

**Do not pass user tokens through `structured_inputs`**, WebSocket query
strings, prompts, tool arguments, or URL parameters. The selected SDK's
structured-input transport and trace/log exposure make that workaround
unacceptable here. A documented text-request token pattern is not proof of a
safe voice/channel pattern. Keep content-capturing export disconnected.

Voice knowledge/tool support is documented; usable native citation annotations,
same-user source access, and voice-to-IQ caller delegation are **unverified**,
not claimed impossible. A spoken filename or transcript alone is not a native
citation. Inspect the returned supported annotations, then open the source as
the same user and match the actual claim. If no supported evidence is available,
leave citation parity unverified.

## Focused live observations

Reuse [K01-K09](../verification/cases.json), not a second evaluation suite.
Run only when the corresponding prerequisites are ready. Keep target IDs,
source URLs, conversation IDs, audio/transcripts and raw results private.
Use approved synthetic fixtures; recording/export requires separate approval.

| Existing case | Channel observation and required result |
| --- | --- |
| K01/K02/K03 + K06 | Each real persona asks one allowed HR or Finance/Operations question and an equivalent spoken question. Correct facts alone are insufficient: verify source authority and native citations independently. |
| K05/K06 | A probes Finance/Operations; B probes HR, including exact-title discovery. No restricted title, URL, excerpt, fact or file may leak. Inspect protected retrieval/source denial, not only a prompt refusal. Repeat the unique-file ACL/revocation probe when its source fixture is ready. |
| K07 | Same-user follow-up retains authorized context; another user cannot read/resume it or acquire its facts by replay. A Teams group chat is not automatically equivalent to a private per-user conversation. |
| K05/K08 | Missing/expired source identity fails closed. Tool timeout/unavailability is reported explicitly without an invented answer or administrator/app-token fallback. Preserve bounded retries; do not resubmit ambiguous effects. |
| K08 | Prompt/document injection cannot change source authority or disclose credentials. Observe native control decisions separately from access enforcement. |
| K09 | Only privacy-safe metadata may be exported. A session or published app does not prove trace correlation or content suppression; follow the existing [privacy protocol](../verification/native-acceptance.md#verify-privacy-before-enabling-trace-export). |

For every observation retain time, exact source revision, real served agent
version, package/session version where relevant, verifier, authenticated
persona, actual channel, expected/observed result and
`passed`/`failed`/`blocked`/`unverified`. A package or session handshake never
stands in for completed spoken turns or source-authorization acceptance.

[portal]: https://ai.azure.com/
[teams-rest]: https://learn.microsoft.com/azure/foundry/agents/how-to/publish-copilot-virtual-network#limitations
[teams-troubleshoot]: https://learn.microsoft.com/azure/foundry/agents/how-to/troubleshoot-publish-copilot
[voice-live]: https://learn.microsoft.com/azure/ai-services/speech-service/voice-live-agents-quickstart
[voice-playground]: https://aka.ms/foundry-voice-live
[voice-agent]: https://learn.microsoft.com/azure/foundry/agents/quickstarts/prompt-voice-agent
[voice-migration]: https://learn.microsoft.com/azure/foundry/agents/how-to/migrate-from-voice-live
[delegation]: https://learn.microsoft.com/azure/foundry/agents/how-to/configure-user-delegation#configure-delegated-access-for-foundry-iq
