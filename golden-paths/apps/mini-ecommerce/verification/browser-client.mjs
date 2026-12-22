import assert from "node:assert/strict";

import { requireLiveTarget, writeOnce } from "./contracts.mjs";

export const labels = {
  signIn: "Sign in",
  signOut: "Sign out",
  catalog: "Catalog",
  cart: "Cart",
  checkout: "Checkout",
  orders: "My orders",
  notifications: "Notifications",
  admin: "Admin",
  backToAdmin: "Back to admin",
  stockQuantity: "Stock quantity",
  stockReason: "Reason",
  saveStock: "Save stock",
  addToCart: "Add to cart",
  placeOrder: "Place order",
  paymentScenario: "Payment scenario",
};

function required(name) {
  const value = process.env[name];
  assert.ok(value, `Missing private acceptance configuration: ${name}`);
  return value;
}

function validatePrincipal(authorization, actor) {
  assert.ok(authorization.startsWith("Bearer "), "No native delegated browser request");
  const parts = authorization.slice(7).split(".");
  assert.equal(parts.length, 3, "Expected native Entra access token");
  const claims = JSON.parse(Buffer.from(parts[1], "base64url").toString("utf8"));
  // These are preflight bindings, not a substitute for backend JWT validation.
  assert.ok(claims.oid === required(`MINI_ECOMMERCE_${actor.toUpperCase()}_OBJECT_ID`), "Wrong signed-in actor");
  assert.ok(claims.tid === required("MINI_ECOMMERCE_TENANT_ID"), "Wrong signed-in tenant");
  assert.ok(claims.aud === required("MINI_ECOMMERCE_API_AUDIENCE"), "Wrong token audience");
  assert.ok(
    typeof claims.scp === "string" && claims.scp.split(" ").includes(required("MINI_ECOMMERCE_API_SCOPE")),
    "Expected normal application's delegated API scope, not workload impersonation",
  );
  assert.ok(claims.exp > Date.now() / 1000, "Expired browser sign-in");
  const admin = Array.isArray(claims.roles) && claims.roles.includes("Admin");
  assert.equal(admin, actor === "ppenumatsa", "Unexpected application Admin role");
}

export async function signIn(browser, actor) {
  const baseURL = requireLiveTarget(process.env);
  const apiURL = requireLiveTarget({
    ...process.env,
    MINI_ECOMMERCE_BASE_URL: process.env.MINI_ECOMMERCE_API_ORIGIN ?? baseURL,
  });
  const api = new URL(apiURL);
  required(`MINI_ECOMMERCE_${actor.toUpperCase()}_OBJECT_ID`);
  const context = await browser.newContext();
  const page = await context.newPage();
  let authorization;
  try {
    await page.goto(baseURL);
    await page.getByRole("button", { name: labels.signIn, exact: true }).click();
    // The actual person completes the normal Entra flow in this isolated browser.
    await page.getByRole("button", { name: labels.signOut, exact: true }).waitFor({ timeout: 240_000 });
    const [request] = await Promise.all([
      page.waitForRequest(
        (candidate) => new URL(candidate.url()).origin === api.origin
          && new URL(candidate.url()).pathname.startsWith("/api/v1/")
          && candidate.headers().authorization?.startsWith("Bearer "),
        { timeout: 120_000 },
      ),
      page.getByRole("link", { name: labels.orders, exact: true }).click(),
    ]);
    authorization = request.headers().authorization;
    validatePrincipal(authorization, actor);
  } catch (error) {
    await context.close();
    throw error;
  }

  async function call(path, { method = "GET", data, key } = {}) {
    assert.ok(path.startsWith("/api/v1/") && !path.includes(".."), "Only this application's API may receive delegated auth");
    const url = new URL(path, api.origin);
    assert.equal(url.origin, api.origin, "Refusing delegated credential forwarding");
    const headers = { authorization };
    if (key !== undefined) headers["Idempotency-Key"] = key;
    const send = async () => {
      try {
        return await page.request.fetch(url.toString(), {
          method, data, headers, timeout: 120_000,
          maxRedirects: 0, maxRetries: 0, failOnStatusCode: false,
        });
      } catch {
        throw new Error(`Authenticated ${method} failed; reconcile any write before replay. Request details withheld.`);
      }
    };
    const response = method === "GET" ? await send() : await writeOnce(send);
    assert.ok(response.status() < 300 || response.status() >= 400, "Redirect refused; do not forward credentials");
    return response;
  }

  let profileId;
  try {
    const validation = await call("/api/v1/cart");
    assert.equal(validation.status(), 200, "Backend rejected the native delegated sign-in");
    const profileResponse = await call("/api/v1/me");
    assert.equal(profileResponse.status(), 200, "Backend profile lookup failed");
    const profile = await profileResponse.json();
    assert.deepEqual(profile.roles, actor === "ppenumatsa" ? ["Customer", "Admin"] : ["Customer"]);
    assert.ok(typeof profile.id === "string" && profile.id.length > 0, "Missing backend profile identity");
    profileId = profile.id;
  } catch (error) {
    await context.close();
    throw error;
  }
  return { page, context, call, profileId };
}

export async function jsonResponse(response, allowed = [200]) {
  assert.ok(allowed.includes(response.status()), `Unexpected HTTP status ${response.status()}; response withheld`);
  return response.json();
}

export function arrayResponse(body) {
  assert.ok(Array.isArray(body), "Expected contract's JSON list; bind backend envelope explicitly if changed");
  return body;
}

export async function clearCart(client) {
  const cart = await jsonResponse(await client.call("/api/v1/cart"));
  for (const item of cart.items) {
    const response = await client.call(`/api/v1/cart/items/${encodeURIComponent(item.product_id)}`, { method: "DELETE" });
    assert.ok([200, 204].includes(response.status()), "Cart item was not removed");
  }
}

export async function addItem(client, productId, quantity = 1) {
  return client.call(`/api/v1/cart/items/${encodeURIComponent(productId)}`, {
    method: "PUT", data: { quantity },
  });
}

export async function checkout(client, scenario, key) {
  return client.call("/api/v1/checkout", {
    method: "POST", data: { payment_scenario: scenario }, key,
  });
}
