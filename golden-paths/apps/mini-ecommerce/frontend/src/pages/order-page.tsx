import { Link, useParams } from "react-router";

import { ApiError } from "../api/client";
import { EmptyState, ErrorNotice, Loading } from "../components/common";
import { OrderDetail } from "../components/order-detail";
import { useOrder } from "../hooks/queries";

export function OrderPage() {
  const { id = "" } = useParams();
  const order = useOrder(id);

  if (order.isPending) return <Loading label="Loading order" />;
  if (order.isError) {
    if (order.error instanceof ApiError && order.error.status === 404) {
      return (
        <EmptyState title="Order not found">
          <Link to="/orders">Back to my orders</Link>
        </EmptyState>
      );
    }
    return <ErrorNotice error={order.error} onRetry={() => void order.refetch()} />;
  }

  return <OrderDetail order={order.data} backTo="/orders" backLabel="Back to my orders" />;
}
