import { useEffect, useEffectEvent, useId, useState } from "react";

import { abortableRead } from "../abortable-read";
import { WorkflowClientError, WorkflowEventCursorError, WorkflowEventsNotFoundError } from "../api";
import {
  isWorkflowEvent,
  isWorkflowEventsPage,
  type WorkflowEvent,
  type WorkflowEventsPage,
} from "../workflow-events";
import { workflowExecutorLabels, workflowStageLabels } from "../workflow-stages";
import { LegacyActivityTimeline, type ActivityTimelineProps } from "./activity-timeline";
import { StageTimeline } from "./stage-timeline";

const pageSize = 100;
const maxEvents = 5_000;
const maxPages = 50;
const eventTime = new Intl.DateTimeFormat(undefined, { dateStyle: "medium", timeStyle: "medium" });
function signature(event: WorkflowEvent): string {
  return JSON.stringify([
    event.case_id,
    event.event_id,
    event.cursor,
    event.type,
    event.recorded_at,
    Object.entries(event.data).sort(([left], [right]) => left.localeCompare(right)),
  ]);
}

function eventText(event: WorkflowEvent): { title: string; state: string; detail: string } {
  switch (event.type) {
    case "case.created":
      return { title: "Case created", state: "created", detail: "Execution not yet confirmed" };
    case "case.status":
      return {
        title: "Case status recorded",
        state: event.data.status,
        detail: `${event.data.execution_complete ? "Execution confirmed" : "Execution not confirmed"}${event.data.failure_code ? ` · ${event.data.failure_code.replaceAll("_", " ")}` : ""}`,
      };
    case "decision.recorded":
      return {
        title: "Review decision recorded",
        state: event.data.decision,
        detail: "The case record remains authoritative.",
      };
    case "decision.denied":
      return {
        title: "Decision authorization denied",
        state: "denied",
        detail:
          "A protected decision request was not authorized; this event is not a recorded decision.",
      };
    case "effect.status":
      return {
        title: "Effect status recorded",
        state: event.data.status,
        detail: `${event.data.action.replaceAll("_", " ")} · proposal version ${event.data.proposal_version}`,
      };
    case "step.observed":
      return {
        title: workflowStageLabels[event.data.stage],
        state: event.data.state,
        detail: `${event.data.phase === "resume" ? "Resume" : "Start"} phase · observed ${eventTime.format(new Date(event.data.observed_at))}`,
      };
    case "executor.observed":
      return {
        title: workflowExecutorLabels[event.data.executor_id],
        state: event.data.state,
        detail: `Application-observed executor callback · ${event.data.phase === "resume" ? "Resume" : "Start"} phase · observed ${eventTime.format(new Date(event.data.observed_at))}`,
      };
    case "tool.observed":
      return {
        title: event.data.tool
          ? `Tool: ${event.data.tool.replaceAll("_", " ")}`
          : event.data.state === "no-call"
            ? "Model turn: no tool call"
            : event.data.state === "denied"
              ? "Model turn: authorization denied"
              : "Model turn: failed",
        state: event.data.state,
        detail: `${event.data.reason ? event.data.reason.replaceAll("_", " ") : "Recorded observation"} · correlation ${event.data.correlation_id}`,
      };
  }
}

export function DurableEventTimeline({
  caseId,
  client,
  profile,
  refreshKey = 0,
  onAuthorizationDenied,
  onWorkflowChange,
}: ActivityTimelineProps) {
  const headingId = useId();
  const notifyDenied = useEffectEvent(() => onAuthorizationDenied?.());
  const notifyChange = useEffectEvent(() => onWorkflowChange?.());
  const [events, setEvents] = useState<WorkflowEvent[]>([]);
  const [loadedId, setLoadedId] = useState(caseId);
  const [loading, setLoading] = useState(true);
  const [connection, setConnection] = useState("Replaying recorded events");
  const [observerMode, setObserverMode] = useState(false);
  const [coverage, setCoverage] = useState<WorkflowEventsPage["history_coverage"]>("since_enabled");
  const [completeness, setCompleteness] =
    useState<WorkflowEventsPage["step_completeness"]>("incomplete");
  const [projectionVersion, setProjectionVersion] = useState<
    WorkflowEvent["schema_version"] | null
  >(null);
  const [visible, setVisible] = useState(20);
  const [fallback, setFallback] = useState(false);
  const [fallbackReason, setFallbackReason] = useState("");
  const [error, setError] = useState("");
  const [showSnapshots, setShowSnapshots] = useState(false);

  useEffect(() => {
    const controller = new AbortController();
    let active = true;
    let cursor: string | null = null;
    let eventVersion: WorkflowEvent["schema_version"] | null = null;
    let collected: WorkflowEvent[] = [];
    let seen = new Map<string, WorkflowEvent>();
    let seenCursors = new Set<string>();
    let resynchronizations = 0;
    let pauseTimer: ReturnType<typeof setTimeout> | undefined;
    setEvents([]);
    setLoadedId(caseId);
    setLoading(true);
    setConnection("Replaying recorded events");
    setObserverMode(false);
    setCoverage("since_enabled");
    setCompleteness("incomplete");
    setProjectionVersion(null);
    setVisible(20);
    setFallback(false);
    setFallbackReason("");
    setError("");
    setShowSnapshots(false);

    function accept(event: WorkflowEvent): boolean {
      if (
        !isWorkflowEvent(event) ||
        event.case_id !== caseId ||
        event.schema_version !== eventVersion
      ) {
        throw new WorkflowEventCursorError();
      }
      const previous = seen.get(event.event_id);
      if (previous) {
        if (previous.cursor !== cursor || signature(previous) !== signature(event))
          throw new WorkflowEventCursorError();
        return false;
      }
      if (seenCursors.has(event.cursor)) throw new WorkflowEventCursorError();
      if (collected.length >= maxEvents)
        throw new WorkflowClientError("The workflow event history exceeds browser limits.");
      seen.set(event.event_id, event);
      seenCursors.add(event.cursor);
      collected.push(event);
      cursor = event.cursor;
      return event.type !== "step.observed" && event.type !== "executor.observed";
    }

    async function replay() {
      for (let count = 0; count < maxPages; count++) {
        const before = cursor;
        const request = new AbortController();
        const cancel = () => request.abort();
        controller.signal.addEventListener("abort", cancel, { once: true });
        const timeout = setTimeout(cancel, 15_000);
        let page: WorkflowEventsPage;
        try {
          page = await abortableRead(
            client.events!(caseId, {
              ...(before ? { after: before } : {}),
              limit: pageSize,
              signal: request.signal,
              ...(eventVersion
                ? {
                    schemaVersion:
                      eventVersion === "workflow-event/1"
                        ? (1 as const)
                        : eventVersion === "workflow-event/2"
                          ? (2 as const)
                          : (3 as const),
                  }
                : {}),
            }),
            request.signal,
          );
        } finally {
          clearTimeout(timeout);
          controller.signal.removeEventListener("abort", cancel);
          request.abort();
        }
        if (!active || controller.signal.aborted) return;
        if (
          !isWorkflowEventsPage(page) ||
          page.case_id !== caseId ||
          (!page.items.length && page.next_cursor !== before)
        )
          throw new WorkflowEventCursorError();
        const pageVersion =
          page.schema_version === "workflow-events/1"
            ? "workflow-event/1"
            : page.schema_version === "workflow-events/2"
              ? "workflow-event/2"
              : "workflow-event/3";
        if (eventVersion !== null && pageVersion !== eventVersion)
          throw new WorkflowEventCursorError();
        eventVersion = pageVersion;
        setProjectionVersion(pageVersion);
        let changed = false;
        for (const event of page.items) changed = accept(event) || changed;
        if (page.next_cursor !== cursor || (page.has_more && cursor === before))
          throw new WorkflowEventCursorError();
        setEvents([...collected]);
        setCoverage(page.history_coverage);
        setCompleteness(page.step_completeness);
        setLoading(false);
        if (changed) notifyChange();
        if (!page.has_more) return;
      }
      throw new WorkflowClientError("The workflow event history exceeds browser limits.");
    }

    function pause(milliseconds: number): Promise<void> {
      return new Promise((resolve) => {
        const finish = () => {
          clearTimeout(pauseTimer);
          controller.signal.removeEventListener("abort", finish);
          resolve();
        };
        pauseTimer = setTimeout(finish, milliseconds);
        controller.signal.addEventListener("abort", finish, { once: true });
        if (controller.signal.aborted) finish();
      });
    }

    async function verifyAndFallback(reason: string) {
      setEvents([]);
      setLoading(true);
      setConnection("Verifying case access");
      notifyChange();
      const verification = new AbortController();
      const stopVerification = () => verification.abort();
      controller.signal.addEventListener("abort", stopVerification, { once: true });
      const timer = setTimeout(stopVerification, 15_000);
      try {
        const record = await abortableRead(
          client.read(caseId, { signal: verification.signal }),
          verification.signal,
        );
        if (!active || controller.signal.aborted || verification.signal.aborted) return;
        if (record.id !== caseId)
          throw new WorkflowClientError("The service returned a mismatched case.");
        setFallbackReason(reason);
        setFallback(true);
      } catch (reason) {
        if (!active || controller.signal.aborted) return;
        setLoading(false);
        setConnection("Unavailable");
        setError(
          "Durable events are unavailable and case access could not be verified. Refresh or reselect the case.",
        );
        if (reason instanceof WorkflowClientError && reason.authorizationFailure) notifyDenied();
      } finally {
        clearTimeout(timer);
        controller.signal.removeEventListener("abort", stopVerification);
        verification.abort();
      }
    }

    async function watch() {
      let failures = 0;
      while (active && !controller.signal.aborted) {
        try {
          await replay();
          if (!active || controller.signal.aborted) return;
          const observing = eventVersion !== "workflow-event/1";
          setObserverMode(observing);
          setConnection(observing ? "Connecting AG-UI observer" : "Connecting to workflow events");
          const startedAt = Date.now();
          const receive = (event: WorkflowEvent) => {
            if (!active || controller.signal.aborted) return;
            const changed = accept(event);
            setEvents([...collected]);
            if (changed) notifyChange();
          };
          const connected = () => {
            if (active && !controller.signal.aborted) {
              setConnection(observing ? "AG-UI observer connected" : "Live workflow events");
            }
          };
          const stream = (
            signal: AbortSignal,
            onEvent: typeof receive,
            onConnected: typeof connected,
          ) =>
            client.eventStream!(
              caseId,
              cursor,
              signal,
              onEvent,
              onConnected,
              eventVersion === "workflow-event/1" ? 1 : eventVersion === "workflow-event/2" ? 2 : 3,
            );
          await abortableRead(
            observing
              ? import("../ag-ui-observer").then(({ observeWorkflowEvents }) =>
                  observeWorkflowEvents(caseId, stream, controller.signal, receive, connected),
                )
              : stream(controller.signal, receive, connected),
            controller.signal,
          );
          if (!active || controller.signal.aborted) return;
          failures = Date.now() - startedAt >= 20_000 ? 0 : failures + 1;
        } catch (reason) {
          if (!active || controller.signal.aborted) return;
          if (reason instanceof WorkflowClientError && reason.authorizationFailure) {
            setEvents([]);
            setLoading(false);
            setConnection("Unavailable");
            setError("Workflow event access is no longer authorized.");
            controller.abort();
            notifyDenied();
            return;
          }
          if (reason instanceof WorkflowEventCursorError) {
            if (resynchronizations < 2) {
              resynchronizations++;
              cursor = null;
              eventVersion = null;
              setProjectionVersion(null);
              collected = [];
              seen = new Map();
              seenCursors = new Set();
              setEvents([]);
              setLoading(true);
              setConnection("Resynchronizing recorded events");
              continue;
            }
            await verifyAndFallback("Recorded workflow events could not be verified.");
            return;
          }
          if (reason instanceof WorkflowEventsNotFoundError) {
            await verifyAndFallback("Durable events are unavailable on this service.");
            return;
          }
          failures++;
        }
        if (failures >= 3) {
          await verifyAndFallback("The durable event stream could not be maintained.");
          return;
        }
        setConnection("Reconnecting to workflow events");
        await pause(failures ? Math.min(1_000 * 2 ** (failures - 1), 4_000) : 250);
      }
    }
    void watch();
    return () => {
      active = false;
      controller.abort();
      clearTimeout(pauseTimer);
    };
  }, [caseId, client, refreshKey]);

  const stale = loadedId !== caseId;
  if (fallback && !stale) {
    const props = { caseId, client, profile, refreshKey, onAuthorizationDenied };
    return (
      <div className="durable-fallback">
        <p className="hint" role="status">
          {fallbackReason} Showing authorized snapshots and their existing refresh mode instead.
        </p>
        {profile.studio && client.steps ? (
          <StageTimeline {...props} />
        ) : (
          <LegacyActivityTimeline {...props} />
        )}
      </div>
    );
  }

  const start = Math.max(0, events.length - visible);
  return (
    <section className="activity-timeline" aria-labelledby={headingId} aria-busy={loading || stale}>
      <div className="history-heading">
        <h3 id={headingId}>{profile.history.activityHeading}</h3>
        <p className="connection-badge" role="status">
          Activity: {stale ? "Replaying recorded events" : connection}
        </p>
      </div>
      <p className="hint">
        Recorded workflow events in durable commit order; Latest Output and approval controls use
        separate authorized reads.
      </p>
      {observerMode && (
        <p className="hint">
          AG-UI observer lifecycle describes this read-only subscription, not workflow execution.
        </p>
      )}
      {(loading || stale) && <p role="status">Loading recorded workflow events…</p>}
      {error && !stale && (
        <p className="alert" role="alert">
          {error}
        </p>
      )}
      {!loading && !stale && !error && (
        <>
          <p className="hint">
            {coverage === "legacy"
              ? "Earlier history predates durable event capture and is not included in this replay."
              : "Replay covers events recorded since durable capture was enabled; earlier or unobserved events are not inferred."}{" "}
            {completeness === "complete"
              ? "Producer reported stage capture complete at last replay."
              : "Stage capture is incomplete or legacy-only at last replay."}{" "}
            Executor callbacks are shown only when recorded; stage completeness does not establish
            executor coverage.
          </p>
          {projectionVersion === "workflow-event/1" && (
            <p className="hint">
              This v1 projection does not include executor callbacks, decision denials or tool
              observations.
            </p>
          )}
          {events.length === 0 ? (
            <p>No workflow events were recorded in this replay.</p>
          ) : (
            <>
              <p className="activity-count">
                Showing {events.length - start} of {events.length} recorded events
              </p>
              {start > 0 && (
                <button
                  className="secondary"
                  type="button"
                  onClick={() => setVisible((value) => value + 20)}
                >
                  Show earlier recorded events
                </button>
              )}
              <ol className="durable-event-list" aria-label="Recorded workflow events">
                {events.slice(start).map((event) => {
                  const presentation = eventText(event);
                  return (
                    <li className="durable-event" key={event.event_id}>
                      <span className="activity-marker" aria-hidden="true" />
                      <div className="durable-event-body">
                        <div className="durable-event-heading">
                          <h4>{presentation.title}</h4>
                          <span className="status-badge">{presentation.state}</span>
                        </div>
                        <p>{presentation.detail}</p>
                        <p className="hint">
                          Recorded{" "}
                          <time dateTime={event.recorded_at}>
                            {eventTime.format(new Date(event.recorded_at))}
                          </time>
                        </p>
                      </div>
                    </li>
                  );
                })}
              </ol>
            </>
          )}
          <details
            className="legacy-snapshots"
            onToggle={(event) => setShowSnapshots(event.currentTarget.open)}
          >
            <summary>Earlier and lifecycle snapshots</summary>
            <p className="hint">
              Snapshots are separate authorized reads and may overlap events above.
            </p>
            {showSnapshots &&
              (profile.studio && client.steps ? (
                <StageTimeline
                  caseId={caseId}
                  client={client}
                  refreshKey={refreshKey}
                  onAuthorizationDenied={onAuthorizationDenied}
                  profile={{
                    ...profile,
                    capabilities: { ...profile.capabilities, liveActivity: false },
                    history: { ...profile.history, activityHeading: "Stage snapshots" },
                  }}
                />
              ) : (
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
              ))}
          </details>
        </>
      )}
    </section>
  );
}
