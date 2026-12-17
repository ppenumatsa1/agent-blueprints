import { useEffect, useRef, useState } from "react";

import type {
  StudioHistoryItem,
  StudioHistoryPage,
  WorkflowClient,
  WorkflowHistoryItem,
  WorkflowHistoryPage,
  WorkflowStatus,
} from "../api";
import { abortableRead, studioReadTimeoutMs } from "../abortable-read";
import { decisionLabel } from "../decision-label";
import type { WorkflowStudioProfile } from "../studio-profile";

const pageSize = 20;
type HistoryItem = WorkflowHistoryItem | StudioHistoryItem;
function historyDecision(item: HistoryItem): string {
  return decisionLabel(
    { status: item.status, decision: item.decision ?? "pending" },
    "approval_required" in item ? (item.approval_required ?? undefined) : undefined,
    "approval_required" in item,
  );
}
const statuses: Array<WorkflowStatus | "all"> = [
  "all",
  "created",
  "pending",
  "approved",
  "rejected",
  "completed",
  "failed",
];

export interface HistorySidebarProps {
  profile: WorkflowStudioProfile;
  client: WorkflowClient;
  selectedId: string | null;
  refreshKey?: number;
  disabled?: boolean;
  onSelect(id: string): void;
}

export function HistorySidebar({
  profile,
  client,
  selectedId,
  refreshKey = 0,
  disabled = false,
  onSelect,
}: HistorySidebarProps) {
  const [status, setStatus] = useState<WorkflowStatus | "all">("all");
  const [search, setSearch] = useState("");
  const [items, setItems] = useState<HistoryItem[]>([]);
  const [cursor, setCursor] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);
  const [loadingMore, setLoadingMore] = useState(false);
  const [error, setError] = useState(false);
  const [retry, setRetry] = useState(0);
  const [loadedStatus, setLoadedStatus] = useState<WorkflowStatus | "all">("all");
  const generation = useRef(0);
  const loadMoreRequest = useRef<AbortController | null>(null);
  const stale = loadedStatus !== status;
  const query = search.trim().toLocaleLowerCase();
  const visibleItems = items.filter((item) =>
    `${item.id} ${item.status} ${"execution_complete" in item && item.status === "completed" && !item.execution_complete ? "recovering" : ""} ${historyDecision(item)} ${"input_summary" in item ? item.input_summary : ""}`
      .toLocaleLowerCase()
      .includes(query),
  );

  useEffect(() => {
    const requestGeneration = ++generation.current;
    let active = true;
    const request = new AbortController();
    const timeout = setTimeout(() => request.abort(), studioReadTimeoutMs);
    setItems([]);
    setCursor(null);
    setLoading(true);
    setLoadingMore(false);
    setError(false);
    setLoadedStatus(status);
    const readHistory =
      profile.studio && client.studioHistory
        ? client.studioHistory.bind(client)
        : client.listHistory.bind(client);
    void abortableRead<StudioHistoryPage | WorkflowHistoryPage>(
      readHistory({
        ...(status === "all" ? {} : { status }),
        limit: pageSize,
        signal: request.signal,
      }),
      request.signal,
    )
      .then((page) => {
        if (active && generation.current === requestGeneration) {
          setItems(page.items);
          setCursor(page.next_cursor);
        }
      })
      .catch(() => {
        if (active && generation.current === requestGeneration) setError(true);
      })
      .finally(() => {
        clearTimeout(timeout);
        if (active && generation.current === requestGeneration) setLoading(false);
      });
    return () => {
      active = false;
      generation.current += 1;
      clearTimeout(timeout);
      request.abort();
      loadMoreRequest.current?.abort();
    };
  }, [client, status, refreshKey, profile.studio, retry]);

  async function loadMore() {
    if (!cursor || loadingMore) return;
    const requestGeneration = generation.current;
    const request = new AbortController();
    loadMoreRequest.current = request;
    const timeout = setTimeout(() => request.abort(), studioReadTimeoutMs);
    setLoadingMore(true);
    try {
      const readHistory =
        profile.studio && client.studioHistory
          ? client.studioHistory.bind(client)
          : client.listHistory.bind(client);
      const page = await abortableRead<StudioHistoryPage | WorkflowHistoryPage>(
        readHistory({
          ...(status === "all" ? {} : { status }),
          limit: pageSize,
          cursor,
          signal: request.signal,
        }),
        request.signal,
      );
      if (generation.current === requestGeneration) {
        setItems((current) => {
          const merged = new Map(current.map((item) => [item.id, item]));
          for (const item of page.items) merged.set(item.id, item);
          return [...merged.values()];
        });
        setCursor(page.next_cursor);
      }
    } catch {
      if (generation.current === requestGeneration) setError(true);
    } finally {
      clearTimeout(timeout);
      if (loadMoreRequest.current === request) loadMoreRequest.current = null;
      if (generation.current === requestGeneration) setLoadingMore(false);
    }
  }

  return (
    <aside
      className="card history-sidebar"
      aria-labelledby="history-heading"
      aria-busy={loading || loadingMore}
    >
      <div className="history-heading">
        <h2 id="history-heading" tabIndex={-1}>
          {profile.history.heading}
        </h2>
      </div>
      <label htmlFor="history-status">Filter by status</label>
      <select
        id="history-status"
        value={status}
        disabled={disabled}
        onChange={(event) => setStatus(event.target.value as WorkflowStatus | "all")}
      >
        {statuses.map((value) => (
          <option key={value} value={value}>
            {value === "all" ? "All statuses" : value}
          </option>
        ))}
      </select>
      <label htmlFor="history-search">Search loaded history</label>
      <input
        id="history-search"
        type="search"
        value={search}
        disabled={disabled}
        onChange={(event) => setSearch(event.target.value)}
      />
      <p className="hint">
        Search covers loaded items only; load more to search additional history.
      </p>
      <p className="hint">
        Times are browser-local (
        {Intl.DateTimeFormat().resolvedOptions().timeZone || "time zone unavailable"}).
      </p>
      {(loading || stale) && <p role="status">{profile.history.loading}</p>}
      {!loading && !stale && error && (
        <div className="alert" role="alert">
          <p>{profile.history.error}</p>
          <button
            type="button"
            className="secondary"
            disabled={disabled}
            onClick={() => setRetry((value) => value + 1)}
          >
            Retry history
          </button>
        </div>
      )}
      {!loading && !stale && !error && items.length === 0 && <p>{profile.history.empty}</p>}
      {!loading && !stale && !error && items.length > 0 && visibleItems.length === 0 && (
        <p>No matching loaded workflows.</p>
      )}
      {!loading && !stale && !error && visibleItems.length > 0 && (
        <ul className="history-list">
          {visibleItems.map((item) => {
            const itemStatus =
              "execution_complete" in item &&
              item.status === "completed" &&
              !item.execution_complete
                ? "recovering"
                : item.status;
            return (
              <li key={item.id}>
                <button
                  type="button"
                  className={`history-item${selectedId === item.id ? " selected" : ""}`}
                  aria-pressed={selectedId === item.id}
                  disabled={disabled}
                  onClick={() => onSelect(item.id)}
                >
                  <span className="history-item-heading">
                    <strong className={`status-badge status-${itemStatus}`}>{itemStatus}</strong>
                    <time dateTime={item.updated_at}>
                      {new Intl.DateTimeFormat(undefined, {
                        dateStyle: "medium",
                        timeStyle: "short",
                      }).format(new Date(item.updated_at))}
                    </time>
                  </span>
                  {"input_summary" in item && item.input_summary && (
                    <span className="history-input-summary">{item.input_summary}</span>
                  )}
                  <span className="history-item-decision">Decision: {historyDecision(item)}</span>
                  <span className="identifier" title={item.id} translate="no">
                    {item.id}
                  </span>
                </button>
              </li>
            );
          })}
        </ul>
      )}
      {!loading && !stale && !error && cursor && (
        <button
          className="secondary"
          type="button"
          disabled={loadingMore || disabled}
          onClick={() => void loadMore()}
        >
          {loadingMore ? profile.history.loading : profile.history.loadMore}
        </button>
      )}
    </aside>
  );
}
