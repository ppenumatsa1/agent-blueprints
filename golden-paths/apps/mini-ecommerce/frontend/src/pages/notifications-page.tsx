import { useEffect, useRef } from "react";
import { Link } from "react-router";

import { useAccount } from "../auth/auth-context";
import { EmptyState, ErrorNotice, Loading, formatDateTime } from "../components/common";
import { isUnseen, markNotificationsSeen, useSeenAt } from "../hooks/notification-seen";
import { useNotifications } from "../hooks/queries";

export function NotificationsPage() {
  const account = useAccount();
  const notifications = useNotifications();
  const seenAt = useSeenAt(account.id);
  // Keep the "New" marks for this visit even after the items are marked as seen.
  const seenOnArrival = useRef(seenAt);

  useEffect(() => {
    if (notifications.data) markNotificationsSeen(account.id, notifications.data);
  }, [account.id, notifications.data]);

  return (
    <>
      <h1>Notifications</h1>
      {notifications.isPending && <Loading label="Loading notifications" />}
      {notifications.isError && (
        <ErrorNotice error={notifications.error} onRetry={() => void notifications.refetch()} />
      )}
      {notifications.data && notifications.data.length === 0 && (
        <EmptyState title="No notifications yet">
          <p className="muted">Order updates will appear here.</p>
        </EmptyState>
      )}
      {notifications.data && notifications.data.length > 0 && (
        <ul className="notifications" aria-live="polite">
          {notifications.data.map((item) => (
            <li
              key={item.id}
              className="notification"
              data-testid="notification"
              data-order-id={item.order_id ?? undefined}
            >
              <p>
                {isUnseen(item, seenOnArrival.current) && <span className="tag">New</span>}{" "}
                {item.message}
              </p>
              <p className="muted">
                <time dateTime={item.created_at}>{formatDateTime(item.created_at)}</time>
                {item.order_id ? (
                  <>
                    {" · "}
                    <Link to={`/orders/${encodeURIComponent(item.order_id)}`}>View order</Link>
                  </>
                ) : null}
              </p>
            </li>
          ))}
        </ul>
      )}
    </>
  );
}
