import type { WorkflowCase } from "../api";

export function CaseMetadataPanel({
  record,
  status,
  decision,
}: {
  record: WorkflowCase;
  status: string;
  decision: string;
}) {
  return (
    <div className="metadata-panel">
      <h2>Run Metadata</h2>
      <dl className="metadata" aria-label="Case metadata">
        <div>
          <dt>Status</dt>
          <dd>{status}</dd>
        </div>
        <div>
          <dt>Decision</dt>
          <dd>{decision}</dd>
        </div>
        <div>
          <dt>Case ID</dt>
          <dd className="identifier" translate="no">
            {record.id}
          </dd>
        </div>
      </dl>
    </div>
  );
}
