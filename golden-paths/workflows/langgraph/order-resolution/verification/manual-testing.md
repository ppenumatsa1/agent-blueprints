# LangGraph Order Resolution: manual Studio checks

Use only a specifically authorized environment, accounts, and synthetic
inputs. These scenarios are instructions, not evidence that a deployment or
integration has passed.

1. Sign in and confirm submission policy loads. Simulate or observe a policy
   loading failure and confirm it is visible and retryable.
2. Load a synthetic case, submit once, and inspect status, history, latest
   output, and timeline. Reopen the original case by history and ID. Check
   that a proposal is not presented as a verified action.
3. In `app_users` mode, exercise an authorized same-user review and, where
   available, a cross-user review. In assigned-reviewer mode, use distinct
   authorized and unauthorized reviewers; verify the latter cannot decide.
   Record actual server behavior without treating UI visibility as authority.
4. Exercise approval, rejection, missing or invalid policy evidence, and
   unavailable or denied summary tools. Check that failures and denials are
   visible and no unverified effect is shown as applied.
5. Refresh a pending case, reopen history, and observe timeline reconnection
   when a stream is interrupted. Verify keyboard navigation and readable
   labels at desktop and narrow viewport widths.
6. Run an isolated rule check and confirm it does not create workflow history.
   Demo launchers create cases; check history before retrying an ambiguous
   launch or decision.

Record environment, source revision, time, identities by role, case IDs in
private notes, expected and actual outcomes, and pass/fail/unverified status.
Browser checks do not establish worker recovery, idempotency, external effect
deduplication, or independent human review.

## Isolated `app_users` pilot

For the authorized pilot, use the designated pilot user, not Alice or Bob,
with synthetic input. An authorized user may submit and review their own case
in `app_users` mode; record both actions and their actual results. Run this
only against the separately verified configured workflow version, not inert
bootstrap v1. A declared downstream permission is not consent: if the pilot
requires an interactive downstream prompt, the user completes it on the
trusted platform with that configured agent. Never ask them to consent on v1.

This manual same-user lane is separate from
[`live.spec.ts`](tests/frontend/e2e/live.spec.ts), which explicitly requires
distinct owner and reviewer identities and fills a reviewer object ID. Do not
reuse, relax, or report that two-user Playwright test as the pilot result.
Neither lane implies a pass until its own authorized live checks complete.
