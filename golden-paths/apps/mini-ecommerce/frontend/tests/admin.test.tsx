import { screen, waitFor, within } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";

import { ApiError } from "../src/api/client";
import { InMemoryApiClient, SEED_PRODUCTS } from "../src/dev/in-memory-client";
import { renderApp } from "./helpers";

const keyboard = SEED_PRODUCTS[1]!; // 3 in stock
const monitor = SEED_PRODUCTS[3]!; // out of stock
const headphones = SEED_PRODUCTS[0]!;

const adminApi = () => new InMemoryApiClient({ roles: ["Customer", "Admin"] });

async function seedOrderAndDecline(api: InMemoryApiClient) {
  await api.setCartItem(headphones.id, 1);
  const order = await api.checkout({ paymentScenario: "success", idempotencyKey: "k-success" });
  await api.setCartItem(keyboard.id, 1);
  await api.checkout({ paymentScenario: "decline", idempotencyKey: "k-decline" }).catch(() => {});
  return order;
}

async function inventoryRow(sku: string) {
  const rows = await screen.findAllByTestId("inventory-row");
  const row = rows.find((element) => element.getAttribute("data-sku") === sku);
  if (!row) throw new Error(`No inventory row for ${sku}`);
  return row;
}

describe("admin orders and payment attempts", () => {
  it("lists orders and declined attempts, and opens an order's detail", async () => {
    const api = adminApi();
    const order = await seedOrderAndDecline(api);
    api.advanceFulfillment();
    const { user } = renderApp({ api });

    await user.click(await screen.findByRole("link", { name: "Admin" }));
    expect(await screen.findByRole("heading", { name: "Admin", level: 1 })).toBeInTheDocument();

    const orderRow = await screen.findByTestId("admin-order-row");
    expect(within(orderRow).getByRole("link", { name: order.order_id })).toBeInTheDocument();
    expect(within(orderRow).getByTestId("order-status")).toHaveTextContent("Processing");

    const attempts = await screen.findAllByTestId("payment-attempt-row");
    expect(attempts.map((row) => row.getAttribute("data-outcome"))).toEqual(["decline", "success"]);
    expect(within(attempts[0]!).getByText("Declined")).toBeInTheDocument();
    expect(within(attempts[0]!).getByText("No order")).toBeInTheDocument();
    expect(within(attempts[1]!).getByRole("link", { name: order.order_id })).toBeInTheDocument();

    await user.click(within(orderRow).getByRole("link", { name: order.order_id }));
    expect(await screen.findByRole("heading", { name: /Order/ })).toHaveTextContent(order.order_id);
    expect(screen.getByTestId("order-status")).toHaveTextContent("Processing");
    expect(within(screen.getByTestId("status-history")).getAllByRole("listitem")).toHaveLength(2);
    expect(screen.getByRole("link", { name: "Back to admin" })).toHaveAttribute("href", "/admin");
  });
});

describe("admin inventory", () => {
  it("adjusts stock with a reason and the catalog reads the new availability back", async () => {
    const api = adminApi();
    const { user } = renderApp({ api, route: "/admin" });

    const row = await inventoryRow(keyboard.sku);
    expect(within(row).getByTestId("inventory-stock")).toHaveTextContent("3");
    const save = within(row).getByRole("button", { name: "Save stock" });
    expect(save).toBeDisabled();

    await user.type(within(row).getByLabelText("Stock quantity"), "7");
    expect(save).toBeDisabled(); // a reason is required
    await user.type(within(row).getByLabelText("Reason"), "Cycle count correction");
    await user.click(save);

    expect(await within(row).findByText("Stock updated to 7.")).toBeInTheDocument();
    await waitFor(() => expect(within(row).getByTestId("inventory-stock")).toHaveTextContent("7"));
    expect((await api.getProduct(keyboard.id)).stock_qty).toBe(7);

    await user.click(screen.getByRole("link", { name: "Catalog" }));
    const cards = await screen.findAllByTestId("product-card");
    const card = cards.find((element) =>
      within(element).queryByRole("link", { name: keyboard.name }),
    );
    expect(within(card!).getByText("7 available")).toBeInTheDocument();
  });

  it("can restock an out-of-stock product so customers can buy it", async () => {
    const api = adminApi();
    const { user } = renderApp({ api, route: "/admin" });

    const row = await inventoryRow(monitor.sku);
    await user.type(within(row).getByLabelText("Stock quantity"), "5");
    await user.type(within(row).getByLabelText("Reason"), "Delivery received");
    await user.click(within(row).getByRole("button", { name: "Save stock" }));
    await within(row).findByText("Stock updated to 5.");

    await user.click(screen.getByRole("link", { name: "Catalog" }));
    const cards = await screen.findAllByTestId("product-card");
    const card = cards.find((element) =>
      within(element).queryByRole("link", { name: monitor.name }),
    );
    await waitFor(() =>
      expect(within(card!).getByRole("button", { name: "Add to cart" })).toBeEnabled(),
    );
  });

  it("rejects invalid input in the form and shows a server rejection", async () => {
    const api = adminApi();
    const { user } = renderApp({ api, route: "/admin" });
    const row = await inventoryRow(keyboard.sku);
    const save = within(row).getByRole("button", { name: "Save stock" });

    await user.type(within(row).getByLabelText("Reason"), "Audit");
    await user.type(within(row).getByLabelText("Stock quantity"), "-1");
    expect(save).toBeDisabled();
    await user.clear(within(row).getByLabelText("Stock quantity"));
    await user.type(within(row).getByLabelText("Stock quantity"), "1000001");
    expect(save).toBeDisabled();

    await user.clear(within(row).getByLabelText("Stock quantity"));
    await user.type(within(row).getByLabelText("Stock quantity"), "4");
    vi.spyOn(api, "adjustInventory").mockRejectedValueOnce(
      new ApiError(422, "validation_error", "The inventory adjustment is invalid.", "corr-22"),
    );
    await user.click(save);

    expect(await within(row).findByRole("alert")).toHaveTextContent(
      "The inventory adjustment is invalid.",
    );
    expect(within(row).getByRole("alert")).toHaveTextContent("Reference: corr-22");
    expect(within(row).getByTestId("inventory-stock")).toHaveTextContent("3");
  });
});

describe("admin access", () => {
  it("shows only an access message when a customer opens the admin page", async () => {
    renderApp({ route: "/admin" });

    expect(await screen.findByRole("alert")).toHaveTextContent("You don't have access to this.");
    expect(screen.queryByTestId("inventory-row")).not.toBeInTheDocument();
    expect(screen.queryByTestId("admin-order-row")).not.toBeInTheDocument();
  });
});
