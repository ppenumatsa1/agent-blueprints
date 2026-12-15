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
