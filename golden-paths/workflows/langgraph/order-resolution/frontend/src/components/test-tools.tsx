import { useEffect, useRef, useState } from "react";
import {
  WorkflowClientError,
  type IsolatedCase,
  type IsolatedCatalog,
  type IsolatedResult,
  type WorkflowClient,
} from "../api";
import type { StudioUseCase, StudioUseCaseCatalog } from "../studio-profile";
import { abortableRead } from "../abortable-read";

interface TestToolsProps {
  catalog?: StudioUseCaseCatalog;
  client: WorkflowClient;
  disabled: boolean;
  onLoad(input: StudioUseCase): void;
  demo?: {
    cases: readonly StudioUseCase[];
    runs: Readonly<Partial<Record<string, string | null>>>;
    starting: string | null;
    error: string;
    start(cases: readonly StudioUseCase[]): void;
    open(caseId: string): void;
  };
}
type Result = { result: IsolatedResult } | { error: string };
const statusLabel = { passed: "Rules passed", failed: "Rules failed", not_covered: "Not covered" };

export function TestTools({ catalog, client, disabled, onLoad, demo }: TestToolsProps) {
  const [open, setOpen] = useState(false);
  const [fixtures, setFixtures] = useState<IsolatedCatalog | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");
  const [running, setRunning] = useState<string | null>(null);
  const [results, setResults] = useState<Record<string, Result>>({});
  const [selected, setSelected] = useState<string | null>(null);
  const generation = useRef(0);
  const runController = useRef<AbortController | null>(null);
  const inFlight = useRef(false);
  useEffect(() => {
    setFixtures(null);
    setResults({});
    setSelected(null);
    setError("");
  }, [client]);
  useEffect(() => {
    const current = ++generation.current;
    setRunning(null);
    inFlight.current = false;
    if (!open || !client.isolatedCatalog) {
      setLoading(false);
      return;
    }
    const controller = new AbortController();
    setLoading(true);
    setError("");
    const timer = setTimeout(() => controller.abort(), 15_000);
    void abortableRead(client.isolatedCatalog({ signal: controller.signal }), controller.signal)
      .then((value) => {
        if (!controller.signal.aborted && generation.current === current) setFixtures(value);
      })
      .catch((reason: unknown) => {
        if (generation.current === current) {
          setFixtures(null);
          if (reason instanceof WorkflowClientError && reason.authorizationFailure) {
            setResults({});
            setSelected(null);
            setError("Isolated tests are no longer authorized.");
          } else {
            setError("Isolated test fixtures are unavailable. No new checks have run.");
          }
        }
      })
      .finally(() => {
        clearTimeout(timer);
        if (generation.current === current) setLoading(false);
      });
    return () => {
      controller.abort();
      runController.current?.abort();
    };
  }, [open, client]);
  useEffect(() => () => runController.current?.abort(), []);

  const fallback = catalog?.status === "available" ? catalog.cases : [];
  const cases = fixtures?.status === "available" ? fixtures.cases : fallback;
  const available =
    open && !loading && !error && fixtures?.status === "available" && !!client.runIsolatedCase;
  const startsDisabled = disabled || !!running || !!demo?.starting;
  async function execute(items: IsolatedCase[]) {
    if (!available || inFlight.current || startsDisabled) return;
    inFlight.current = true;
    const current = generation.current;
    const controller = new AbortController();
    runController.current = controller;
    setError("");
    setSelected(null);
    setResults((values) => {
      const next = { ...values };
      for (const item of items) delete next[item.id];
      return next;
    });
    try {
      // Sequential by design: a timeout/denial stops the batch, never converts it to success.
      for (const item of items) {
        if (controller.signal.aborted || generation.current !== current) break;
        setRunning(item.id);
        setResults((values) => {
          const next = { ...values };
          delete next[item.id];
          return next;
        });
        if (!item.runnable) {
          setResults((values) => ({
            ...values,
            [item.id]: {
              result: {
                schema_version: "workflow-isolated-test-result/1",
                case_id: item.id,
                mode: "isolated",
                scope: "proposal_rules",
                status: "not_covered",
                checks: [],
                not_covered: item.not_covered,
                error_type: null,
              },
            },
          }));
          continue;
        }
        const timer = setTimeout(() => controller.abort(), 30_000);
        try {
          const result = await abortableRead(
            client.runIsolatedCase!(item.id, { signal: controller.signal }),
            controller.signal,
          );
          if (controller.signal.aborted)
            throw new WorkflowClientError("The isolated check was cancelled or timed out.");
          if (result.case_id !== item.id)
            throw new WorkflowClientError("Mismatched isolated result.");
          if (generation.current === current)
            setResults((values) => ({ ...values, [item.id]: { result } }));
        } catch (reason) {
          if (generation.current === current) {
            if (reason instanceof WorkflowClientError && reason.authorizationFailure) {
              setFixtures(null);
              setResults({});
              setSelected(null);
              setError("Isolated tests are no longer authorized.");
            } else {
              setResults((values) => ({
                ...values,
                [item.id]: {
                  error: "Check unavailable, cancelled or timed out. No passing result.",
                },
              }));
            }
          }
          break;
        } finally {
          clearTimeout(timer);
        }
      }
    } finally {
      if (generation.current === current) setRunning(null);
      inFlight.current = false;
    }
  }

  const viewed = selected ? results[selected] : undefined;
  return (
    <details
      className="card test-tools"
      id="test-tools"
      onToggle={(event) => setOpen(event.currentTarget.open)}
    >
      <summary>Test Tools</summary>
      {demo && demo.cases.length > 0 && (
        <section aria-labelledby="demo-heading">
          <h3 id="demo-heading">Interactive demo workflows</h3>
          <p className="hint">
            Start fresh synthetic workflows. Open and review cases as soon as they appear, even
            while the next case is starting. Replay, worker interruption, and assigned-reviewer
            denial are not demo workflows.
          </p>
          <button
            type="button"
            disabled={startsDisabled || demo.cases.every((item) => item.id in demo.runs)}
            onClick={() => demo.start(demo.cases)}
          >
            Start all demo cases
          </button>
          {demo.starting && (
            <p role="status">Starting {demo.starting}… You can open and review started cases.</p>
          )}
          {demo.error && (
            <p className="alert" role="alert">
              {demo.error}
            </p>
          )}
          <ul className="test-case-list demo-case-list" aria-label="Interactive demo cases">
            {demo.cases.map((item) => {
              const caseId = demo.runs[item.id];
              return (
                <li key={item.id}>
                  <strong>
                    {item.id}: {item.title}
                  </strong>
                  {caseId ? (
                    <button type="button" disabled={disabled} onClick={() => demo.open(caseId)}>
                      Open demo {item.id}
                    </button>
                  ) : caseId === null ? (
                    <p role="status">
                      Start not confirmed. Check Workflow history before retrying.
                    </p>
                  ) : (
                    <button
                      type="button"
                      disabled={startsDisabled}
                      onClick={() => demo.start([item])}
                    >
                      Start demo {item.id}
                    </button>
                  )}
                </li>
              );
            })}
          </ul>
        </section>
      )}
      <h3>Isolated rule checks</h3>
      <p className="hint">
        Isolated proposal rules only. These do not submit workflows, make review decisions, or prove
        live Foundry execution, external effects or native HITL.
      </p>
      {loading && <p role="status">Loading isolated fixtures…</p>}
      {error && (
        <p role="alert" className="alert">
          {error}
        </p>
      )}
      {!available && !loading && (
        <p role="status">
          Runner unavailable.{" "}
          {Object.keys(results).length
            ? "Previous isolated results are retained; no new checks have run."
            : "No checks have run."}
        </p>
      )}
      <button
        type="button"
        disabled={!available || startsDisabled}
        onClick={() => void execute(fixtures?.cases ?? [])}
      >
        Run all
      </button>
      {running && <p role="status">Running isolated rules: {running}</p>}
      {cases.length === 0 ? (
        <p>Test inputs are unavailable.</p>
      ) : (
        <ul className="test-case-list" aria-label="Synthetic test inputs">
          {cases.map((item) => {
            const fixture = fixtures?.cases.find((candidate) => candidate.id === item.id);
            const value = results[item.id];
            return (
              <li key={item.id}>
                <strong>
                  {item.id}: {item.title}
                </strong>
                {fixture && <p className="hint">Not covered: {fixture.not_covered.join("; ")}</p>}
                {!fixture && (
                  <p>Expected/observed checks unavailable until the runner is connected.</p>
                )}
                {fixture && (
                  <details>
                    <summary>Expected rule checks</summary>
                    <pre>{JSON.stringify(fixture.expected, null, 2)}</pre>
                  </details>
                )}
                <div className="actions">
                  <button
                    type="button"
                    className="secondary"
                    disabled={disabled || !!running}
                    onClick={() => onLoad(item)}
                    aria-label={`Load input ${item.id}`}
                  >
                    Load input
                  </button>
                  <button
                    type="button"
                    disabled={!available || !fixture?.runnable || startsDisabled}
                    aria-label={`Run case ${item.id}`}
                    onClick={() => fixture && void execute([fixture])}
                  >
                    Run case
                  </button>
                  {value && (
                    <button
                      type="button"
                      className="secondary"
                      onClick={() => setSelected(item.id)}
                      aria-label={`View result ${item.id}`}
                    >
                      View result
                    </button>
                  )}
                </div>
                {fixture && !fixture.runnable && (
                  <p className="hint">
                    Not covered — integration-only scenario; execution disabled.
                  </p>
                )}
                {fixture?.runnable && !value && running !== item.id && (
                  <p className="hint">Not run.</p>
                )}
                {value && (
                  <p
                    role="status"
                    className={
                      "result" in value
                        ? `status-badge test-status-${value.result.status}`
                        : "alert"
                    }
                  >
                    {"result" in value ? statusLabel[value.result.status] : value.error}
                  </p>
                )}
              </li>
            );
          })}
        </ul>
      )}
      {viewed && (
        <section className="test-result-panel" aria-labelledby="isolated-result-heading">
          <h3 id="isolated-result-heading">Isolated result: {selected}</h3>
          {"error" in viewed ? (
            <p role="alert">{viewed.error}</p>
          ) : (
            <>
              <p>
                {statusLabel[viewed.result.status]} — proposal rules only, not a full scenario pass.
              </p>
              {viewed.result.error_type && <p className="alert">{viewed.result.error_type}</p>}
              <ul className="test-case-list">
                {viewed.result.checks.map((check, index) => (
                  <li key={`${check.name}:${index}`}>
                    <strong>
                      {check.name}: {check.passed ? "Match" : "Mismatch"}
                    </strong>
                    <p>Expected</p>
                    <pre>{JSON.stringify(check.expected, null, 2)}</pre>
                    <p>Observed</p>
                    <pre>{JSON.stringify(check.observed, null, 2)}</pre>
                  </li>
                ))}
              </ul>
              <p>Not covered: {viewed.result.not_covered.join("; ")}</p>
            </>
          )}
        </section>
      )}
      <p className="hint">
        Loading only prepares a draft. Test results never enter workflow history or Latest Output.
      </p>
    </details>
  );
}
