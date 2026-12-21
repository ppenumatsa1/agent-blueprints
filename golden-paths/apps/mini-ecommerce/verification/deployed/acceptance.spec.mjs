import assert from "node:assert/strict";
import { randomUUID } from "node:crypto";
import { expect, test } from "@playwright/test";

import {
  addItem, arrayResponse, checkout, clearCart, jsonResponse, labels, signIn,
} from "../browser-client.mjs";
import {
  assertBundledProductImageUrl, assertHistory, assertNoStockChange, assertNotifications,
  assertSameOrder, assertSameCheckout, assertSameDecline, assertScheduledCadence,
  assertSingleStockDecrement, assertStockAdjustment, assertSvgResponse, catalogAvailability,
  requireLiveTarget, writeOnce,
} from "../contracts.mjs";

test.beforeEach(() => {
  requireLiveTarget(process.env);
});

async function products(client) {
  return arrayResponse(await jsonResponse(await client.call("/api/v1/products")));
}

async function ownOrders(client) {
  return arrayResponse(await jsonResponse(await client.call("/api/v1/orders")));
}

async function notifications(client) {
  return arrayResponse(await jsonResponse(await client.call("/api/v1/notifications")));
}

async function assertConsistentOrderNotifications(client, orderId) {
  for (let attempt = 0; attempt < 3; attempt += 1) {
    const before = await jsonResponse(await client.call(`/api/v1/orders/${encodeURIComponent(orderId)}`));
    const observed = await notifications(client);
    const after = await jsonResponse(await client.call(`/api/v1/orders/${encodeURIComponent(orderId)}`));
    if (JSON.stringify(before.history) === JSON.stringify(after.history)) {
      assertHistory(after.history);
      assertNotifications(observed, orderId, after.history);
      return;
    }
  }
  throw new Error("Order changed during every bounded read-only snapshot; no consistent notification claim made");
}

async function createOrder(client) {
  await clearCart(client);
  const product = (await products(client)).find((item) => item.stock_qty >= 1);
  assert.ok(product, "Seeded synthetic stock required");
  await jsonResponse(await addItem(client, product.id));
  const result = await jsonResponse(await checkout(client, "success", randomUUID()), [201]);
  assert.ok(result.order_id, "Expected checkout order_id");
  return jsonResponse(await client.call(`/api/v1/orders/${encodeURIComponent(result.order_id)}`));
}

test("F1-F5/N6: Alice full UI checkout, exact replay and deterministic negatives", async ({ browser }) => {
  const alice = await signIn(browser, "alice");
  try {
    await clearCart(alice);
    const before = await products(alice);
    assert.ok(before.length >= 20, "Expected approximately 20 seeded products");
    const product = before.find((item) => item.stock_qty >= 3 && item.stock_qty < 100);
    assert.ok(product, "Synthetic product with 3..99 units required for valid-quantity insufficient-stock test");

    await alice.page.getByRole("link", { name: labels.catalog, exact: true }).click();
    const card = alice.page.getByTestId("product-card").filter({
      has: alice.page.getByRole("link", { name: product.name, exact: true }),
    });
    await card.getByRole("button", { name: labels.addToCart, exact: true }).click();
    await expect(alice.page.getByRole("status").filter({ hasText: "Added to cart." })).toBeVisible();
    await expect(alice.page.getByRole("link", { name: labels.cart, exact: true })).toBeVisible();
    let cart = await jsonResponse(await alice.call("/api/v1/cart"));
    assert.equal(cart.items.find((item) => item.product_id === product.id)?.quantity, 1);

    await alice.page.getByRole("link", { name: labels.cart, exact: true }).click();
    const updatedCart = alice.page.waitForResponse(
      (response) => new URL(response.url()).pathname === `/api/v1/cart/items/${product.id}` && response.request().method() === "PUT",
    );
    await alice.page.getByTestId("cart-item").filter({ hasText: product.name })
      .getByRole("button", { name: `Increase quantity of ${product.name}`, exact: true }).click();
    await jsonResponse(await updatedCart);
    cart = await jsonResponse(await alice.call("/api/v1/cart"));
    assert.equal(cart.subtotal_minor, product.price_minor * 2);
    assert.equal(cart.total_minor, product.price_minor * 2);
    assert.equal(cart.currency, product.currency);
    await expect(alice.page.getByTestId("cart-total")).toContainText(
      new Intl.NumberFormat("en-US", { style: "currency", currency: cart.currency }).format(cart.total_minor / 100),
    );
    const extra = before.find((item) => item.id !== product.id && item.stock_qty > 0);
    assert.ok(extra, "Second product required to exercise removal");
    await alice.page.getByRole("link", { name: labels.catalog, exact: true }).click();
    await alice.page.getByTestId("product-card").filter({
      has: alice.page.getByRole("link", { name: extra.name, exact: true }),
    })
      .getByRole("button", { name: labels.addToCart, exact: true }).click();
    await expect(alice.page.getByRole("status").filter({ hasText: "Added to cart." })).toBeVisible();
    await alice.page.getByRole("link", { name: labels.cart, exact: true }).click();
    const removed = alice.page.waitForResponse(
      (response) => new URL(response.url()).pathname === `/api/v1/cart/items/${extra.id}` && response.request().method() === "DELETE",
    );
    await alice.page.getByTestId("cart-item").filter({ hasText: extra.name })
      .getByRole("button", { name: `Remove ${extra.name}`, exact: true }).click();
    await jsonResponse(await removed);
    assert.equal((await jsonResponse(await alice.call("/api/v1/cart"))).items.length, 1);

    await alice.page.getByRole("link", { name: labels.checkout, exact: true }).click();
    await alice.page.getByLabel(labels.paymentScenario, { exact: true }).selectOption("success");
    const acceptedResponse = alice.page.waitForResponse(
      (response) => new URL(response.url()).pathname === "/api/v1/checkout" && response.request().method() === "POST",
    );
    await alice.page.getByRole("button", { name: labels.placeOrder, exact: true }).click();
    const accepted = await acceptedResponse;
    const checkoutResult = await jsonResponse(accepted, [201]);
    const order = await jsonResponse(await alice.call(`/api/v1/orders/${encodeURIComponent(checkoutResult.order_id)}`));
    const key = accepted.request().headers()["idempotency-key"];
    assert.ok(key, "UI checkout must supply an idempotency key");
    await expect(alice.page.getByTestId("order-confirmation")).toContainText(order.id);

    const replayResponse = await checkout(alice, "success", key);
    assert.equal(replayResponse.headers()["x-idempotent-replay"], "true");
    const replay = await jsonResponse(replayResponse, [201]);
    assertSameCheckout(checkoutResult, replay);
    assertSameOrder(order, { ...replay, id: replay.order_id });
    const orders = await ownOrders(alice);
    assert.equal(orders.filter((item) => item.id === order.id).length, 1);
    assertSingleStockDecrement(before, await products(alice), [{ product_id: product.id, quantity: 2 }]);
    await assertConsistentOrderNotifications(alice, order.id);
    assert.equal((await checkout(alice, "decline", key)).status(), 409);

    await jsonResponse(await addItem(alice, product.id));
    const negativeStock = await products(alice);
    const negativeOrders = await ownOrders(alice);
    await alice.page.getByRole("link", { name: labels.cart, exact: true }).click();
    await alice.page.getByRole("link", { name: labels.checkout, exact: true }).click();
    await alice.page.getByLabel(labels.paymentScenario, { exact: true }).selectOption("decline");
    const declineResponse = alice.page.waitForResponse(
      (response) => new URL(response.url()).pathname === "/api/v1/checkout" && response.request().method() === "POST",
    );
    await alice.page.getByRole("button", { name: labels.placeOrder, exact: true }).click();
    const decline = await declineResponse;
    assert.equal(decline.status(), 402, "Expected typed deterministic decline");
    const actualDeclineKey = decline.request().headers()["idempotency-key"];
    assert.ok(actualDeclineKey, "UI decline must supply an idempotency key");
    const declinedReplay = await checkout(alice, "decline", actualDeclineKey);
    assert.equal(declinedReplay.status(), decline.status());
    assert.equal(declinedReplay.headers()["x-idempotent-replay"], "true");
    assertSameDecline(await decline.json(), await declinedReplay.json());
    assert.equal((await ownOrders(alice)).length, negativeOrders.length);
    assertNoStockChange(negativeStock, await products(alice));

    for (const invalid of [0, -1, 1.5]) {
      const response = await addItem(alice, product.id, invalid);
      assert.equal(response.status(), 422, "Invalid quantity must be rejected");
      assertNoStockChange(negativeStock, await products(alice));
    }
    const currentStock = negativeStock.find((item) => item.id === product.id).stock_qty;
    const excessive = await addItem(alice, product.id, currentStock + 1);
    if (excessive.status() === 200) {
      assert.equal((await checkout(alice, "success", randomUUID())).status(), 409);
    } else {
      assert.ok([409, 422].includes(excessive.status()), "Expected typed insufficient-stock rejection");
    }
    assert.equal((await ownOrders(alice)).length, negativeOrders.length);
    assertNoStockChange(negativeStock, await products(alice));
  } finally {
    await alice.context.close();
  }
});

test("F6/N2: genuine Alice/Bob isolation and all Customer admin denials", async ({ browser }) => {
  const clients = [];
  try {
    const alice = await signIn(browser, "alice"); clients.push(alice);
    const bob = await signIn(browser, "bob"); clients.push(bob);
    assert.notEqual(alice.profileId, bob.profileId, "Distinct genuine Customer profiles required");
    const aOrder = await createOrder(alice);
    const bOrder = await createOrder(bob);
    for (const [actor, foreignOrder] of [[alice, bOrder], [bob, aOrder]]) {
      const denied = await actor.call(`/api/v1/orders/${encodeURIComponent(foreignOrder.id)}`);
      assert.equal(denied.status(), 404, "Foreign order must not be readable or disclosed");
      assert.ok(!(await ownOrders(actor)).some((item) => item.id === foreignOrder.id));
      assert.ok(!(await notifications(actor)).some((item) => item.order_id === foreignOrder.id));
      const before = await products(actor);
      const ownBefore = await ownOrders(actor);
      for (const path of ["/admin/orders", `/admin/orders/${encodeURIComponent(foreignOrder.id)}`, "/admin/inventory"]) {
        assert.equal((await actor.call(`/api/v1${path}`)).status(), 403);
      }
      assert.equal((await actor.call(`/api/v1/admin/products/${encodeURIComponent(before[0].id)}/inventory`, {
        method: "PATCH", data: { quantity: 999, reason: "Synthetic denied acceptance write" },
      })).status(), 403);
      assertNoStockChange(before, await products(actor));
      assert.deepEqual((await ownOrders(actor)).map((item) => item.id).sort(), ownBefore.map((item) => item.id).sort());
    }
  } finally {
    await Promise.all(clients.map((client) => client.context.close()));
  }
});

for (const actor of ["charlie", "dana"]) {
  test(`F6/N2: ${actor} genuine Customer access (identity resolution required)`, async ({ browser }) => {
    assert.ok(process.env[`MINI_ECOMMERCE_${actor.toUpperCase()}_OBJECT_ID`], "Blocked: private expected identity binding is not configured; do not substitute another account");
    const customer = await signIn(browser, actor);
    try {
      await jsonResponse(await customer.call("/api/v1/cart"));
      assert.equal((await customer.call("/api/v1/admin/orders")).status(), 403);
    } finally {
      await customer.context.close();
    }
  });
}

test("F7: ppenumatsa Admin inspects orders and declines, then adjusts stock through UI", async ({ browser }) => {
  const admin = await signIn(browser, "ppenumatsa");
  try {
    const listing = await jsonResponse(await admin.call("/api/v1/admin/orders"));
    arrayResponse(listing.orders);
    arrayResponse(listing.attempts);
    assert.ok(listing.orders.length > 0, "Confirmed successful order fixture required for Admin detail");
    const decline = listing.attempts.find((attempt) => attempt.outcome === "decline" && attempt.order_id === null);
    assert.ok(decline, "Confirmed F3 decline fixture required to verify Admin failed-outcome inspection");
    const inventory = arrayResponse(await jsonResponse(await admin.call("/api/v1/admin/inventory")));
    const product = inventory.find((item) => item.active && Number.isInteger(item.stock_qty) && item.stock_qty >= 0 && item.stock_qty < 1_000_000);
    assert.ok(product, "Active synthetic product with adjustable stock required");
    const order = listing.orders[0];
    const detail = await jsonResponse(await admin.call(`/api/v1/admin/orders/${encodeURIComponent(order.id)}`));
    assert.equal(detail.id, order.id);
    const desired = product.stock_qty + 1;
    const reason = "Synthetic authorized POC acceptance adjustment";

    await admin.page.getByRole("link", { name: labels.admin, exact: true }).click();
    const row = admin.page.getByTestId("admin-order-row").filter({
      has: admin.page.getByRole("link", { name: order.id, exact: true }),
    });
    await expect(row).toBeVisible();
    const declineTotal = new Intl.NumberFormat("en-US", { style: "currency", currency: decline.currency }).format(decline.total_minor / 100);
    const declined = admin.page.locator('[data-testid="payment-attempt-row"][data-outcome="decline"]')
      .filter({ hasText: declineTotal }).first();
    await expect(declined).toBeVisible();
    await expect(declined).toContainText("Declined");
    await expect(declined).toContainText("No order");

    await row.getByRole("link", { name: order.id, exact: true }).click();
    await expect(admin.page.getByRole("heading", { name: `Order ${order.id}`, exact: true })).toBeVisible();
    await expect(admin.page.getByTestId("status-history")).toBeVisible();
    await admin.page.getByRole("link", { name: labels.backToAdmin }).click();

    const inventoryRow = admin.page.locator(`[data-testid="inventory-row"][data-product-id="${product.id}"]`);
    await expect(inventoryRow).toBeVisible();
    await expect(inventoryRow.getByTestId("inventory-stock")).toHaveText(String(product.stock_qty));
    await inventoryRow.getByLabel(labels.stockQuantity, { exact: true }).fill(String(desired));
    await inventoryRow.getByLabel(labels.stockReason, { exact: true }).fill(reason);
    const updateResponse = admin.page.waitForResponse(
      (response) => new URL(response.url()).pathname === `/api/v1/admin/products/${product.id}/inventory`
        && response.request().method() === "PATCH",
      { timeout: 120_000 },
    );
    await inventoryRow.getByRole("button", { name: labels.saveStock, exact: true }).click();
    const updated = await writeOnce(() => updateResponse);
    assert.equal(updated.status(), 200, "Admin inventory update was not confirmed");
    assert.deepEqual(updated.request().postDataJSON(), { quantity: desired, reason });
    assertStockAdjustment(product, desired, await updated.json());
    await expect(inventoryRow.getByRole("status")).toHaveText(`Stock updated to ${desired}.`);
    await expect(inventoryRow.getByTestId("inventory-stock")).toHaveText(String(desired));
    const persistedInventory = arrayResponse(await jsonResponse(await admin.call("/api/v1/admin/inventory")));
    assertStockAdjustment(product, desired, persistedInventory.find((item) => item.id === product.id));
    assertStockAdjustment(product, desired, (await products(admin)).find((item) => item.id === product.id));

    await admin.page.getByRole("link", { name: labels.catalog, exact: true }).click();
    const card = admin.page.getByTestId("product-card").filter({
      has: admin.page.getByRole("link", { name: product.name, exact: true }),
    });
    await expect(card).toBeVisible();
    await expect(card.getByText(catalogAvailability(desired), { exact: true })).toBeVisible();
  } finally {
    await admin.context.close();
  }
});

test("F8-F9: actual scheduled transitions persist through genuine sign-out/sign-in", async ({ browser }) => {
  let alice = await signIn(browser, "alice");
  try {
    const order = await createOrder(alice);
    const intervalSeconds = Number(process.env.MINI_ECOMMERCE_TICK_SECONDS ?? "60");
    assert.ok(Number.isInteger(intervalSeconds) && intervalSeconds > 0 && intervalSeconds <= 120);
    const deadline = Date.now() + (intervalSeconds * 5 + 30) * 1000;
    let delivered;
    while (Date.now() < deadline) {
      const current = await jsonResponse(await alice.call(`/api/v1/orders/${encodeURIComponent(order.id)}`));
      assertHistory(current.history);
      if (current.status === "Delivered") { delivered = current; break; }
      await new Promise((resolve) => setTimeout(resolve, 2_000));
    }
    assert.ok(delivered, "Scheduled delivery deadline exceeded; no public tick endpoint or fabricated transition allowed");
    assertHistory(delivered.history, { complete: true });
    assertScheduledCadence(delivered.history, intervalSeconds);
    assertNotifications(await notifications(alice), order.id, delivered.history);
    await new Promise((resolve) => setTimeout(resolve, (intervalSeconds + 2) * 1000));
    const after = await jsonResponse(await alice.call(`/api/v1/orders/${encodeURIComponent(order.id)}`));
    assert.deepEqual(after.history, delivered.history, "Terminal replay changed status history");
    assertNotifications(await notifications(alice), order.id, delivered.history);
    await alice.page.getByRole("button", { name: labels.signOut, exact: true }).click();
    await alice.page.getByRole("button", { name: labels.signIn, exact: true }).waitFor({ timeout: 120_000 });
    await alice.context.close();
    alice = await signIn(browser, "alice");
    const persisted = await jsonResponse(await alice.call(`/api/v1/orders/${encodeURIComponent(order.id)}`));
    assert.deepEqual(persisted.history, delivered.history);
    assertNotifications(await notifications(alice), order.id, persisted.history);
    await alice.page.getByRole("link", { name: labels.notifications, exact: true }).click();
    await expect(alice.page.locator(`[data-testid="notification"][data-order-id="${order.id}"]`).first()).toBeVisible();
  } finally {
    await alice.context.close();
  }
});

test("N1/N2/N7: deployed entry, API denial checks, and bundled frontend SVGs", async ({ browser, request }) => {
  const base = requireLiveTarget(process.env);
  const api = requireLiveTarget({
    ...process.env,
    MINI_ECOMMERCE_BASE_URL: process.env.MINI_ECOMMERCE_API_ORIGIN ?? base,
  });
  const health = await request.get(`${api}/health/ready`, { maxRedirects: 0, maxRetries: 0, timeout: 120_000 });
  assert.equal(health.status(), 200, "Actual backend DB readiness must pass");
  const anonymous = await request.get(`${api}/api/v1/orders`, { maxRedirects: 0, maxRetries: 0, timeout: 120_000 });
  assert.equal(anonymous.status(), 401);
  const malformed = await request.get(`${api}/api/v1/orders`, {
    headers: { Authorization: "Bearer not-a-token" }, maxRedirects: 0, maxRetries: 0, timeout: 120_000,
  });
  assert.equal(malformed.status(), 401);
  const error = await malformed.json();
  for (const field of ["code", "message", "correlation_id"]) assert.equal(typeof error[field], "string");
  assert.ok(malformed.headers()["x-correlation-id"]);
  const alice = await signIn(browser, "alice");
  try {
    const catalog = await products(alice);
    assert.equal(catalog.length, 20, "Expected twenty seeded synthetic products");
    const imageUrls = catalog.map((product) =>
      assertBundledProductImageUrl(base, product.image_url),
    );
    assert.equal(new Set(imageUrls.map((image) => image.pathname)).size, 20, "Every product must reference its own bundled demo SVG");
    const responses = await Promise.all(imageUrls.map(async (image) => {
      const response = await request.get(image.href, {
        maxRedirects: 0,
        maxRetries: 0,
        timeout: 30_000,
      });
      assertSvgResponse(response, await response.text());
      return response;
    }));
    assert.equal(responses.length, 20);
    const missingAsset = await request.get(new URL("/products/demo-999.svg", base).href, {
      maxRedirects: 0,
      maxRetries: 0,
      timeout: 30_000,
    });
    assert.equal(missingAsset.status(), 404, "Unknown asset must not fall back to SPA HTML");
    assert.doesNotMatch(await missingAsset.text(), /<div\b[^>]*\bid=["']root["']/i);

    await alice.page.getByRole("link", { name: labels.catalog, exact: true }).click();
    const firstCard = alice.page.getByTestId("product-card").first();
    const firstProductName = await firstCard.getByRole("link").innerText();
    const firstProduct = catalog.find((product) => product.name === firstProductName);
    assert.ok(firstProduct, "First catalog card must correspond to a catalog API product");
    const renderedImage = firstCard.locator('img[data-testid="product-image"]');
    await expect(renderedImage).toHaveAttribute("src", firstProduct.image_url);
    await expect.poll(() =>
      renderedImage.evaluate((image) => image.complete && image.naturalWidth > 0),
    ).toBe(true);
  } finally {
    await alice.context.close();
  }
});
