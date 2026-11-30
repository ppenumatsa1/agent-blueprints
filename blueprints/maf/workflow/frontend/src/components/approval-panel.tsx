import type { WorkflowCase } from "../api";
import { decisionLabel } from "../decision-label";
import type { WorkflowStudioProfile } from "../studio-profile";

export function ApprovalPanel({
  record,
  pending,
  approvalRequired,
  authoritative = false,
  busy,
  profile,
  onDecide,
}: {
  record: Pick<WorkflowCase, "decision" | "status">;
  pending: boolean;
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
          <p>Decision: <strong>{label}</strong></p>
          <p className="hint">Only the authorized reviewer can decide. Review the request details before approving or rejecting.</p>
          <div className="actions">
            <button type="button" disabled={busy} onClick={() => onDecide("approved")}>{profile.labels.approve}</button>
            <button type="button" className="secondary" disabled={busy} onClick={() => onDecide("rejected")}>
              {profile.labels.reject}
            </button>
          </div>
        </>
      ) : label === "Not applicable" ? (
        <p>Approval not required.</p>
      ) : record.decision === "pending" && profile.approvalRequired && approvalRequired === undefined ? (
        <p>Approval requirement is unavailable.</p>
      ) : (
        <>
          <p>Decision: <strong>{label}</strong></p>
          {label === "pending" && <p className="hint">Decision actions are unavailable for this case.</p>}
        </>
      )}
    </section>
  );
}

