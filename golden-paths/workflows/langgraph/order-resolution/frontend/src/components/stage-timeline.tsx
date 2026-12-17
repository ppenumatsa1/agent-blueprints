import { useEffect, useEffectEvent, useId, useState } from "react";
import { WorkflowClientError, type StepEvent, type StepsPage } from "../api";
import { LegacyActivityTimeline, type ActivityTimelineProps } from "./activity-timeline";
import { abortableRead } from "../abortable-read";
import {
  compareStepEvents,
  observationElapsedMilliseconds,
  stageInstanceKey,
} from "../observation-time";
import { workflowStageLabels } from "../workflow-stages";

const time = new Intl.DateTimeFormat(undefined, { dateStyle: "medium", timeStyle: "medium" });
export function StageTimeline({
  caseId,
  client,
  profile,
  refreshKey = 0,
  onAuthorizationDenied,
}: ActivityTimelineProps) {
  const headingId = useId();
  const [events, setEvents] = useState<StepEvent[]>([]);
  const [completeness, setCompleteness] = useState<StepsPage["completeness"]>("incomplete");
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [loadedId, setLoadedId] = useState(caseId);
  const [connection, setConnection] = useState("Polling");
  const [visible, setVisible] = useState(20);
  const [lifecycleRefresh, setLifecycleRefresh] = useState(0);
  // React 19.2: access the latest shell callback without restarting stream/read effects.
  const notifyDenied = useEffectEvent(() => onAuthorizationDenied?.());
  useEffect(() => {
    const controller = new AbortController();
    let scan: AbortController | undefined;
    let timer: ReturnType<typeof setTimeout>;
    let active = true;
    let scanning = false;
    let nextScanAt = 0;
    setEvents([]);
    setLoading(true);
    setError("");
    setLoadedId(caseId);
    setVisible(20);
    setCompleteness("incomplete");
    function deny(reason: unknown): boolean {
      if (!(reason instanceof WorkflowClientError && reason.authorizationFailure)) return false;
      setEvents([]);
      setError("Step observations are no longer authorized.");
      setConnection("Unavailable");
      setLoading(false);
      controller.abort();
      scan?.abort();
      notifyDenied();
      return true;
    }
    async function refresh() {
      if (!active || controller.signal.aborted || scanning || Date.now() < nextScanAt) return;
      scanning = true;
      scan = new AbortController();
      const currentScan = scan;
      const timeout = setTimeout(() => currentScan.abort(), 60_000);
      const snapshot = new Map<string, StepEvent>();
      const cursors = new Set<string>();
      let cursor: string | null = null;
      let capture: StepsPage["completeness"] = "complete";
      try {
        // Start at null each time: observation-time cursors are not commit watermarks.
        for (let pageNumber = 0; pageNumber < 50; pageNumber++) {
          const page: StepsPage = await abortableRead(
            client.steps!(caseId, {
              limit: 100,
              ...(cursor ? { cursor } : {}),
              signal: currentScan.signal,
            }),
            currentScan.signal,
          );
          if (currentScan.signal.aborted || !active || controller.signal.aborted) return;
          for (const event of page.items) snapshot.set(event.event_id, event);
          if (page.completeness !== "complete") capture = page.completeness;
          cursor = page.next_cursor;
          if (!cursor) break;
          if (cursors.has(cursor))
            throw new WorkflowClientError("Step pagination did not advance.");
          cursors.add(cursor);
          if (pageNumber === 49)
            throw new WorkflowClientError("Step snapshot exceeds reconciliation limits.");
        }
        if (active && !controller.signal.aborted && !currentScan.signal.aborted) {
          setEvents((previous) => {
            const merged = new Map(previous.map((event) => [event.event_id, event]));
            for (const event of snapshot.values()) merged.set(event.event_id, event);
            return [...merged.values()].sort(compareStepEvents);
          });
          setCompleteness(capture);
          if (capture === "legacy_lifecycle_only") setLifecycleRefresh((value) => value + 1);
          setError("");
        }
      } catch (reason) {
        if (active && !controller.signal.aborted && !deny(reason)) {
          setCompleteness("incomplete");
          setError(
            "Step observations are incomplete or unavailable. No missing stages have been inferred.",
          );
        }
      } finally {
        clearTimeout(timeout);
        scanning = false;
        nextScanAt = Date.now() + 15_000;
        if (active && !controller.signal.aborted) {
          setLoading(false);
          timer = setTimeout(() => void refresh(), 15_000);
        }
      }
    }
    void refresh();
    setConnection(
      client.activityStream && profile.capabilities.liveActivity
        ? "Connecting to refresh signals"
        : "Polling",
    );
    async function watch() {
      if (!client.activityStream || !profile.capabilities.liveActivity) return;
      try {
        await client.activityStream(
          caseId,
          controller.signal,
          () => {
            if (!active || controller.signal.aborted) return;
            setConnection("Live stream (refresh signals)");
            void refresh();
          },
          () => {
            if (active && !controller.signal.aborted)
              setConnection("Live stream (refresh signals)");
          },
        );
      } catch (reason) {
        if (active && !controller.signal.aborted && deny(reason)) return;
      }
      if (active && !controller.signal.aborted) setConnection("Polling (stream unavailable)");
    }
    void watch();
    return () => {
      active = false;
      controller.abort();
      scan?.abort();
      clearTimeout(timer);
    };
  }, [caseId, client, refreshKey, profile.capabilities.liveActivity]);

  if (
    !loading &&
    loadedId === caseId &&
    completeness === "legacy_lifecycle_only" &&
    !events.length &&
    !error
  ) {
    return (
      <div>
        <p className="hint">Legacy lifecycle only: no stage observations were captured.</p>
        <p className="hint">
          Studio owns live refresh; the lifecycle snapshot updates after each authorized
          reconciliation.
        </p>
        <LegacyActivityTimeline
          caseId={caseId}
          client={client}
          profile={{ ...profile, capabilities: { ...profile.capabilities, liveActivity: false } }}
          refreshKey={lifecycleRefresh}
          refreshStatus={connection}
          onAuthorizationDenied={onAuthorizationDenied}
        />
      </div>
    );
  }
  const groups = new Map<string, StepEvent[]>();
  for (const event of events) {
    const key = stageInstanceKey(event);
    const items = groups.get(key) ?? [];
    items.push(event);
    groups.set(key, items);
  }
  const cards = [...groups.entries()];
  const stale = loadedId !== caseId;
  return (
    <section className="activity-timeline" aria-labelledby={headingId} aria-busy={loading}>
      <div className="history-heading">
        <h3 id={headingId}>{profile.history.activityHeading}</h3>
        <p className="connection-badge" role="status">
          Activity: {connection}
        </p>
      </div>
      <p className="hint">
        Actual stage observations only. Streaming signals trigger reads; stage data is not pushed.
      </p>
      {(loading || stale) && <p role="status">Loading stage observations…</p>}
      {error && (
        <p role="alert" className="alert">
          {error}
        </p>
      )}
      {!loading && !stale && (
        <p className="hint">
          {completeness === "complete"
            ? "Producer capture complete."
            : "Timeline incomplete: stage capture or delivery is not complete."}{" "}
          Event times use your browser’s time zone.
        </p>
      )}
      {!loading && !stale && !events.length && <p>No stage observations captured.</p>}
      {!stale && (
        <ol className="stage-list" aria-label="Actual workflow stages">
          {cards.slice(0, visible).map(([key, items]) => {
            const start = items.find((event) => event.state === "started");
            const terminal = [...items].reverse().find((event) => event.state !== "started");
            const last = terminal ?? items[items.length - 1];
            const duration =
              start && terminal
                ? observationElapsedMilliseconds(start.created_at, terminal.created_at)
                : null;
            return (
              <li className={`stage-card stage-${last.state}`} key={key}>
                <h4>
                  {workflowStageLabels[last.stage]}{" "}
                  <span className="status-badge">{last.state}</span>
                </h4>
                <p className="hint">
                  Phase: {last.phase}
                  {duration !== null && duration >= 0 && ` · Observed duration: ${duration} ms`}
                </p>
                <ul>
                  {items.map((event) => (
                    <li key={event.event_id}>
                      <strong>{event.state}</strong>{" "}
                      <time dateTime={event.created_at}>
                        {time.format(new Date(event.created_at))}
                      </time>
                      {event.error_type && <p className="alert">Error type: {event.error_type}</p>}
                    </li>
                  ))}
                </ul>
                {last.trace_id && (
                  <details>
                    <summary>Trace identifiers</summary>
                    <p className="identifier">Trace: {last.trace_id}</p>
                    <p className="identifier">Span: {last.span_id}</p>
                  </details>
                )}
              </li>
            );
          })}
        </ol>
      )}
      {visible < cards.length && (
        <button
          type="button"
          className="secondary"
          onClick={() => setVisible((value) => value + 20)}
        >
          Show more loaded stages
        </button>
      )}
      {!loading && !stale && !error && (
        <div className="lifecycle-audit">
          <p className="hint">
            Lifecycle audit records are separate from stage observations. Refresh the workspace to
            update this snapshot.
          </p>
          <LegacyActivityTimeline
            caseId={caseId}
            client={client}
            refreshKey={refreshKey}
            onAuthorizationDenied={onAuthorizationDenied}
            profile={{
              ...profile,
              capabilities: { ...profile.capabilities, liveActivity: false },
              history: { ...profile.history, activityHeading: "Lifecycle audit" },
            }}
          />
        </div>
      )}
    </section>
  );
}
