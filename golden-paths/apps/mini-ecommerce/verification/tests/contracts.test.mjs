import assert from "node:assert/strict";
import test from "node:test";

import {
  assertHistory,
  assertNoStockChange,
  assertNotifications,
  assertSameOrder,
  assertSameCheckout,
  assertSameDecline,
  assertScheduledCadence,
  assertSingleStockDecrement,
  assertStockAdjustment,
  assertBundledProductImageUrl,
  assertSvgResponse,
  catalogAvailability,
  requireLiveTarget,
  writeOnce,
} from "../contracts.mjs";

const history = [
  { from_status: null, to_status: "Accepted", occurred_at: "2026-01-01T00:00:00Z" },
  { from_status: "Accepted", to_status: "Processing", occurred_at: "2026-01-01T00:01:00Z" },
  { from_status: "Processing", to_status: "Scheduled", occurred_at: "2026-01-01T00:02:00Z" },
  { from_status: "Scheduled", to_status: "Delivered", occurred_at: "2026-01-01T00:03:00Z" },
];

test("F7 validates the adjusted product identity, absolute stock and catalog thresholds", () => {
  const product = { id: "p1", stock_qty: 5 };
  assertStockAdjustment(product, 6, { id: "p1", stock_qty: 6 });
  assert.throws(() => assertStockAdjustment(product, 6, { id: "p2", stock_qty: 6 }));
  assert.throws(() => assertStockAdjustment(product, 6, { id: "p1", stock_qty: 5 }));
  assert.throws(() => assertStockAdjustment(product, 1_000_001, { id: "p1", stock_qty: 1_000_001 }));
  assert.equal(catalogAvailability(0), "Out of stock");
  assert.equal(catalogAvailability(1), "Only 1 left");
  assert.equal(catalogAvailability(5), "Only 5 left");
  assert.equal(catalogAvailability(6), "6 available");
  assert.throws(() => catalogAvailability(-1));
  assert.throws(() => catalogAvailability(1.5));
});

test("N7 binds bundled SVG paths to the frontend origin and approved filename range", () => {
  assert.equal(
    assertBundledProductImageUrl("https://shop.example.invalid", "/products/demo-001.svg").href,
    "https://shop.example.invalid/products/demo-001.svg",
  );
  assert.equal(
    assertBundledProductImageUrl("https://shop.example.invalid", "/products/demo-020.svg").href,
    "https://shop.example.invalid/products/demo-020.svg",
  );
  for (const url of [
    "https://cdn.example.invalid/products/demo-001.svg",
    "/api/v1/products/p1/image",
    "/products/demo-000.svg",
    "/products/demo-021.svg",
    "/products/demo-001.png",
    "/products/demo-001.svg?token=x",
  ]) {
    assert.throws(() => assertBundledProductImageUrl("https://shop.example.invalid", url));
  }
});

test("N7 requires an anonymous 200 SVG response with valid SVG markup", () => {
  const headers = {
    "content-type": "image/svg+xml",
    "x-content-type-options": "nosniff",
    "cache-control": "public, max-age=3600",
    expires: "Wed, 21 Dec 2026 12:00:00 GMT",
  };
  const validSvg = '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 400 300"><title>Demo</title></svg>';
  assertSvgResponse({ status: () => 200, headers: () => headers }, validSvg);
  assert.throws(() => assertSvgResponse({ status: () => 404, headers: () => headers }, validSvg));
  assert.throws(() => assertSvgResponse({
    status: () => 200, headers: () => ({ ...headers, "content-type": "text/html" }),
  }, validSvg));
  assert.throws(() => assertSvgResponse({ status: () => 200, headers: () => headers }, "<html>not an svg</html>"));
  assert.throws(() => assertSvgResponse({ status: () => 200, headers: () => headers }, `<!-- XML preface -->${validSvg}`));
  assert.throws(() => assertSvgResponse({ status: () => 200, headers: () => headers }, validSvg.replace("</svg>", "<script></script></svg>")));
  assert.throws(() => assertSvgResponse({ status: () => 200, headers: () => headers }, `${validSvg}${" ".repeat(4096)}`));
});

test("N7 accepts the shipped accessible SVG title with an id attribute", () => {
  const headers = {
    "content-type": "image/svg+xml",
    "x-content-type-options": "nosniff",
    "cache-control": "max-age=3600",
    expires: "Wed, 21 Dec 2026 12:00:00 GMT",
  };
  const svg = '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 400 300" role="img" aria-labelledby="t"><title id="t">Wireless headphones</title></svg>';
  assertSvgResponse({ status: () => 200, headers: () => headers }, svg);
});

test("F8 requires each state once in order, not a delivered-only proxy", () => {
  assertHistory(history, { complete: true });
  assertHistory(history.slice(0, 2));
  assert.throws(() => assertHistory(history.slice(1), { complete: true }));
  assert.throws(() => assertHistory([...history, history[3]]));
  assert.throws(() => assertHistory([history[0], history[2]]));
  assert.throws(() => assertHistory(history.slice(0, 2), { complete: true }));
});

test("F8 rejects broken history linkage and event timestamps", () => {
  assert.throws(() => assertHistory([{ ...history[0], occurred_at: "invalid" }]));
  assert.throws(() => assertHistory([history[0], { ...history[1], from_status: "Scheduled" }]));
  assert.throws(() => assertHistory([history[0], { ...history[1], occurred_at: "invalid" }]));
  assert.throws(() => assertHistory([history[0], { ...history[1], occurred_at: "2025-01-01" }]));
});

test("F8 disallows two transitions inside a single scheduler tick", () => {
  assertScheduledCadence(history, 60);
  assert.throws(() => assertScheduledCadence([
    history[0], history[1], { ...history[2], occurred_at: "2026-01-01T00:01:30Z" },
  ], 60));
});

test("F8 notification assertion rejects duplicate and missing effects", () => {
  const notifications = history.map((event) => ({
    order_id: "synthetic-order",
    event_key: `fulfillment:synthetic-order:${event.to_status}`,
  }));
  assertNotifications(notifications, "synthetic-order", history);
  assert.throws(() => assertNotifications(notifications.slice(1), "synthetic-order", history));
  assert.throws(() => assertNotifications([...notifications, notifications[1]], "synthetic-order", history));
  assert.throws(() => assertNotifications([
    ...notifications.slice(0, 3),
    { order_id: "synthetic-order", event_key: "wrong-key" },
  ], "synthetic-order", history));
});

test("F3/F4 compare inventory without relying on list order", () => {
  const before = [{ id: "p1", stock_qty: 5 }, { id: "p2", stock_qty: 7 }];
  assertNoStockChange(before, [...before].reverse());
  assert.throws(() => assertNoStockChange(before, [{ id: "p1", stock_qty: 4 }, before[1]]));
});

test("F2/F5 require exactly one stock deduction, including unrelated products", () => {
  const before = [{ id: "p1", stock_qty: 5 }, { id: "p2", stock_qty: 7 }];
  const items = [{ product_id: "p1", quantity: 2 }];
  assertSingleStockDecrement(before, [{ id: "p1", stock_qty: 3 }, before[1]], items);
  assert.throws(() => assertSingleStockDecrement(before, [{ id: "p1", stock_qty: 1 }, before[1]], items));
  assert.throws(() => assertSingleStockDecrement(before, [{ id: "p1", stock_qty: 3 }, { id: "p2", stock_qty: 6 }], items));
});

test("F5 replay must preserve order identity and server-computed money", () => {
  const order = { id: "synthetic-order", total_minor: 1250, currency: "USD" };
  assertSameOrder(order, { ...order, status: "Processing" });
  assert.throws(() => assertSameOrder(order, { ...order, id: "other-order" }));
  assert.throws(() => assertSameOrder(order, { ...order, total_minor: 1 }));
  assert.throws(() => assertSameOrder({}, {}));
});

test("F5 replay must preserve payment identity and the original outcome", () => {
  const first = {
    payment_id: "synthetic-payment", order_id: "synthetic-order",
    status: "Accepted", total_minor: 1250, currency: "USD", payment_outcome: "success",
  };
  assertSameCheckout(first, { ...first });
  assert.throws(() => assertSameCheckout(first, { ...first, payment_id: "duplicate-payment" }));
  assert.throws(() => assertSameCheckout(first, { ...first, status: "Processing" }));
});

test("F3/F5 decline replay preserves the same persisted payment without comparing new correlation IDs", () => {
  const first = {
    code: "payment_declined", payment_id: "synthetic-payment", total_minor: 1250,
    currency: "USD", payment_outcome: "decline", correlation_id: "original",
  };
  assertSameDecline(first, { ...first, correlation_id: "replay" });
  assert.throws(() => assertSameDecline(first, { ...first, payment_id: "duplicate-decline" }));
});

test("ambiguous response never retries or turns into a passing fallback", async () => {
  let calls = 0;
  await assert.rejects(writeOnce(async () => {
    calls += 1;
    return { status: () => 503 };
  }), /reconcile/);
  assert.equal(calls, 1);
});

test("ambiguous timeout propagates without resending", async () => {
  let calls = 0;
  await assert.rejects(writeOnce(async () => {
    calls += 1;
    throw new Error("synthetic timeout");
  }), /synthetic timeout/);
  assert.equal(calls, 1);
});

test("deployed acceptance requires authorization and a credential-free HTTPS target", () => {
  const valid = {
    MINI_ECOMMERCE_LIVE_ACCEPTANCE: "approved",
    MINI_ECOMMERCE_BASE_URL: "https://shop.example.invalid",
  };
  assert.equal(requireLiveTarget(valid), valid.MINI_ECOMMERCE_BASE_URL);
  assert.throws(() => requireLiveTarget({ ...valid, MINI_ECOMMERCE_LIVE_ACCEPTANCE: "" }));
  for (const url of ["http://localhost", "https://user:pass@example.invalid", "https://example.invalid?token=x", "https://example.invalid#token", "https://example.invalid/unexpected-prefix"]) {
    assert.throws(() => requireLiveTarget({ ...valid, MINI_ECOMMERCE_BASE_URL: url }));
  }
});
