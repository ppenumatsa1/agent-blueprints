import type { StudioView } from "../api";

const states = {
  proposed: "Proposed", awaiting_review: "Awaiting review", applied: "Applied",
  rejected: "Rejected", failed: "Failed", unavailable: "Unavailable",
};
export function LatestOutput({ view, loading, legacySummary }: {
  view: StudioView | null;
  loading: boolean;
  legacySummary: string;
}) {
  const output = view?.latest_output;
  return <section className="card run-outcome" aria-labelledby="output-heading" aria-busy={loading}>
    <h2 id="output-heading">Latest Output</h2>
    {loading ? <p role="status">Loading authoritative output…</p> : output ? <>
      <h3>{states[output.state]}</h3>
      {output.proposal && <section aria-label="Proposed action">
        <p className="eyebrow">Proposal — not an execution receipt</p>
        <p>{output.proposal.action.replaceAll("_", " ")} (version {output.proposal.version})</p>
        {output.proposal.amount !== null && <p>{output.proposal.currency ?? ""} {output.proposal.amount}</p>}
      </section>}
      {output.verified_actions.length > 0 && <section aria-label="Verified applied actions">
        <h3>Verified applied actions</h3>
        <ul>{output.verified_actions.map((action, index) => <li key={index}>
          {action.type.replaceAll("_", " ")}
          {action.amount !== null && ` — ${action.currency ?? ""} ${action.amount}`}
          {action.quantity !== null && ` — quantity ${action.quantity}`}
        </li>)}</ul>
      </section>}
      {!output.verified_actions.length && <p>No verified execution receipt is available.</p>}
      {output.failure_code && <p className="alert">Failure: {output.failure_code}</p>}
      {output.state === "unavailable" && <p>Authoritative output was not captured for this record.</p>}
    </> : <>
      <p className="eyebrow">Legacy case summary — authoritative output unavailable</p>
      <p>{legacySummary}</p>
      <p className="hint">This summary is not a response transcript or independent evidence of external effects.</p>
    </>}
  </section>;
}
