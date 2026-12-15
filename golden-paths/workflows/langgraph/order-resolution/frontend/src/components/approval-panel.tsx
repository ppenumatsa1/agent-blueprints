import type { DecisionOutcome, WorkflowCase } from "../api";
import { decisionLabel } from "../decision-label";
import type { WorkflowStudioProfile } from "../studio-profile";

export function ApprovalPanel({
  record,
  pending,
  allowedDecisions,
  approvalRequired,
  authoritative = false,
  busy,
  profile,
  onDecide,
}: {
  record: Pick<WorkflowCase, "decision" | "status">;
  pending: boolean;
  allowedDecisions: readonly DecisionOutcome[];
  approvalRequired?: boolean;
  authoritative?: boolean;
  busy: boolean;
  profile: WorkflowStudioProfile;
  onDecide(decision: "approved" | "rejected"): void;
}) {
  const label = decisionLabel(record, approvalRequired, authoritative);
  return (
    <section className="approval-panel" aria-labelledby="approval-heading">
      <h2 id="approval-heading">Approval</h2>
      {pending ? (
        <>
          <p>
            Decision: <strong>{label}</strong>
          </p>
          <p className="hint">
            {profile.studioSubmissionPolicy
              ? "Only an actor authorized for this case can decide. Review the request details before approving or rejecting."
              : "Only the authorized reviewer can decide. Review the request details before approving or rejecting."}
          </p>
          <div className="actions">
            <button
              type="button"
              disabled={busy || !allowedDecisions.includes("approved")}
              onClick={() => onDecide("approved")}
            >
              {profile.labels.approve}
            </button>
            <button
              type="button"
              className="secondary"
              disabled={busy || !allowedDecisions.includes("rejected")}
              onClick={() => onDecide("rejected")}
            >
              {profile.labels.reject}
            </button>
          </div>
          {allowedDecisions.length === 1 && (
            <p className="hint">
              Only the currently authorized decision is enabled; the service checks it again on
              submission.
            </p>
          )}
        </>
      ) : label === "Not applicable" ? (
        <p>Approval not required.</p>
      ) : record.decision === "pending" &&
        profile.approvalRequired &&
        approvalRequired === undefined ? (
        <p>Approval requirement is unavailable.</p>
      ) : (
        <>
          <p>
            Decision: <strong>{label}</strong>
          </p>
          {label === "pending" && (
            <p className="hint">Decision actions are unavailable for this case.</p>
          )}
        </>
      )}
    </section>
  );
}
