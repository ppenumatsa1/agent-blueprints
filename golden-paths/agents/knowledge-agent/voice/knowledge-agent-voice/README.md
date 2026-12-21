# Knowledge Agent voice component

This is a **separate managed Prompt Voice agent**, not a conversion or new
version of the ordinary Knowledge Agent. It uses the service-managed
`gpt-realtime` model, creates no project model deployment, configures
`store: false`; this setting is not a verified retention/deletion test.
Version 1 was a transport-only check without
tools. **Version 2** adds one native Foundry IQ `mcp` tool limited to
`knowledge_base_retrieve`. It is a native knowledge component, **not**
verified employee-identity, citation, or microphone parity; see
[What is and is not established](#what-is-and-is-not-established).

The existing authorized project was selected privately through `azd ai agent
init --project-id`. The local `.azure/` environment is ignored; the checked-in
manifest references `FOUNDRY_PROJECT_ENDPOINT` instead of storing an actual
endpoint or resource ID. Resolve the project's exact ARM ID and endpoint
through approved private configuration before deploying in another environment.
Never run `azd provision` for this component unless a distinct, reviewed
infrastructure change is needed. A Voice deploy creates an immutable agent
version and may incur managed real-time audio charges. `azd deploy --preview`
supports hosted agents only, so a Voice change cannot be previewed.

Set `KNOWLEDGE_BASE_MCP_URL` (the existing knowledge base's MCP endpoint) and
`KNOWLEDGE_CONNECTION_NAME` (its existing project connection, which stays
project-managed-identity authenticated) in the ignored azd environment. The
manifest references them so no tenant resource name is committed. Because azd
cannot confirm that `${...}` placeholders inside `tools` are expanded before
they reach the service, deploy from a private copy with the values substituted
and read the new version back before relying on it. Use `azd deploy
knowledge-agent-voice`; a new version becomes the served Voice version because
the endpoint selects `@latest`. Version 1 remains as an immutable rollback;
re-pin the endpoint's version selector only through a deliberate, reviewed
change.

## Observed on 2026-12-17

| Check | Result |
| --- | --- |
| Version 1 smoke | Active, managed `gpt-realtime`, `store: false`, `tools: []`; one typed synthetic turn completed with audio. |
| Version 2 readback | Active; `kind: voice`; managed `gpt-realtime`; `store: false`; one `mcp` tool (`allowed_tools: knowledge_base_retrieve`, `require_approval: never`, `response_scheduling: when_idle`). Endpoint unchanged: Entra authorization, not published. |
| Version 2 typed K01 and K02 turns | One turn each as the established operator. `mcp_list_tools` returned one tool; `knowledge_base_retrieve` was called and completed with no error; the tool result was empty; the spoken answer contained none of the expected facts, source titles, citation markers or URLs. |

The operator result is **empty retrieval without expected facts, not a
grounded answer or native authorization-denial proof**. A separate direct-index
query with the operator's delegated Search token also returned no HR result;
that does not establish what source context the Voice operation used.
Employee identity propagation on this WebSocket path remains **unmeasured**.
The private receipts stay outside Git, and
the retrieval payload, transcripts and audio were never persisted.

## Demo steps (portal playground)

1. Sign in to the Foundry portal in the dedicated tenant as an account that
   can read the project's agents (the operator qualifies). In **Build >
   Agents**, open `knowledge-agent-voice` **version 2** with **Open in
   playground**. `azd ai agent show knowledge-agent-voice --output json`
   returns the exact link; keep that link private. The WebSocket serves
   `@latest`, not an independently pinned version: verify the current version
   and coordinate shared changes before the turn.
2. Use a headset, allow the microphone only for the portal origin, start one
   session, and ask one synthetic HR or Finance question aloud (for example the
   K01 or K02 wording in [verification cases](../../verification/cases.json)).
3. Watch the session's tool activity: a `knowledge_base_retrieve` call is the
   evidence that the native knowledge tool ran. Then end the session. Do not
   capture or export audio or transcripts.

Expected results, stated honestly: the agent calls the tool and either answers
from authorized retrieved content or says it cannot answer from available
sources. It must not invent facts. With the operator account, the observed
result is the "cannot answer" case, which demonstrates the native Voice and
tool path with no observed expected facts, not grounded answers or native
source-authorization enforcement.

### Native preview web app

Microsoft also documents **Build > Agents > knowledge-agent-voice > Channels >
Preview web app**, with **Open web app** and **Copy web app link**.
The [native channels article][voice-channels] makes this available when the
endpoint supports the Responses protocol and describes browser sharing with
people who already have access. Possession of the link is not authorization.
The role required to open it is not documented. The coordinator reports
that, after a user-authorized administrator Foundry User assignment, the
card showed **Active / Azure RBAC** and the Share dialog said "People with
Azure RBAC permissions for this agent can access it." Its link was copied;
the resource-specific URL remains private. The same portal's model-area
API/Operation error is not a Voice runtime result.

Independent receipt inspection records one read-only open of that exact
link in the established Consumer-only employee profile, with existing SSO.
The portal showed "You don't have permission to build agents in this
project" and requested Foundry User. The guard page did not render the
principal: profile ownership and the previously validated web-app banner
do not independently prove portal identity. No preview/start/microphone
controls were reached, no permission/publish action occurred, and the
temporary tab was closed without changing the existing app session.
This is a portal-link build-role guard, not runtime denial or access proof.
Do not duplicate the attempt or widen employee access to work around it.

Use the existing authorized account and its own session. Record whether the
page opens, a voice session starts, the knowledge tool runs, the answer
contains source-supported facts or declines, and a source reference appears.
Do not save audio/transcripts, use **Grant access**, add roles, publish an
Agent Application or change the shared endpoint to make the preview work.
Report an observed denial exactly rather than inferring a missing permission.

### Runtime permission is not portal access

The deployed endpoint's Entra (`AzureRbac`) runtime uses an `https://ai.azure.com`
token and the
`Microsoft.CognitiveServices/accounts/AIServices/endpoints/interact/action`
data action. Foundry Agent Consumer includes that action. A private Azure
`checkAccess` evaluation for an existing Consumer-only account returned runtime
interaction allowed and agent read/write not allowed. This is a permission
evaluation, not a successful runtime call or an observed portal denial.
Separately, the channel owner observed the project portal's **No access**
page in the existing Consumer-only employee session. No Voice runtime call
was made as that employee. The playground and Channels tab were unavailable
in that session; an account with project access must copy the preview link.
The separate preview-link observation above reached a build-role guard,
not the Voice runtime. Earlier administrator portal denial preceded the
coordinator-reported authorized assignment and link discovery. CLI access
still does not establish a matching browser session or microphone test.
Verify identity in the account menu, not the project/subscription label.
Neither the permission evaluation, portal denial nor preview documentation
establishes employee-to-IQ propagation, grounding or citations.

## What is and is not established

| Established (typed, as the operator) | Not established |
| --- | --- |
| Native Voice agent v2 deploys and serves over the managed WebSocket. | A grounded spoken answer for an authorized employee. |
| The native IQ `mcp` tool is listed and `knowledge_base_retrieve` executes without error. | Per-user identity propagation from the Voice session to Foundry IQ (`x-ms-query-source-authorization`). |
| Both sampled tool results were empty and transcripts had no expected facts/titles/citations. | Native authorization denial, missing/expired/cross-user enforcement and usable Voice citations. No citation was observed; documentation does not guarantee one. |
| `store: false` is configured; no user token was inserted in prompts or URLs. | Retention/deletion behavior, spoken-input STT/VAD, interruption and playback quality; no microphone session was run. |

Do not pass user tokens through WebSocket `structured_inputs`, URL parameters,
prompts, tool arguments or logs. Keep Teams Phone extensibility separate from
Teams chat. The [verification cases](../../verification/cases.json) require
real signed-in personas, source ACLs, citations and native traces; a typed or
microphone transport check does not pass them.

## Grounded demo with an authorized persona

Use the actual employee's own supported native Voice context with existing
authorized access. Runtime interaction and portal metadata access are distinct;
an empty operator result establishes neither an employee failure nor a need
for broader permissions. No new role, source grant or consent is selected.
This component adds no custom speech client, token shim or application identity.

Test allowed, denied and missing/expired/cross-user source context with the
actual acceptance personas, then inspect supported response events for source
annotations. A spoken title, URL string or tool result alone is not a native
citation. Keep citation parity unverified if no usable evidence appears.

The [IQ delegation contract][iq-delegation] says Agent Service obtains a
separate delegated Search token from the incoming user's context and sets
`x-ms-query-source-authorization`; the connection stays project-managed-identity
authenticated. Documentation supports IQ and MCP tools for [voice
agents][voice-knowledge] (the [Voice MCP contract][voice-mcp]), but it does not
establish that this deployed WebSocket path propagates the employee context or
returns native citations. Both stay unverified, not claimed impossible.

The ordinary Knowledge Agent's [native channel procedure](../../docs/channels.md)
records Teams publication conditions and the unresolved citation limitation.

For the demo, describe web citations and identity only to the extent its own
receipts establish them. Voice v2 demonstrates native tool execution and audio,
not grounded/cited/identity-propagated answers; microphone quality is unverified.
Teams remains unpublished with a documented native citation limitation, not a
working channel. None of these limits moves a Phase 1 requirement to Phase 2.

[voice-knowledge]: https://learn.microsoft.com/azure/foundry/agents/how-to/migrate-from-voice-live#reconnect-tools-and-knowledge
[voice-mcp]: https://learn.microsoft.com/javascript/api/@azure/ai-projects/voiceagentmcptool
[voice-channels]: https://learn.microsoft.com/azure/foundry/agents/how-to/voice-agent-channels-publish
[iq-delegation]: https://learn.microsoft.com/azure/foundry/agents/how-to/configure-user-delegation#configure-delegated-access-for-foundry-iq
