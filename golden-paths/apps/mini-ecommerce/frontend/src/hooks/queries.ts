import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";

import type { CheckoutInput, InventoryAdjustment } from "../api/client";
import type { Cart, Order, Product } from "../api/contract";
import { MAX_CART_QUANTITY } from "../api/contract";
import { useApi, usePollInterval } from "../services";

export const keys = {
  me: ["me"] as const,
  products: ["products"] as const,
  product: (id: string) => ["products", id] as const,
  cart: ["cart"] as const,
  orders: ["orders"] as const,
  order: (id: string) => ["orders", id] as const,
  notifications: ["notifications"] as const,
  adminOrders: ["admin", "orders"] as const,
  adminOrder: (id: string) => ["admin", "orders", id] as const,
  adminInventory: ["admin", "inventory"] as const,
};

export const useMe = () => {
  const api = useApi();
  return useQuery({ queryKey: keys.me, queryFn: () => api.getMe(), staleTime: Infinity });
};

export const useProducts = () => {
  const api = useApi();
  return useQuery({
    queryKey: keys.products,
    queryFn: async () => (await api.listProducts()).filter((product) => product.active),
  });
};

export const useProduct = (id: string) => {
  const api = useApi();
  return useQuery({ queryKey: keys.product(id), queryFn: () => api.getProduct(id) });
};

export const useCart = () => {
  const api = useApi();
  return useQuery({ queryKey: keys.cart, queryFn: () => api.getCart() });
};

export const maxQuantity = (stock: number) => Math.min(MAX_CART_QUANTITY, Math.max(stock, 0));

export function useSetCartItem() {
  const api = useApi();
  const client = useQueryClient();
  return useMutation({
    mutationFn: ({ productId, quantity }: { productId: string; quantity: number }) =>
      api.setCartItem(productId, quantity),
    onSuccess: (cart: Cart) => client.setQueryData(keys.cart, cart),
  });
}

export function useRemoveCartItem() {
  const api = useApi();
  const client = useQueryClient();
  return useMutation({
    mutationFn: (productId: string) => api.removeCartItem(productId),
    onSuccess: (cart: Cart) => client.setQueryData(keys.cart, cart),
  });
}

/** Adds to the cart by setting the absolute quantity the contract requires. */
export function useAddToCart() {
  const setItem = useSetCartItem();
  const client = useQueryClient();
  return {
    ...setItem,
    add: (product: Product, amount: number) => {
      const cart = client.getQueryData<Cart>(keys.cart);
      const existing = cart?.items.find((item) => item.product_id === product.id)?.quantity ?? 0;
      const quantity = Math.min(existing + amount, maxQuantity(product.stock_qty));
      return setItem.mutateAsync({ productId: product.id, quantity });
    },
  };
}

export function useCheckout() {
  const api = useApi();
  const client = useQueryClient();
  return useMutation({
    mutationFn: (input: CheckoutInput) => api.checkout(input),
    onSettled: () => {
      void client.invalidateQueries({ queryKey: keys.cart });
      void client.invalidateQueries({ queryKey: keys.products });
      void client.invalidateQueries({ queryKey: keys.orders });
      void client.invalidateQueries({ queryKey: keys.notifications });
    },
  });
}

const inFlight = (order: Order) => order.status !== "Delivered";

export const useOrders = () => {
  const api = useApi();
  const interval = usePollInterval();
  return useQuery({
    queryKey: keys.orders,
    queryFn: () => api.listOrders(),
    refetchInterval: (query) => (query.state.data?.some(inFlight) ? interval : false),
  });
};

export const useOrder = (id: string) => {
  const api = useApi();
  const interval = usePollInterval();
  return useQuery({
    queryKey: keys.order(id),
    queryFn: () => api.getOrder(id),
    refetchInterval: (query) => (query.state.data && inFlight(query.state.data) ? interval : false),
  });
};

export const useNotifications = () => {
  const api = useApi();
  const interval = usePollInterval();
  return useQuery({
    queryKey: keys.notifications,
    queryFn: () => api.listNotifications(),
    refetchInterval: interval,
  });
};

export const useAdminOrders = () => {
  const api = useApi();
  const interval = usePollInterval();
  return useQuery({
    queryKey: keys.adminOrders,
    queryFn: () => api.listAdminOrders(),
    refetchInterval: interval,
  });
};

export const useAdminOrder = (id: string) => {
  const api = useApi();
  const interval = usePollInterval();
  return useQuery({
    queryKey: keys.adminOrder(id),
    queryFn: () => api.getAdminOrder(id),
    refetchInterval: (query) => (query.state.data && inFlight(query.state.data) ? interval : false),
  });
};

export const useAdminInventory = () => {
  const api = useApi();
  return useQuery({
    queryKey: keys.adminInventory,
    queryFn: () => api.listInventory(),
  });
};

export function useAdjustInventory() {
  const api = useApi();
  const client = useQueryClient();
  return useMutation({
    mutationFn: ({ productId, ...adjustment }: { productId: string } & InventoryAdjustment) =>
      api.adjustInventory(productId, adjustment),
    onSuccess: () => {
      // Stock changes are visible to customers: refresh the catalog, details and cart limits too.
      void client.invalidateQueries({ queryKey: keys.adminInventory });
      void client.invalidateQueries({ queryKey: keys.products });
      void client.invalidateQueries({ queryKey: keys.cart });
    },
  });
}
