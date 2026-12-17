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

For further testing, use the [native managed Voice WebSocket
workflow](https://learn.microsoft.com/azure/foundry/agents/quickstarts/prompt-voice-agent)
with an authorized user and the exact project, or the Foundry Voice playground.
The [verification cases](../../verification/cases.json) require real signed-in
personas, source ACLs, citations and native traces; a synthetic transport smoke
does not pass them. Do **not** pass user tokens through WebSocket
`structured_inputs`, URL parameters, prompts, or logs. Add IQ only after the
voice-specific caller-to-Search authorization path has been supported and
verified; reusing the text agent's connection alone does not establish that
path. Keep Teams Phone extensibility separate from Teams chat.

The ordinary Knowledge Agent's [native channel procedure](../../docs/channels.md)
records Teams publication conditions and the unresolved citation limitation.
