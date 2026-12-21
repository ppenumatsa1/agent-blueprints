import type { z } from "zod";

import {
  adminOrdersSchema,
  cartSchema,
  checkoutSuccessSchema,
  errorBodySchema,
  meSchema,
  notificationSchema,
  orderSchema,
  paymentDeclinedSchema,
  productSchema,
  type AdminOrders,
  type Cart,
  type CheckoutSuccess,
  type Me,
  type Notification,
  type Order,
  type PaymentScenario,
  type Product,
} from "./contract";

export class ApiError extends Error {
  constructor(
    readonly status: number,
    readonly code: string,
    message: string,
    readonly correlationId: string | null = null,
  ) {
    super(message);
    this.name = "ApiError";
  }

  /** The server may have processed the request: a retry must reuse its idempotency key. */
  get outcomeUnknown(): boolean {
    return this.status === 0 || this.status >= 500;
  }
}

export class PaymentDeclinedError extends ApiError {
  constructor(
    message: string,
    correlationId: string | null,
    readonly paymentId: string,
    readonly totalMinor: number,
    readonly currency: string,
  ) {
    super(402, "payment_declined", message, correlationId);
    this.name = "PaymentDeclinedError";
  }
}

export interface CheckoutInput {
  paymentScenario: PaymentScenario;
  idempotencyKey: string;
}

/** The only surface the UI uses to reach the backend. */
export interface ApiClient {
  getMe(): Promise<Me>;
  listProducts(): Promise<Product[]>;
  getProduct(id: string): Promise<Product>;
  getCart(): Promise<Cart>;
  setCartItem(productId: string, quantity: number): Promise<Cart>;
  removeCartItem(productId: string): Promise<Cart>;
  checkout(input: CheckoutInput): Promise<CheckoutSuccess>;
  listOrders(): Promise<Order[]>;
  getOrder(id: string): Promise<Order>;
  listNotifications(): Promise<Notification[]>;
  /** Admin-only; the backend enforces the role and answers 403 otherwise. */
  listAdminOrders(): Promise<AdminOrders>;
  getAdminOrder(id: string): Promise<Order>;
  listInventory(): Promise<Product[]>;
  adjustInventory(productId: string, adjustment: InventoryAdjustment): Promise<Product>;
}

export interface InventoryAdjustment {
  quantity: number;
  reason: string;
}

export interface HttpApiClientOptions {
  baseUrl: string;
  getAccessToken: () => Promise<string>;
  fetchImpl?: typeof fetch;
}

const invalidResponse = (status: number) =>
  new ApiError(status, "invalid_response", "The service returned an unexpected response.");

export class HttpApiClient implements ApiClient {
  private readonly baseUrl: string;
  private readonly getAccessToken: () => Promise<string>;
  private readonly fetchImpl: typeof fetch;

  constructor(options: HttpApiClientOptions) {
    this.baseUrl = options.baseUrl.replace(/\/+$/, "");
    this.getAccessToken = options.getAccessToken;
    this.fetchImpl = options.fetchImpl ?? ((...args) => fetch(...args));
  }

  getMe = () => this.json("GET", "/me", meSchema);
  listProducts = () => this.json("GET", "/products", productSchema.array());
  getProduct = (id: string) =>
    this.json("GET", `/products/${encodeURIComponent(id)}`, productSchema);
  getCart = () => this.json("GET", "/cart", cartSchema);
  setCartItem = (productId: string, quantity: number) =>
    this.json("PUT", `/cart/items/${encodeURIComponent(productId)}`, cartSchema, { quantity });
  removeCartItem = (productId: string) =>
    this.json("DELETE", `/cart/items/${encodeURIComponent(productId)}`, cartSchema);
  listOrders = () => this.json("GET", "/orders", orderSchema.array());
  getOrder = (id: string) => this.json("GET", `/orders/${encodeURIComponent(id)}`, orderSchema);
  listNotifications = () => this.json("GET", "/notifications", notificationSchema.array());
  listAdminOrders = () => this.json("GET", "/admin/orders", adminOrdersSchema);
  getAdminOrder = (id: string) =>
    this.json("GET", `/admin/orders/${encodeURIComponent(id)}`, orderSchema);
  listInventory = () => this.json("GET", "/admin/inventory", productSchema.array());
  adjustInventory = (productId: string, adjustment: InventoryAdjustment) =>
    this.json(
      "PATCH",
      `/admin/products/${encodeURIComponent(productId)}/inventory`,
      productSchema,
      { quantity: adjustment.quantity, reason: adjustment.reason },
    );

  checkout = ({ paymentScenario, idempotencyKey }: CheckoutInput) =>
    this.json(
      "POST",
      "/checkout",
      checkoutSuccessSchema,
      { payment_scenario: paymentScenario },
      { "Idempotency-Key": idempotencyKey },
    );

  private async json<S extends z.ZodType>(
    method: string,
    path: string,
    schema: S,
    body?: unknown,
    headers?: Record<string, string>,
  ): Promise<z.output<S>> {
    const response = await this.send(method, `${this.baseUrl}${path}`, body, headers);
    let payload: unknown;
    try {
      payload = await response.json();
    } catch {
      throw invalidResponse(response.status);
    }
    const parsed = schema.safeParse(payload);
    if (!parsed.success) throw invalidResponse(response.status);
    return parsed.data;
  }

  private async send(
    method: string,
    url: string,
    body?: unknown,
    extraHeaders?: Record<string, string>,
  ): Promise<Response> {
    const token = await this.getAccessToken();
    const headers: Record<string, string> = {
      Accept: "application/json",
      Authorization: `Bearer ${token}`,
      ...extraHeaders,
    };
    if (body !== undefined) headers["Content-Type"] = "application/json";
    let response: Response;
    try {
      response = await this.fetchImpl(url, {
        method,
        headers,
        body: body === undefined ? undefined : JSON.stringify(body),
      });
    } catch {
      throw new ApiError(0, "network_error", "The service could not be reached.");
    }
    if (response.ok) return response;
    throw await this.toError(response);
  }

  private async toError(response: Response): Promise<ApiError> {
    const correlationHeader = response.headers.get("X-Correlation-ID");
    let body: unknown = null;
    try {
      body = await response.json();
    } catch {
      body = null;
    }
    if (response.status === 402) {
      const declined = paymentDeclinedSchema.safeParse(body);
      if (declined.success) {
        return new PaymentDeclinedError(
          declined.data.message,
          declined.data.correlation_id ?? correlationHeader,
          declined.data.payment_id,
          declined.data.total_minor,
          declined.data.currency,
        );
      }
    }
    const error = errorBodySchema.safeParse(body);
    if (error.success) {
      return new ApiError(
        response.status,
        error.data.code,
        error.data.message,
        error.data.correlation_id ?? correlationHeader,
      );
    }
    return new ApiError(
      response.status,
      "http_error",
      `The request failed (${response.status}).`,
      correlationHeader,
    );
  }
}
