import { useEffect, useEffectEvent, useId, useRef, useState } from "react";

import { WorkflowClientError, type WorkflowActivityItem, type WorkflowClient } from "../api";
import type { WorkflowStudioProfile } from "../studio-profile";
import { DurableEventTimeline } from "./durable-event-timeline";
import { StageTimeline } from "./stage-timeline";

const pageSize = 20;
const reconcileIntervalMs = 15_000;
const maxSnapshotPages = 50;
const eventTime = new Intl.DateTimeFormat(undefined, { dateStyle: "medium", timeStyle: "medium" });
type Connection = "connecting" | "live" | "reconnecting" | "polling" | "unavailable";
const connectionLabel: Record<Connection, string> = {
  connecting: "Connecting",
  live: "Live stream (refresh signals)",
  reconnecting: "Reconnecting",
  polling: "Polling",
  unavailable: "Unavailable",
};

class SnapshotLimitError extends Error {}

export interface ActivityTimelineProps {
  caseId: string;
  client: WorkflowClient;
  profile: WorkflowStudioProfile;
  refreshKey?: number;
  onAuthorizationDenied?(): void;
  onWorkflowChange?(): void;
  /** Status from an external single live owner that refreshes this audit snapshot. */
  refreshStatus?: string;
}

export function ActivityTimeline(props: ActivityTimelineProps) {
  if (props.profile.durableEvents && props.client.events && props.client.eventStream) {
    return <DurableEventTimeline {...props} />;
  }
  return props.profile.studio && props.client.steps ? (
    <StageTimeline {...props} />
  ) : (
    <LegacyActivityTimeline {...props} />
  );
}

export function LegacyActivityTimeline({
  caseId,
  client,
  profile,
  refreshKey = 0,
  onAuthorizationDenied,
  refreshStatus,
}: ActivityTimelineProps) {
  const headingId = useId();
  const notifyDenied = useEffectEvent(() => onAuthorizationDenied?.());
  const [items, setItems] = useState<WorkflowActivityItem[]>([]);
  const [cursor, setCursor] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);
  const [loadingMore, setLoadingMore] = useState(false);
  const [error, setError] = useState<"history" | "limit" | false>(false);
  const [loadedCaseId, setLoadedCaseId] = useState(caseId);
  const [snapshotComplete, setSnapshotComplete] = useState(false);
  const [visibleCount, setVisibleCount] = useState(pageSize);
  const [connection, setConnection] = useState<Connection>("connecting");
  const generation = useRef(0);
  const ready = useRef(false);
  const loadingMoreRef = useRef(false);
  const loadMoreController = useRef<AbortController | null>(null);
  const pageRevision = useRef(0);
  const stale = loadedCaseId !== caseId;

  useEffect(() => {
    const requestGeneration = ++generation.current;
    let active = true;
    const controller = new AbortController();
    loadMoreController.current?.abort();
    loadingMoreRef.current = false;
    ready.current = false;
    setItems([]);
    setCursor(null);
    setSnapshotComplete(false);
    setVisibleCount(pageSize);
    setLoading(true);
    setLoadingMore(false);
    setError(false);
    setLoadedCaseId(caseId);
    void client
      .activity(caseId, { limit: pageSize, signal: controller.signal })
      .then((page) => {
        if (active && generation.current === requestGeneration) {
          setItems(page.items);
          setCursor(page.next_cursor);
        }
      })
      .catch((reason: unknown) => {
        if (active && generation.current === requestGeneration) {
          setError("history");
          if (reason instanceof WorkflowClientError && reason.authorizationFailure) notifyDenied();
        }
      })
      .finally(() => {
        if (active && generation.current === requestGeneration) {
          ready.current = true;
          setLoading(false);
        }
      });
    return () => {
      active = false;
      controller.abort();
      loadMoreController.current?.abort();
    };
  }, [caseId, client, refreshKey]);

  useEffect(() => {
    if (!profile.capabilities.liveActivity) return;
    const controller = new AbortController();
    setConnection(client.activityStream ? "connecting" : "polling");
    const requestGeneration = generation.current;
    let scan: AbortController | null = null;
    let pending = false;
    let timer: ReturnType<typeof setTimeout> | undefined;
    let scanTimer: ReturnType<typeof setTimeout> | undefined;
    let nextScanAt = 0;

    function accessFailure(reason: unknown) {
      if (reason instanceof WorkflowClientError && reason.authorizationFailure) {
        setItems([]);
        setCursor(null);
        setError("history");
        setConnection("unavailable");
        controller.abort();
        scan?.abort();
        notifyDenied();
        return true;
      }
      return false;
    }

    function requestReconcile() {
      if (controller.signal.aborted || !ready.current) return;
      pending = true;
      if (scan || loadingMoreRef.current || scanTimer) return;
      const delay = Math.max(0, nextScanAt - Date.now());
      if (delay) {
        scanTimer = setTimeout(() => {
          scanTimer = undefined;
          requestReconcile();
        }, delay);
        return;
      }
      pending = false;
      void reconcile();
    }

    async function reconcile() {
      if (controller.signal.aborted || !ready.current) return;
      if (scan || loadingMoreRef.current) {
        pending = true;
        return;
      }
      nextScanAt = Date.now() + reconcileIntervalMs;
      scan = new AbortController();
      const currentScan = scan;
      const currentRevision = pageRevision.current;
      const timeout = setTimeout(() => currentScan.abort(), 60_000);
      const items: WorkflowActivityItem[] = [];
      const seen = new Set<string>();
      let next: string | null = null;
      try {
        for (let pageNumber = 0; pageNumber < maxSnapshotPages; pageNumber += 1) {
          const page = await client.activity(caseId, {
            limit: 100,
            ...(next ? { cursor: next } : {}),
            signal: currentScan.signal,
          });
          items.push(...page.items);
          next = page.next_cursor;
          if (!next) {
            if (
              !controller.signal.aborted &&
              !currentScan.signal.aborted &&
              generation.current === requestGeneration &&
              pageRevision.current === currentRevision
            ) {
              setItems(items);
              setCursor(null);
              setSnapshotComplete(true);
              setError(false);
            } else if (pageRevision.current !== currentRevision) {
              pending = true;
            }
            return;
          }
          if (seen.has(next)) throw new WorkflowClientError("Activity pagination did not advance.");
          seen.add(next);
        }
        throw new SnapshotLimitError();
      } catch (reason) {
        if (!controller.signal.aborted) {
          if (!accessFailure(reason)) {
            setError(
              reason instanceof SnapshotLimitError || currentScan.signal.aborted
                ? "limit"
                : "history",
            );
          }
        }
      } finally {
        clearTimeout(timeout);
        scan = null;
        if (pending && !controller.signal.aborted) {
          requestReconcile();
        }
      }
    }

    function pause(milliseconds: number): Promise<void> {
      return new Promise((resolve) => {
        const finish = () => {
          clearTimeout(timer);
          controller.signal.removeEventListener("abort", finish);
          resolve();
        };
        timer = setTimeout(finish, milliseconds);
        controller.signal.addEventListener("abort", finish, { once: true });
      });
    }

    async function watch() {
      let failures = 0;
      while (client.activityStream && failures < 3 && !controller.signal.aborted) {
        let refreshed = false;
        const startedAt = Date.now();
        try {
          await client.activityStream!(
            caseId,
            controller.signal,
            () => {
              if (controller.signal.aborted) return;
              refreshed = true;
              setConnection("live");
              requestReconcile();
            },
            () => {
              if (!controller.signal.aborted) setConnection("live");
            },
          );
        } catch (reason) {
          if (controller.signal.aborted || accessFailure(reason)) return;
        }
        if (!controller.signal.aborted) {
          if (refreshed && Date.now() - startedAt >= 20_000) failures = 0;
          else failures += 1;
          requestReconcile();
          setConnection("reconnecting");
          await pause(1000 * Math.max(failures, 1));
        }
      }
      if (!controller.signal.aborted) setConnection("polling");
      while (!controller.signal.aborted) {
        requestReconcile();
        await pause(10_000);
      }
    }
    void watch();
    return () => {
      controller.abort();
      scan?.abort();
      clearTimeout(timer);
      clearTimeout(scanTimer);
    };
  }, [caseId, client, profile.capabilities.liveActivity, refreshKey]);

  async function loadMore() {
    if (snapshotComplete) {
      setVisibleCount((count) => count + pageSize);
      return;
    }
    if (!cursor || loadingMore) return;
    const requestGeneration = generation.current;
    const controller = new AbortController();
    loadMoreController.current = controller;
    pageRevision.current += 1;
    loadingMoreRef.current = true;
    setLoadingMore(true);
    try {
      const page = await client.activity(caseId, {
        limit: pageSize,
        cursor,
        signal: controller.signal,
      });
      if (generation.current === requestGeneration) {
        setItems((current) => [...current, ...page.items]);
        setCursor(page.next_cursor);
        setVisibleCount((count) => count + pageSize);
      }
    } catch (reason) {
      if (generation.current === requestGeneration) {
        setError("history");
        if (reason instanceof WorkflowClientError && reason.authorizationFailure)
          onAuthorizationDenied?.();
      }
    } finally {
      if (loadMoreController.current === controller) {
        loadingMoreRef.current = false;
        loadMoreController.current = null;
      }
      if (generation.current === requestGeneration) setLoadingMore(false);
    }
  }

  const mode = stale ? "connecting" : connection;
  return (
    <section
      className="activity-timeline"
      aria-labelledby={headingId}
      aria-busy={loading || loadingMore}
    >
      <div className="history-heading">
        <h3 id={headingId}>{profile.history.activityHeading}</h3>
        <p className={`connection-badge connection-${mode}`} role="status">
          Activity:{" "}
          {refreshStatus ??
            (profile.capabilities.liveActivity ? connectionLabel[mode] : "Manual refresh")}
        </p>
      </div>
      <p className="hint">
        Activity may not include every workflow event. Event times are shown in your browser’s time
        zone.
      </p>
      {!loading && !stale && !error && items.length > 0 && (
        <p className="activity-count">
          Showing {Math.min(items.length, visibleCount)} of {items.length} loaded events
        </p>
      )}
      {(loading || stale) && <p role="status">{profile.history.loading}</p>}
      {!loading && !stale && error && (
        <p className="alert" role="alert">
          {error === "limit"
            ? "Live activity exceeds the reconciliation limits. Review this case using another authorized method."
            : profile.history.error}
        </p>
      )}
      {!loading && !stale && !error && items.length === 0 && <p>{profile.history.activityEmpty}</p>}
      {!loading &&
        !stale &&
        !error &&
        (cursor || (snapshotComplete && visibleCount < items.length)) && (
          <p role="status">
            Activity history is incomplete; load more to review additional events.
          </p>
        )}
      {!loading && !stale && !error && items.length > 0 && (
        <ol className="activity-list" aria-label={profile.history.activityHeading}>
          {items.slice(0, visibleCount).map((item, index) => (
            <li className="activity-event" key={`${item.type}:${item.created_at}:${index}`}>
              <span className="activity-marker" aria-hidden="true" />
              <div className="activity-event-content">
                <strong>{profile.history.events[item.type]}</strong>
                <time dateTime={item.created_at}>
                  {eventTime.format(new Date(item.created_at))}
                </time>
              </div>
            </li>
          ))}
        </ol>
      )}
      {!loading &&
        !stale &&
        !error &&
        (cursor || (snapshotComplete && visibleCount < items.length)) && (
          <button
            className="secondary"
            type="button"
            disabled={loadingMore}
            onClick={() => void loadMore()}
          >
            {loadingMore ? profile.history.loading : profile.history.loadMore}
          </button>
        )}
    </section>
  );
}
