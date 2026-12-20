# LangGraph Order Resolution Studio user flow

Studio is a developer-facing interface for synthetic cases, not a real order
console. It uses the Order Resolution API and requires an authorized Entra
identity. Availability of summary tools and review modes depends on the
selected backend environment and its permissions.

For local development with Node.js 22, run `npm ci` and then
`npm run dev --workspace frontend` from the Order Resolution project root.
Configure `VITE_ENTRA_TENANT_ID`, `VITE_ENTRA_SPA_CLIENT_ID`, and
`VITE_ENTRA_API_APP_ID_URI` for the authorized environment. The development
server proxies `/api` to `http://127.0.0.1:8000`; it does not start a backend.
Build independently with `npm run build --workspace frontend`.

1. Sign in. Studio loads the server's submission policy; if it is unavailable,
   retry rather than assuming a reviewer mode. If Studio shows **Sign in
   again**, renew the session with the selected account. This does not retry
   a previous submission or decision.
2. Load a synthetic use case or edit the request JSON. Supply a reviewer ID
   when assigned-reviewer mode requires one. Optionally request order or
   payment summary context; access is enforced by the server.
3. Submit once. If the result is ambiguous, inspect history or reopen the
   known case rather than starting a duplicate submission.
4. Follow status and the recorded event timeline. Open a case from history or
   by ID; reads and decisions remain subject to server authorization. In
   shared `app_users` mode an eligible user may review their own or another
   accessible case; assigned-reviewer mode uses the assigned reviewer.
5. Review the proposal and select an enabled decision. A proposal or recorded
   approval is not an execution receipt. Only verified actions in Latest
   Output establish an applied action.

In the current shared-mode API source, approval requires `Order.Supervisor`
after validating the current proposal and live handle. Alice's support role
is intentionally insufficient; Bob's supervisor role is not transferable
through an Alice-owned case or a checkpoint. This source/local regression
does not establish a deployed ORS-009 denial. A hidden button is not a
submitted authorization test, and `invalid_arguments` is not a denial.
The approved POC payment check may stop at a verified Toolbox authorization
boundary; Studio currently reports that observed unknown outcome rather than
rendering payment data or a specific typed consent error.

| Visible state | User action and interpretation |
| --- | --- |
| Submission policy unavailable | Retry the read; do not assume an approval mode or submit under a guessed policy. |
| Case pending review | Open the same authorized case and inspect its current proposal. A visible control does not grant reviewer authority. |
| Decision recorded | Wait for the authoritative execution result; approval is not yet a receipt and rejection must not produce a replacement. |
| Unknown submission or decision outcome | Inspect the original case and reconcile before any safe retry; do not launch a replacement case to hide ambiguity. |
| Completed or failed | Review recorded output and timeline; a missing event or a successful transport response alone is not proof of an effect. |

History (including pagination) and submission-policy reads allow up to 60
seconds for a scaled-down service to start. Session-token acquisition keeps
its separate, shorter deadline. Submission remains disabled until a valid
policy arrives. A failed or timed-out read shows the existing error and
manual retry control; Studio does not automatically retry these failures
or replay submissions or decisions. A history retry does not refresh an
already loaded submission policy; use **Refresh** when that is also needed.

The timeline distinguishes recorded lifecycle and stage events, decision
denials and tool observations. Missing events do not prove an action occurred
or did not occur. Replay, connection, recovery and authorization errors are
shown rather than converted to success. Older event versions may omit events.

Test Tools can launch synthetic demo cases or run isolated proposal-rule
checks. Demo launches create workflow records; isolated checks do not submit
workflows and are not evidence of review or an applied effect. See
[manual testing](../verification/manual-testing.md) for suggested checks.
