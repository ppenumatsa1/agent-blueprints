import {
  ApiError,
  PaymentDeclinedError,
  type ApiClient,
  type CheckoutInput,
  type InventoryAdjustment,
} from "../api/client";
import {
  MAX_REASON_LENGTH,
  MAX_STOCK_QUANTITY,
  ORDER_STATUS_SEQUENCE,
  type AdminOrders,
  type Cart,
  type CheckoutSuccess,
  type Me,
  type Notification,
  type Order,
  type PaymentAttempt,
  type Product,
} from "../api/contract";

export const SEED_PRODUCTS: Product[] = [
  ["Noise-cancelling headphones", "HP-100", 12999, 12, "demo-001"],
  ["Mechanical keyboard", "KB-200", 8999, 3, "demo-002"],
  ["USB-C dock", "DK-300", 6499, 25, "demo-003"],
  ["27-inch monitor", "MN-400", 22999, 0, "demo-004"],
  ["Wireless mouse", "MS-500", 2999, 40, "demo-006"],
  ["Portable SSD 1 TB", "SD-600", 10999, 8, "demo-012"],
].map(([name, sku, price, stock, image], index) => ({
  id: `00000000-0000-4000-8000-00000000000${index + 1}`,
  sku: String(sku),
  name: String(name),
  description: `Synthetic demo product: ${String(name).toLowerCase()}.`,
  price_minor: Number(price),
  currency: "USD",
  stock_qty: Number(stock),
  image_url: `/products/${String(image)}.svg`,
  active: true,
}));

interface Recorded {
  scenario: CheckoutInput["paymentScenario"];
  result: CheckoutSuccess | PaymentDeclinedError;
}

/**
 * Local development and test stand-in that follows the backend contract's semantics (server-side
 * totals, atomic stock decrement, idempotent checkout, ordered status history). It carries no
 * identity of its own and is excluded from production builds.
 */
export class InMemoryApiClient implements ApiClient {
  private products: Product[];
  private cart = new Map<string, number>();
  private orders: Order[] = [];
  private notifications: Notification[] = [];
  private attempts: PaymentAttempt[] = [];
  private recorded = new Map<string, Recorded>();
  private lastTimestamp = 0;

  constructor(
    private readonly options: { products?: Product[]; roles?: string[]; latencyMs?: number } = {},
  ) {
    this.products = (options.products ?? SEED_PRODUCTS).map((product) => ({ ...product }));
  }

  /** Simulates one scheduled-job tick: every undelivered order advances one status. */
  advanceFulfillment(): void {
    for (const order of this.orders) {
      const next = ORDER_STATUS_SEQUENCE[ORDER_STATUS_SEQUENCE.indexOf(order.status) + 1];
      if (!next) continue;
      this.record(order, next);
    }
  }

  private now(): string {
    this.lastTimestamp = Math.max(Date.now(), this.lastTimestamp + 1);
    return new Date(this.lastTimestamp).toISOString();
  }

  private record(order: Order, status: Order["status"]): void {
    const at = this.now();
    order.history.push({ from_status: order.status, to_status: status, occurred_at: at });
    order.status = status;
    order.updated_at = at;
    this.notify(order, `Your order is now ${status}.`, status);
  }

  private notify(order: Order, message: string, status: string): void {
    this.notifications.unshift({
      id: crypto.randomUUID(),
      order_id: order.id,
      event_key: `${order.id}:${status}`,
      message,
      read_at: null,
      created_at: this.now(),
    });
  }

  private async delay<T>(value: () => T): Promise<T> {
    if (this.options.latencyMs) {
      await new Promise((resolve) => setTimeout(resolve, this.options.latencyMs));
    }
    return structuredClone(value());
  }

  private product(id: string): Product {
    const found = this.products.find((product) => product.id === id);
    if (!found) throw new ApiError(404, "not_found", "Product not found.");
    return found;
  }

  private snapshotCart(): Cart {
    const items = [...this.cart].map(([productId, quantity]) => {
      const product = this.product(productId);
      return {
        product_id: product.id,
        name: product.name,
        quantity,
        unit_price_minor: product.price_minor,
        line_total_minor: product.price_minor * quantity,
        stock_qty: product.stock_qty,
      };
    });
    const total = items.reduce((sum, item) => sum + item.line_total_minor, 0);
    return { items, subtotal_minor: total, total_minor: total, currency: "USD" };
  }

  getMe = (): Promise<Me> =>
    this.delay(() => ({ id: "local-user", roles: this.options.roles ?? ["Customer"] }));
  listProducts = () => this.delay(() => this.products);
  getProduct = (id: string) => this.delay(() => this.product(id));
  getCart = () => this.delay(() => this.snapshotCart());

  setCartItem = (productId: string, quantity: number) =>
    this.delay(() => {
      const product = this.product(productId);
      if (!Number.isInteger(quantity) || quantity < 1 || quantity > 100) {
        throw new ApiError(422, "invalid_quantity", "Quantity must be between 1 and 100.");
      }
      if (quantity > product.stock_qty) {
        throw new ApiError(409, "insufficient_stock", `Only ${product.stock_qty} in stock.`);
      }
      this.cart.set(productId, quantity);
      return this.snapshotCart();
    });

  removeCartItem = (productId: string) =>
    this.delay(() => {
      this.cart.delete(productId);
      return this.snapshotCart();
    });

  checkout = ({ paymentScenario, idempotencyKey }: CheckoutInput): Promise<CheckoutSuccess> =>
    this.delay(() => {
      const prior = this.recorded.get(idempotencyKey);
      if (prior) {
        if (prior.scenario !== paymentScenario) {
          throw new ApiError(
            409,
            "idempotency_conflict",
            "This key was used for a different request.",
          );
        }
        if (prior.result instanceof PaymentDeclinedError) throw prior.result;
        return prior.result;
      }
      const cart = this.snapshotCart();
      if (cart.items.length === 0) throw new ApiError(409, "cart_empty", "Your cart is empty.");
      for (const item of cart.items) {
        if (item.quantity > this.product(item.product_id).stock_qty) {
          throw new ApiError(409, "insufficient_stock", `Not enough stock for ${item.name}.`);
        }
      }
      const paymentId = crypto.randomUUID();
      const attempt = (outcome: PaymentAttempt["outcome"], orderId: string | null) =>
        this.attempts.unshift({
          id: paymentId,
          order_id: orderId,
          outcome,
          scenario: paymentScenario,
          total_minor: cart.total_minor,
          currency: cart.currency,
          created_at: this.now(),
        });
      if (paymentScenario === "decline") {
        attempt("decline", null);
        const declined = new PaymentDeclinedError(
          "The payment was declined.",
          crypto.randomUUID(),
          paymentId,
          cart.total_minor,
          cart.currency,
        );
        this.recorded.set(idempotencyKey, { scenario: paymentScenario, result: declined });
        throw declined;
      }
      for (const item of cart.items) this.product(item.product_id).stock_qty -= item.quantity;
      const at = this.now();
      const order: Order = {
        id: crypto.randomUUID(),
        status: "Accepted",
        total_minor: cart.total_minor,
        currency: cart.currency,
        created_at: at,
        updated_at: at,
        items: cart.items.map(({ stock_qty: _stock, ...item }) => item),
        history: [{ from_status: null, to_status: "Accepted", occurred_at: at }],
      };
      this.orders.unshift(order);
      attempt("success", order.id);
      this.notify(order, "Your order was accepted.", "Accepted");
      this.cart.clear();
      const success: CheckoutSuccess = {
        payment_id: paymentId,
        order_id: order.id,
        status: "Accepted",
        total_minor: order.total_minor,
        currency: order.currency,
        payment_outcome: "success",
      };
      this.recorded.set(idempotencyKey, { scenario: paymentScenario, result: success });
      return success;
    });

  listOrders = () => this.delay(() => this.orders);

  getOrder = (id: string) =>
    this.delay(() => {
      const order = this.orders.find((entry) => entry.id === id);
      if (!order) throw new ApiError(404, "not_found", "Order not found.");
      return order;
    });

  listNotifications = () => this.delay(() => this.notifications);

  private requireAdmin(): void {
    if (!(this.options.roles ?? []).includes("Admin")) {
      throw new ApiError(403, "forbidden", "The Admin role is required.");
    }
  }

  listAdminOrders = (): Promise<AdminOrders> =>
    this.delay(() => {
      this.requireAdmin();
      return { orders: this.orders, attempts: this.attempts };
    });

  getAdminOrder = (id: string) =>
    this.delay(() => {
      this.requireAdmin();
      const order = this.orders.find((entry) => entry.id === id);
      if (!order) throw new ApiError(404, "not_found", "Order not found.");
      return order;
    });

  listInventory = () =>
    this.delay(() => {
      this.requireAdmin();
      return this.products;
    });

  adjustInventory = (productId: string, { quantity, reason }: InventoryAdjustment) =>
    this.delay(() => {
      this.requireAdmin();
      const product = this.product(productId);
      const text = reason.trim();
      if (
        !Number.isInteger(quantity) ||
        quantity < 0 ||
        quantity > MAX_STOCK_QUANTITY ||
        text.length < 1 ||
        text.length > MAX_REASON_LENGTH
      ) {
        throw new ApiError(422, "validation_error", "The inventory adjustment is invalid.");
      }
      product.stock_qty = quantity;
      return product;
    });
}
