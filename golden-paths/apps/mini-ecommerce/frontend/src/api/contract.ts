import { z } from "zod";

// Mirrors the backend API-CONTRACT.md (v1). Unknown response properties are ignored.

export const orderStatusSchema = z.enum(["Accepted", "Processing", "Scheduled", "Delivered"]);
export type OrderStatus = z.infer<typeof orderStatusSchema>;
export const ORDER_STATUS_SEQUENCE: readonly OrderStatus[] = orderStatusSchema.options;

const minor = z.number().int();
const text = z
  .string()
  .nullish()
  .transform((value) => value ?? "");

export const productSchema = z.object({
  id: z.string(),
  sku: z.string(),
  name: z.string(),
  description: text,
  price_minor: minor,
  currency: z.string(),
  stock_qty: minor,
  image_url: z.string().nullish(),
  active: z.boolean(),
});
export type Product = z.infer<typeof productSchema>;

export const cartItemSchema = z.object({
  product_id: z.string(),
  name: z.string(),
  quantity: minor,
  unit_price_minor: minor,
  line_total_minor: minor,
  stock_qty: minor,
});
export type CartItem = z.infer<typeof cartItemSchema>;

export const cartSchema = z.object({
  items: z.array(cartItemSchema),
  subtotal_minor: minor,
  total_minor: minor,
  currency: z.string(),
});
export type Cart = z.infer<typeof cartSchema>;

export const orderItemSchema = z.object({
  product_id: z.string(),
  name: z.string(),
  quantity: minor,
  unit_price_minor: minor,
  line_total_minor: minor,
});
export type OrderItem = z.infer<typeof orderItemSchema>;

export const statusEventSchema = z.object({
  from_status: orderStatusSchema.nullable(),
  to_status: orderStatusSchema,
  occurred_at: z.string(),
});
export type StatusEvent = z.infer<typeof statusEventSchema>;

export const orderSchema = z.object({
  id: z.string(),
  status: orderStatusSchema,
  total_minor: minor,
  currency: z.string(),
  created_at: z.string(),
  updated_at: z.string(),
  items: z.array(orderItemSchema),
  history: z.array(statusEventSchema),
});
export type Order = z.infer<typeof orderSchema>;

export const checkoutSuccessSchema = z.object({
  payment_id: z.string(),
  order_id: z.string(),
  status: orderStatusSchema,
  total_minor: minor,
  currency: z.string(),
  payment_outcome: z.literal("success"),
});
export type CheckoutSuccess = z.infer<typeof checkoutSuccessSchema>;

export const notificationSchema = z.object({
  id: z.string(),
  order_id: z.string().nullish(),
  event_key: z.string(),
  message: z.string(),
  read_at: z.string().nullish(),
  created_at: z.string(),
});
export type Notification = z.infer<typeof notificationSchema>;

export const meSchema = z.object({
  id: z.string(),
  roles: z.array(z.string()),
});
export type Me = z.infer<typeof meSchema>;

export const paymentAttemptSchema = z.object({
  id: z.string(),
  order_id: z.string().nullish(),
  outcome: z.enum(["success", "decline"]),
  scenario: z.enum(["success", "decline"]),
  total_minor: minor,
  currency: z.string(),
  created_at: z.string(),
});
export type PaymentAttempt = z.infer<typeof paymentAttemptSchema>;

export const adminOrdersSchema = z.object({
  orders: z.array(orderSchema),
  attempts: z.array(paymentAttemptSchema),
});
export type AdminOrders = z.infer<typeof adminOrdersSchema>;

export const MAX_STOCK_QUANTITY = 1_000_000;
export const MAX_REASON_LENGTH = 500;

export const errorBodySchema = z.object({
  code: z.string(),
  message: z.string(),
  correlation_id: z.string().nullish(),
});

export const paymentDeclinedSchema = errorBodySchema.extend({
  payment_id: z.string(),
  total_minor: minor,
  currency: z.string(),
  payment_outcome: z.literal("decline"),
});

export type PaymentScenario = "success" | "decline";

export const MAX_CART_QUANTITY = 100;
