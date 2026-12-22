import { NavLink, Outlet } from "react-router";

import { useAccount, useAuth } from "../auth/auth-context";
import { isUnseen, useSeenAt } from "../hooks/notification-seen";
import { useCart, useMe, useNotifications } from "../hooks/queries";

// The visible badge is hidden from the link's accessible name (so links stay "Cart" and
// "Notifications"); the count is exposed as a description instead.
function Badge({ count }: { count: number }) {
  return count > 0 ? (
    <span className="badge" aria-hidden="true">
      {count}
    </span>
  ) : null;
}

function CountDescription({ id, count, label }: { id: string; count: number; label: string }) {
  return count > 0 ? (
    <span id={id} className="visually-hidden">
      {count} {label}
    </span>
  ) : null;
}

export function Layout() {
  const account = useAccount();
  const { signOut } = useAuth();
  const me = useMe();
  const cart = useCart();
  const notifications = useNotifications();
  const seenAt = useSeenAt(account.id);

  const cartCount = cart.data?.items.reduce((sum, item) => sum + item.quantity, 0) ?? 0;
  const unseen = notifications.data?.filter((item) => isUnseen(item, seenAt)).length ?? 0;
  const isAdmin = me.data?.roles.includes("Admin") ?? false;

  return (
    <>
      <a className="skip-link" href="#main">
        Skip to main content
      </a>
      <header className="site-header">
        <div className="site-header__inner">
          <span className="brand">Mini Shop</span>
          <nav aria-label="Main">
            <ul className="nav">
              <li>
                <NavLink to="/" end>
                  Catalog
                </NavLink>
              </li>
              <li>
                <NavLink to="/cart" aria-describedby={cartCount ? "cart-items-count" : undefined}>
                  Cart
                  <Badge count={cartCount} />
                </NavLink>
                <CountDescription id="cart-items-count" count={cartCount} label="items in cart" />
              </li>
              <li>
                <NavLink to="/orders">My orders</NavLink>
              </li>
              <li>
                <NavLink
                  to="/notifications"
                  aria-describedby={unseen ? "new-notifications-count" : undefined}
                >
                  Notifications
                  <Badge count={unseen} />
                </NavLink>
                <CountDescription
                  id="new-notifications-count"
                  count={unseen}
                  label="new notifications"
                />
              </li>
              {isAdmin && (
                <li>
                  <NavLink to="/admin">Admin</NavLink>
                </li>
              )}
            </ul>
          </nav>
          <div className="account">
            <span className="account__name" data-testid="signed-in-user">
              {account.name}
            </span>
            <button type="button" className="button button--quiet" onClick={() => void signOut()}>
              Sign out
            </button>
          </div>
        </div>
      </header>
      <main id="main" className="page">
        <Outlet />
      </main>
    </>
  );
}
