import assert from "node:assert/strict";

export const statusSequence = ["Accepted", "Processing", "Scheduled", "Delivered"];

export function catalogAvailability(quantity) {
  assert.ok(Number.isInteger(quantity) && quantity >= 0, "Invalid stock quantity");
  if (quantity === 0) return "Out of stock";
  if (quantity <= 5) return `Only ${quantity} left`;
  return `${quantity} available`;
}

export function assertStockAdjustment(product, quantity, observed) {
  assert.ok(product && typeof product.id === "string" && product.id, "Missing product identity");
  assert.ok(Number.isInteger(quantity) && quantity >= 0 && quantity <= 1_000_000, "Invalid adjusted stock");
  assert.ok(observed && observed.id === product.id, "Wrong adjusted product");
  assert.equal(observed.stock_qty, quantity, "Adjusted stock differs from requested quantity");
}

export function assertBundledProductImageUrl(frontendOrigin, imageUrl) {
  assert.match(imageUrl, /^\/products\/demo-\d{3}\.svg$/, "Product image URL must be a root-relative demo SVG");
  const expectedOrigin = new URL(frontendOrigin).origin;
  const image = new URL(imageUrl, expectedOrigin);
  assert.equal(image.origin, expectedOrigin, "Product image must be served from the frontend origin");
  assert.match(image.pathname, /^\/products\/demo-\d{3}\.svg$/, "Unexpected bundled product SVG path");
  assert.equal(image.search, "", "Bundled image URL must not contain query parameters");
  assert.equal(image.hash, "", "Bundled image URL must not contain a fragment");
  const number = Number(image.pathname.match(/demo-(\d{3})\.svg$/)?.[1]);
  assert.ok(number >= 1 && number <= 20, "Bundled product SVG index must be 001..020");
  return image;
}

export function assertSvgResponse(response, body) {
  assert.equal(response.status(), 200, "Bundled SVG request must succeed");
  const headers = response.headers();
  assert.ok(
    headers["content-type"]?.toLowerCase().startsWith("image/svg+xml"),
    "Bundled asset must be served as SVG",
  );
  assert.equal(headers["x-content-type-options"]?.toLowerCase(), "nosniff");
  assert.match(headers["cache-control"] ?? "", /(?:^|,)\s*max-age=3600(?:,|$)/i);
  assert.ok(headers.expires, "Bundled assets must have an expiry");
  assert.ok(Buffer.byteLength(body, "utf8") < 4096, "Bundled SVG must be under 4 KB");
  assert.match(body, /^<svg(?:\s|>)/i, "Bundled response must start with SVG markup");
  assert.match(body, /\bxmlns="http:\/\/www\.w3\.org\/2000\/svg"/i);
  assert.match(body, /\bviewBox="0 0 400 300"/);
  assert.match(body, /<title(?:\s[^>]*)?>[^<]+<\/title>/i);
  assert.doesNotMatch(body, /<script\b|<style\b|\bhref\s*=|\bxlink:href/i);
}

export function assertHistory(events, { complete = false } = {}) {
  assert.ok(Array.isArray(events), "Order history must be an array");
  assert.ok(events.length > 0, "Order history must include Accepted");
  const statuses = events.map((event) => event.to_status);
  assert.ok(Number.isFinite(Date.parse(events[0].occurred_at)), "Invalid initial event time");
  assert.deepEqual(statuses, statusSequence.slice(0, statuses.length));
  assert.equal(new Set(statuses).size, statuses.length, "Duplicate status event");
  for (let index = 1; index < events.length; index += 1) {
    assert.equal(events[index].from_status, statuses[index - 1]);
    const previous = Date.parse(events[index - 1].occurred_at);
    const current = Date.parse(events[index].occurred_at);
    assert.ok(Number.isFinite(previous) && Number.isFinite(current), "Invalid event time");
    assert.ok(current >= previous, "History must be chronological");
  }
  if (complete) assert.deepEqual(statuses, statusSequence);
}

export function assertScheduledCadence(events, tickSeconds) {
  assert.ok(Number.isInteger(tickSeconds) && tickSeconds > 0);
  assertHistory(events);
  for (let index = 1; index < events.length; index += 1) {
    const previousTick = Math.floor(Date.parse(events[index - 1].occurred_at) / (tickSeconds * 1000));
    const currentTick = Math.floor(Date.parse(events[index].occurred_at) / (tickSeconds * 1000));
    assert.ok(currentTick > previousTick, "An order advanced more than once in a scheduled tick");
  }
}

export function assertNotifications(notifications, orderId, history) {
  const own = notifications.filter((notification) => notification.order_id === orderId);
  assert.equal(own.length, history.length, "Each status needs exactly one notification");
  assert.equal(new Set(own.map((item) => item.event_key)).size, own.length);
  for (const event of history.slice(1)) {
    assert.equal(
      own.filter((item) => item.event_key === `fulfillment:${orderId}:${event.to_status}`).length,
      1,
      "Missing or duplicate transition notification",
    );
  }
}

export function assertNoStockChange(before, after) {
  assert.deepEqual(
    after.map(({ id, stock_qty }) => ({ id, stock_qty })).sort((a, b) => String(a.id).localeCompare(String(b.id))),
    before.map(({ id, stock_qty }) => ({ id, stock_qty })).sort((a, b) => String(a.id).localeCompare(String(b.id))),
    "Negative checkout changed inventory",
  );
}

export function assertSingleStockDecrement(before, after, items) {
  const quantities = new Map(items.map((item) => [item.product_id, item.quantity]));
  const actual = new Map(after.map((item) => [item.id, item.stock_qty]));
  for (const product of before) {
    assert.equal(
      actual.get(product.id),
      product.stock_qty - (quantities.get(product.id) ?? 0),
      "Inventory must be decremented once and only for purchased products",
    );
  }
}

export function assertSameOrder(first, replay) {
  for (const field of ["id", "total_minor", "currency"]) {
    assert.notEqual(first[field], undefined, `Missing order ${field}`);
    assert.equal(replay[field], first[field], `Replay changed ${field}`);
  }
}

export function assertSameCheckout(first, replay) {
  for (const field of ["payment_id", "order_id", "status", "total_minor", "currency", "payment_outcome"]) {
    assert.notEqual(first[field], undefined, `Missing checkout ${field}`);
    assert.equal(replay[field], first[field], `Replay changed checkout ${field}`);
  }
}

export function assertSameDecline(first, replay) {
  for (const field of ["code", "payment_id", "total_minor", "currency", "payment_outcome"]) {
    assert.notEqual(first[field], undefined, `Missing decline ${field}`);
    assert.equal(replay[field], first[field], `Replay changed decline ${field}`);
  }
  assert.equal(first.payment_outcome, "decline");
}

export async function writeOnce(send) {
  const response = await send();
  if (response.status() >= 500) {
    throw new Error("Ambiguous write: reconcile authoritative state; do not resend");
  }
  return response;
}

export function requireLiveTarget(environment) {
  assert.equal(
    environment.MINI_ECOMMERCE_LIVE_ACCEPTANCE,
    "approved",
    "Live tests write synthetic orders and inventory; explicit scoped authorization is required",
  );
  let base;
  try {
    base = new URL(environment.MINI_ECOMMERCE_BASE_URL);
  } catch {
    throw new Error("Valid authorized HTTPS origin required; input withheld");
  }
  assert.equal(base.protocol, "https:", "Deployed acceptance requires HTTPS");
  assert.ok(
    base.username === "" && base.password === "" && base.search === "" && base.hash === "",
    "Target must not contain credentials, query parameters or fragments",
  );
  assert.equal(base.pathname, "/", "Target must be an origin, not a silently discarded path");
  return base.origin;
}
