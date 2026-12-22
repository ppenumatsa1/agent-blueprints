import { fireEvent, screen, waitFor, within } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";

import { ApiError } from "../src/api/client";
import { InMemoryApiClient, SEED_PRODUCTS } from "../src/dev/in-memory-client";
import { renderApp } from "./helpers";

const headphones = SEED_PRODUCTS[0]!;
const keyboard = SEED_PRODUCTS[1]!; // 3 in stock
const monitor = SEED_PRODUCTS[3]!; // out of stock

async function card(name: string) {
  const cards = await screen.findAllByTestId("product-card");
  const match = cards.find((element) => within(element).queryByRole("link", { name }));
  if (!match) throw new Error(`No product card for ${name}`);
  return match;
}

async function addToCart(user: ReturnType<typeof renderApp>["user"], name: string, times = 1) {
  for (let count = 0; count < times; count += 1) {
    const button = within(await card(name)).getByRole("button", { name: "Add to cart" });
    await waitFor(() => expect(button).toBeEnabled());
    await user.click(button);
    await within(await card(name)).findByText("Added to cart.");
  }
}

describe("catalog and product detail", () => {
  it("lists products with price and availability, and blocks out-of-stock items", async () => {
    renderApp();

    const headphonesCard = await card(headphones.name);
    expect(within(headphonesCard).getByText("$129.99")).toBeInTheDocument();
    expect(within(headphonesCard).getByText("12 available")).toBeInTheDocument();
    expect(within(await card(keyboard.name)).getByText("Only 3 left")).toBeInTheDocument();

    const monitorCard = await card(monitor.name);
    expect(within(monitorCard).getByText("Out of stock")).toBeInTheDocument();
    expect(within(monitorCard).getByRole("button", { name: "Add to cart" })).toBeDisabled();
  });

  it("filters by search text", async () => {
    const { user } = renderApp();
    await card(headphones.name);

    await user.type(screen.getByLabelText("Search products"), "keyboard");

    expect(screen.getAllByTestId("product-card")).toHaveLength(1);
    await user.clear(screen.getByLabelText("Search products"));
    await user.type(screen.getByLabelText("Search products"), "zzz");
    expect(await screen.findByText("No products match your search")).toBeInTheDocument();
  });

  it("opens product details and adds the chosen quantity", async () => {
    const { user } = renderApp();

    await user.click(await screen.findByRole("link", { name: headphones.name }));
    expect(await screen.findByRole("heading", { name: headphones.name })).toBeInTheDocument();
    expect(screen.getByAltText(headphones.name)).toHaveAttribute("src", "/products/demo-001.svg");
    expect(screen.getByText(`SKU ${headphones.sku}`)).toBeInTheDocument();

    await user.clear(screen.getByLabelText("Quantity"));
    await user.type(screen.getByLabelText("Quantity"), "2");
    await user.click(screen.getByRole("button", { name: "Add to cart" }));

    expect(await screen.findByText("2 already in your cart.")).toBeInTheDocument();
    expect(screen.getByRole("link", { name: "Cart" })).toHaveAccessibleDescription(
      "2 items in cart",
    );
  });

  it("renders each bundled product image directly from its static path", async () => {
    renderApp();

    const image = within(await card(headphones.name)).getByAltText(headphones.name);
    expect(image).toHaveAttribute("src", "/products/demo-001.svg");
    expect(image).toHaveAttribute("data-testid", "product-image");
  });

  it("shows a placeholder when there is no bundled image or it cannot be loaded", async () => {
    const [missing, external, broken] = SEED_PRODUCTS;
    const api = new InMemoryApiClient({
      products: [
        { ...missing!, image_url: null },
        { ...external!, image_url: "https://evil.test/products/demo-001.svg" },
        broken!,
      ],
    });
    renderApp({ api });

    expect(within(await card(missing!.name)).getByText("No image")).toBeInTheDocument();
    expect(within(await card(external!.name)).getByText("No image")).toBeInTheDocument();
    fireEvent.error(within(await card(broken!.name)).getByAltText(broken!.name));
    expect(within(await card(broken!.name)).getByText("Image unavailable")).toBeInTheDocument();
  });
});

describe("cart", () => {
  it("shows server totals and supports quantity changes within stock, and removal", async () => {
    const { user } = renderApp();
    await addToCart(user, keyboard.name, 3);

    await user.click(screen.getByRole("link", { name: "Cart" }));
    expect(await screen.findByTestId("cart-total")).toHaveTextContent("$269.97");
    const increase = screen.getByRole("button", { name: `Increase quantity of ${keyboard.name}` });
    expect(increase).toBeDisabled(); // only 3 in stock

    await user.click(screen.getByRole("button", { name: `Decrease quantity of ${keyboard.name}` }));
    await waitFor(() => expect(screen.getByTestId("cart-total")).toHaveTextContent("$179.98"));

    await user.click(screen.getByRole("button", { name: `Remove ${keyboard.name}` }));
    expect(await screen.findByText("Your cart is empty")).toBeInTheDocument();
  });

  it("surfaces a rejected quantity change without losing the cart", async () => {
    const api = new InMemoryApiClient();
    const { user } = renderApp({ api });
    await addToCart(user, headphones.name);
    await user.click(screen.getByRole("link", { name: "Cart" }));
    await screen.findByTestId("cart-total");

    vi.spyOn(api, "setCartItem").mockRejectedValueOnce(
      new ApiError(409, "insufficient_stock", "Only 1 left.", "corr-7"),
    );
    await user.click(
      screen.getByRole("button", { name: `Increase quantity of ${headphones.name}` }),
    );

    expect(await screen.findByRole("alert")).toHaveTextContent("Only 1 left.");
    expect(screen.getByRole("alert")).toHaveTextContent("Reference: corr-7");
    expect(screen.getByTestId("cart-total")).toHaveTextContent("$129.99");
  });
});

describe("checkout", () => {
  async function startCheckout(api = new InMemoryApiClient()) {
    const view = renderApp({ api });
    await addToCart(view.user, headphones.name);
    await view.user.click(screen.getByRole("link", { name: "Cart" }));
    await view.user.click(await screen.findByRole("link", { name: "Checkout" }));
    await screen.findByRole("button", { name: "Place order" });
    return view;
  }

  it("confirms one order, empties the cart, and reduces availability", async () => {
    const { user } = await startCheckout();
    expect(screen.getByLabelText("Payment scenario")).toHaveValue("success");

    await user.click(screen.getByRole("button", { name: "Place order" }));

    const confirmation = await screen.findByTestId("order-confirmation");
    const orderId = within(confirmation).getByTestId("order-id").textContent ?? "";
    expect(orderId).toMatch(/^[0-9a-f-]{36}$/);
    expect(confirmation).toHaveTextContent("$129.99");

    await user.click(screen.getByRole("link", { name: "My orders" }));
    const rows = await screen.findAllByTestId("order-row");
    expect(rows).toHaveLength(1);
    expect(within(rows[0]!).getByRole("link", { name: orderId })).toBeInTheDocument();
    expect(within(rows[0]!).getByTestId("order-status")).toHaveTextContent("Accepted");

    await user.click(screen.getByRole("link", { name: "Catalog" }));
    expect(
      await within(await card(headphones.name)).findByText("11 available"),
    ).toBeInTheDocument();
    expect(screen.getByRole("link", { name: "Cart" })).not.toHaveAccessibleDescription();
  });

  it("explains a declined payment and leaves the cart and stock untouched", async () => {
    const { user, api } = await startCheckout();
    await user.selectOptions(screen.getByLabelText("Payment scenario"), "decline");

    await user.click(screen.getByRole("button", { name: "Place order" }));

    expect(await screen.findByTestId("payment-declined")).toHaveTextContent(
      "No order was created and your cart is unchanged.",
    );
    expect(screen.queryByTestId("order-confirmation")).not.toBeInTheDocument();
    expect(screen.getByTestId("cart-total")).toHaveTextContent("$129.99");
    expect(await api.listOrders()).toHaveLength(0);
    expect((await api.getProduct(headphones.id)).stock_qty).toBe(headphones.stock_qty);
  });

  it("shows the server's message when checkout is rejected for stock", async () => {
    const api = new InMemoryApiClient();
    const { user } = await startCheckout(api);
    vi.spyOn(api, "checkout").mockRejectedValueOnce(
      new ApiError(409, "insufficient_stock", "Not enough stock for Noise-cancelling headphones."),
    );

    await user.click(screen.getByRole("button", { name: "Place order" }));

    expect(await screen.findByRole("alert")).toHaveTextContent("Not enough stock");
    expect(screen.getByRole("button", { name: "Place order" })).toBeEnabled();
  });

  it("retries after an unknown outcome with the same idempotency key, creating a single order", async () => {
    const api = new InMemoryApiClient();
    const { user } = await startCheckout(api);
    const checkout = vi.spyOn(api, "checkout");
    checkout.mockRejectedValueOnce(
      new ApiError(0, "network_error", "The service could not be reached."),
    );

    await user.click(screen.getByRole("button", { name: "Place order" }));
    expect(await screen.findByText(/same request key is reused/)).toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: "Place order" }));
    await screen.findByTestId("order-confirmation");

    const keys = checkout.mock.calls.map(([input]) => input.idempotencyKey);
    expect(keys).toHaveLength(2);
    expect(keys[1]).toBe(keys[0]);
    expect(await api.listOrders()).toHaveLength(1);
  });

  it("uses a fresh key for a new attempt after a definitive decline", async () => {
    const api = new InMemoryApiClient();
    const { user } = await startCheckout(api);
    const checkout = vi.spyOn(api, "checkout");
    await user.selectOptions(screen.getByLabelText("Payment scenario"), "decline");

    await user.click(screen.getByRole("button", { name: "Place order" }));
    await screen.findByTestId("payment-declined");
    await user.click(screen.getByRole("button", { name: "Place order" }));
    await waitFor(() => expect(checkout).toHaveBeenCalledTimes(2));

    const keys = checkout.mock.calls.map(([input]) => input.idempotencyKey);
    expect(keys[1]).not.toBe(keys[0]);
  });
});
