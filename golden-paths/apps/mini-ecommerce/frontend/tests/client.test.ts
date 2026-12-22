import { describe, expect, it, vi } from "vitest";

import { ApiError, HttpApiClient, PaymentDeclinedError } from "../src/api/client";

const json = (status: number, body: unknown, headers: Record<string, string> = {}) =>
  new Response(JSON.stringify(body), {
    status,
    headers: { "Content-Type": "application/json", ...headers },
  });

function clientWith(fetchImpl: typeof fetch, baseUrl = "https://shop.test/api/v1") {
  return new HttpApiClient({ baseUrl, getAccessToken: async () => "token-123", fetchImpl });
}

const call = (fetchImpl: ReturnType<typeof vi.fn>) => {
  const [url, init] = fetchImpl.mock.calls[0] as [string, RequestInit];
  return { url, init, headers: init.headers as Record<string, string> };
};

describe("HttpApiClient", () => {
  it("sends the bearer token and validates product payloads", async () => {
    const fetchImpl = vi.fn(async () =>
      json(200, [
        {
          id: "p1",
          sku: "S1",
          name: "Item",
          description: null,
          price_minor: 1999,
          currency: "USD",
          stock_qty: 4,
          image_url: "/products/demo-001.svg",
          active: true,
        },
      ]),
    );
    const products = await clientWith(fetchImpl as unknown as typeof fetch).listProducts();

    const { url, headers } = call(fetchImpl);
    expect(url).toBe("https://shop.test/api/v1/products");
    expect(headers.Authorization).toBe("Bearer token-123");
    expect(products[0]).toMatchObject({ price_minor: 1999, description: "" });
  });

  it("sends the idempotency key and scenario, and never a price or total", async () => {
    const fetchImpl = vi.fn(async () =>
      json(201, {
        payment_id: "pay",
        order_id: "ord",
        status: "Accepted",
        total_minor: 500,
        currency: "USD",
        payment_outcome: "success",
      }),
    );
    const result = await clientWith(fetchImpl as unknown as typeof fetch).checkout({
      paymentScenario: "success",
      idempotencyKey: "key-1",
    });

    const { init, headers } = call(fetchImpl);
    expect(init.method).toBe("POST");
    expect(headers["Idempotency-Key"]).toBe("key-1");
    expect(JSON.parse(init.body as string)).toEqual({ payment_scenario: "success" });
    expect(result.order_id).toBe("ord");
  });

  it("maps a 402 decline to a typed error carrying the payment outcome", async () => {
    const fetchImpl = vi.fn(async () =>
      json(402, {
        code: "payment_declined",
        message: "Declined.",
        correlation_id: "corr-1",
        payment_id: "pay-9",
        total_minor: 500,
        currency: "USD",
        payment_outcome: "decline",
      }),
    );
    const error = await clientWith(fetchImpl as unknown as typeof fetch)
      .checkout({ paymentScenario: "decline", idempotencyKey: "k" })
      .catch((failure: unknown) => failure);

    expect(error).toBeInstanceOf(PaymentDeclinedError);
    expect(error).toMatchObject({ status: 402, paymentId: "pay-9", correlationId: "corr-1" });
    expect((error as ApiError).outcomeUnknown).toBe(false);
  });

  it("maps the error envelope, falling back to the correlation header", async () => {
    const fetchImpl = vi.fn(async () =>
      json(
        409,
        { code: "insufficient_stock", message: "Only 1 left." },
        { "X-Correlation-ID": "hdr-1" },
      ),
    );
    const error = await clientWith(fetchImpl as unknown as typeof fetch)
      .getCart()
      .catch((failure: unknown) => failure);

    expect(error).toMatchObject({
      status: 409,
      code: "insufficient_stock",
      message: "Only 1 left.",
      correlationId: "hdr-1",
    });
  });

  it("treats network failures and 5xx as an unknown outcome", async () => {
    const offline = vi.fn(async () => {
      throw new TypeError("offline");
    });
    const networkError = await clientWith(offline as unknown as typeof fetch)
      .getCart()
      .catch((failure: unknown) => failure);
    const unavailable = vi.fn(async () => json(503, { code: "unavailable", message: "Down." }));
    const serverError = await clientWith(unavailable as unknown as typeof fetch)
      .getCart()
      .catch((failure: unknown) => failure);

    expect((networkError as ApiError).status).toBe(0);
    expect((networkError as ApiError).outcomeUnknown).toBe(true);
    expect((serverError as ApiError).outcomeUnknown).toBe(true);
  });

  it("rejects responses that do not match the contract", async () => {
    const fetchImpl = vi.fn(async () => json(200, { items: "nope" }));
    const error = await clientWith(fetchImpl as unknown as typeof fetch)
      .getCart()
      .catch((failure: unknown) => failure);

    expect(error).toMatchObject({ code: "invalid_response" });
  });

  it("reads admin orders with payment attempts and patches inventory with a reason", async () => {
    const product = {
      id: "p1",
      sku: "S1",
      name: "Item",
      description: "",
      price_minor: 100,
      currency: "USD",
      stock_qty: 9,
      image_url: null,
      active: false,
    };
    const listed = vi.fn(async () =>
      json(200, {
        orders: [],
        attempts: [
          {
            id: "pay-1",
            order_id: null,
            outcome: "decline",
            scenario: "decline",
            total_minor: 100,
            currency: "USD",
            created_at: "2026-12-21T18:00:00Z",
          },
        ],
      }),
    );
    const admin = await clientWith(listed as unknown as typeof fetch).listAdminOrders();
    expect(call(listed).url).toBe("https://shop.test/api/v1/admin/orders");
    expect(admin.attempts[0]).toMatchObject({ outcome: "decline", order_id: null });

    const patched = vi.fn(async () => json(200, product));
    const updated = await clientWith(patched as unknown as typeof fetch).adjustInventory("p1", {
      quantity: 9,
      reason: "Cycle count",
    });
    const { url, init } = call(patched);
    expect(url).toBe("https://shop.test/api/v1/admin/products/p1/inventory");
    expect(init.method).toBe("PATCH");
    expect(JSON.parse(init.body as string)).toEqual({ quantity: 9, reason: "Cycle count" });
    expect(updated.stock_qty).toBe(9);
  });

  it("surfaces a 403 from admin routes as a non-retryable authorization error", async () => {
    const fetchImpl = vi.fn(async () =>
      json(403, { code: "forbidden", message: "Admin required." }),
    );
    const error = await clientWith(fetchImpl as unknown as typeof fetch)
      .listInventory()
      .catch((failure: unknown) => failure);

    expect(error).toMatchObject({ status: 403, code: "forbidden" });
    expect((error as ApiError).outcomeUnknown).toBe(false);
  });
});
