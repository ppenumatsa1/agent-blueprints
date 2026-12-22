import { screen, waitFor, within } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";

import { ApiError } from "../src/api/client";
import { InMemoryApiClient, SEED_PRODUCTS } from "../src/dev/in-memory-client";
import { renderApp } from "./helpers";

const headphones = SEED_PRODUCTS[0]!;

async function placeOrder(api: InMemoryApiClient) {
  await api.setCartItem(headphones.id, 1);
  return api.checkout({ paymentScenario: "success", idempotencyKey: crypto.randomUUID() });
}

describe("orders", () => {
  it("lists orders and shows detail with status history", async () => {
    const api = new InMemoryApiClient();
    const order = await placeOrder(api);
    api.advanceFulfillment();
    renderApp({ api, route: "/orders" });

    const row = await screen.findByTestId("order-row");
    expect(within(row).getByTestId("order-status")).toHaveTextContent("Processing");

    await within(row).getByRole("link", { name: order.order_id }).click();
    expect(await screen.findByRole("heading", { name: /Order/ })).toHaveTextContent(order.order_id);
    const history = within(await screen.findByTestId("status-history")).getAllByRole("listitem");
    expect(history.map((item) => item.querySelector("strong")?.textContent)).toEqual([
      "Accepted",
      "Processing",
    ]);
    expect(screen.getByRole("list", { name: "Order progress" })).toBeInTheDocument();
  });

  it("refreshes the status while the order is in progress", async () => {
    const api = new InMemoryApiClient();
    const order = await placeOrder(api);
    renderApp({ api, route: `/orders/${order.order_id}`, pollIntervalMs: 30 });
    await waitFor(() => expect(screen.getByTestId("order-status")).toHaveTextContent("Accepted"));

    api.advanceFulfillment();

    await waitFor(() => expect(screen.getByTestId("order-status")).toHaveTextContent("Processing"));
  });

  it("shows not found for an order that is not the caller's", async () => {
    renderApp({ route: "/orders/00000000-0000-4000-8000-0000000000ff" });

    expect(await screen.findByText("Order not found")).toBeInTheDocument();
  });

  it("shows an empty state before the first order", async () => {
    renderApp({ route: "/orders" });

    expect(await screen.findByText("You have no orders yet")).toBeInTheDocument();
  });
});

describe("notifications", () => {
  it("persists across visits, flags new items, and clears the badge once viewed", async () => {
    const api = new InMemoryApiClient();
    await placeOrder(api);
    const { user } = renderApp({ api, pollIntervalMs: 30 });

    const link = await screen.findByRole("link", { name: "Notifications" });
    await waitFor(() => expect(link).toHaveAccessibleDescription("1 new notifications"));

    api.advanceFulfillment();
    await waitFor(() => expect(link).toHaveAccessibleDescription("2 new notifications"));

    await user.click(link);
    const items = await screen.findAllByTestId("notification");
    expect(items).toHaveLength(2);
    expect(items[0]).toHaveTextContent("Your order is now Processing.");
    expect(items[0]).toHaveTextContent("New");
    expect(within(items[1]!).getByRole("link", { name: "View order" })).toBeInTheDocument();
    await waitFor(() => expect(link).not.toHaveAccessibleDescription());
  });

  it("remembers what was seen for the account when the app is reopened", async () => {
    const api = new InMemoryApiClient();
    await placeOrder(api);
    const first = renderApp({ api, route: "/notifications" });
    await screen.findAllByTestId("notification");
    first.unmount();

    renderApp({ api });

    const link = await screen.findByRole("link", { name: "Notifications" });
    await screen.findAllByTestId("product-card");
    expect(link).not.toHaveAccessibleDescription();
  });

  it("shows an empty state and a retryable error", async () => {
    const api = new InMemoryApiClient();
    vi.spyOn(api, "listNotifications").mockRejectedValueOnce(
      new ApiError(503, "unavailable", "Down."),
    );
    const { user } = renderApp({ api, route: "/notifications" });

    expect(
      await screen.findByText("The service is temporarily unavailable. Try again shortly."),
    ).toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: "Try again" }));

    expect(await screen.findByText("No notifications yet")).toBeInTheDocument();
  });
});
