import { describe, expect, it } from "vitest";

import { ApiError } from "../src/api/client";
import { ConfigError, readConfig } from "../src/config";
import { CheckoutIntent } from "../src/lib/checkout-intent";
import { formatMoney } from "../src/lib/money";
import { staticProductImagePath } from "../src/lib/product-image";

describe("formatMoney", () => {
  it("formats integer minor units without floating point drift", () => {
    expect(formatMoney(12999, "USD")).toBe("$129.99");
    expect(formatMoney(5, "USD")).toBe("$0.05");
    expect(formatMoney(1000, "JPY")).toBe("¥1,000");
    expect(formatMoney(250, "NOT_A_CODE")).toBe("2.50 NOT_A_CODE");
  });
});

describe("staticProductImagePath", () => {
  it("accepts a bundled same-origin SVG path unchanged", () => {
    expect(staticProductImagePath("/products/demo-001.svg")).toBe("/products/demo-001.svg");
  });

  it.each([
    null,
    undefined,
    "",
    "https://evil.test/products/demo-001.svg",
    "//evil.test/products/demo-001.svg",
    "/api/v1/products/1/image",
    "/products/../secret.svg",
    "/products/demo-001.svg?size=large",
    "/products/demo-001.png",
    "/products/DEMO-001.svg",
    "javascript:alert(1)",
    "data:image/svg+xml;base64,PHN2Zy8+",
  ])("rejects %s so it can never be fetched or rendered", (value) => {
    expect(staticProductImagePath(value)).toBeNull();
  });
});

describe("CheckoutIntent", () => {
  const sequence = () => {
    let next = 0;
    return new CheckoutIntent(() => `key-${++next}`);
  };

  it("reuses the key after an unknown outcome so a retry cannot duplicate the order", () => {
    const intent = sequence();
    const first = intent.begin("success");
    intent.settle(new ApiError(0, "network_error", "offline"));
    expect(intent.begin("success").idempotencyKey).toBe(first.idempotencyKey);
    intent.settle(new ApiError(503, "unavailable", "down"));
    expect(intent.begin("success").idempotencyKey).toBe(first.idempotencyKey);
  });

  it("starts a new intent after any definitive answer", () => {
    const intent = sequence();
    const first = intent.begin("decline");
    intent.settle(new ApiError(402, "payment_declined", "no"));
    expect(intent.begin("decline").idempotencyKey).not.toBe(first.idempotencyKey);

    const second = intent.begin("success");
    intent.settle();
    expect(intent.begin("success").idempotencyKey).not.toBe(second.idempotencyKey);
  });

  it("never reuses a key for a different payment scenario", () => {
    const intent = sequence();
    const first = intent.begin("success");
    intent.settle(new ApiError(0, "network_error", "offline"));
    expect(intent.begin("decline").idempotencyKey).not.toBe(first.idempotencyKey);
  });
});

describe("readConfig", () => {
  const valid = {
    VITE_ENTRA_SPA_CLIENT_ID: "11111111-2222-3333-4444-555555555555",
    VITE_ENTRA_API_SCOPE: "api://66666666-7777-8888-9999-000000000000/access_as_user",
  };

  it("applies defaults and accepts the documented scope form", () => {
    expect(readConfig(valid)).toMatchObject({
      clientId: valid.VITE_ENTRA_SPA_CLIENT_ID,
      apiScope: valid.VITE_ENTRA_API_SCOPE,
      authority: "https://login.microsoftonline.com/organizations",
      apiBaseUrl: "/api/v1",
      pollIntervalMs: 15000,
    });
  });

  it("uses the configured Microsoft tenant authority", () => {
    const tenantId = "aaaaaaaa-bbbb-cccc-dddd-eeeeeeeeeeee";

    expect(readConfig({ ...valid, VITE_ENTRA_TENANT_ID: tenantId }).authority).toBe(
      `https://login.microsoftonline.com/${tenantId}`,
    );
  });

  it.each([
    [{ ...valid, VITE_ENTRA_SPA_CLIENT_ID: "not-a-guid" }],
    [{ ...valid, VITE_ENTRA_API_SCOPE: "" }],
    [{ ...valid, VITE_ENTRA_API_SCOPE: "api://66666666-7777-8888-9999-000000000000" }],
    [{ ...valid, VITE_ENTRA_TENANT_ID: "organizations" }],
    [{ ...valid, VITE_API_BASE_URL: "http://example.com/api/v1" }],
    [{ ...valid, VITE_POLL_INTERVAL_MS: "10" }],
  ])("rejects unsafe or incomplete settings", (env) => {
    expect(() => readConfig(env)).toThrow(ConfigError);
  });
});
