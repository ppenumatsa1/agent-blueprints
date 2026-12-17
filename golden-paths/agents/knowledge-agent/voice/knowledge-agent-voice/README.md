# Knowledge Agent voice component (technical slice)

This is a **separate managed Prompt Voice agent**, not a conversion or new
version of the ordinary Knowledge Agent. It uses the service-managed
`gpt-realtime` model, creates no project model deployment, configures
`store: false`, and has **no knowledge tools**. The storage setting is not a
retention/deletion test. Its instructions prohibit
document-grounded claims. Do not present it as a working knowledge, employee
delegation, citation, or microphone experience.

The existing authorized project was selected privately through `azd ai agent
init --project-id`. The local `.azure/` environment is ignored; the checked-in
manifest references `FOUNDRY_PROJECT_ENDPOINT` instead of storing an actual
endpoint or resource ID. Resolve the project's exact ARM ID and endpoint
through approved private configuration before deploying in another environment.
Never run `azd provision` for this component unless a distinct, reviewed
infrastructure change is needed. A Voice deploy creates an immutable agent
version and may incur managed real-time audio charges.

On **2026-12-17**, deployment in the dedicated POC project returned active
`knowledge-agent-voice:1`, `kind: voice`, native `voice` WebSocket, managed
`gpt-realtime`, `store: false`, `tools: []`. The bounded technical smoke sent
one synthetic typed greeting with a validated, exact-target user token and
observed `response.done` with `completed` status, nonempty transcript and
121600 base64 audio characters. No microphone capture, playback, spoken-input
STT/VAD quality, interruption, source retrieval, employee identity, or
per-user IQ delegation was exercised. The private evidence receipt stays
outside Git. A new deployment must produce its own version-bound observations.

For a future, explicitly authorized microphone smoke, sign in to the dedicated
Foundry tenant as the approved pilot user and verify the project and agent
before allowing microphone access. In the Foundry portal, open **Build >
Agents**, select the existing `knowledge-agent-voice` agent and its verified
version, then choose **Open in playground**. Use a headset, allow microphone
access only for the verified portal origin, start one session, and speak one
synthetic, non-sensitive phrase (for example, “Repeat exactly: channel mic
check delta-seven”). Confirm the spoken input is transcribed, the agent returns
an audible response, and the transcript reflects the turn; then end the
session. Do not capture or export audio or transcripts. These steps follow
Microsoft's [voice-agent playground guidance](https://learn.microsoft.com/azure/foundry/agents/how-to/configure-voice-agent).

This is only an authenticated portal-access and microphone transport check.
The current voice definition has `tools: []` and no connected knowledge source,
so it cannot retrieve HR or Finance content or produce source-backed citations.
A successful portal sign-in, transcript, or spoken answer does not establish
the caller identity used by Foundry IQ or Search, source ACL enforcement,
employee delegation, or citation support. Do not test with protected questions
or infer that the text agent's IQ connection is available to Voice. Do **not**
pass user tokens through WebSocket `structured_inputs`, URL parameters,
prompts, tool arguments, or logs. Add IQ only after a supported voice
caller-to-Search authorization path is documented and verified with allowed,
denied, and missing/expired-user cases; otherwise keep the voice agent
unconnected. Keep Teams Phone extensibility separate from Teams chat.

The [verification cases](../../verification/cases.json) require real signed-in
personas, source ACLs, citations and native traces; a microphone transport
smoke does not pass them.

The ordinary Knowledge Agent's [native channel procedure](../../docs/channels.md)
records Teams publication conditions and the unresolved citation limitation.
