import { Link, useParams } from "react-router";

import { ApiError } from "../api/client";
import { EmptyState, ErrorNotice, Loading } from "../components/common";
import { OrderDetail } from "../components/order-detail";
import { useAdminOrder } from "../hooks/queries";

export function AdminOrderPage() {
  const { id = "" } = useParams();
  const order = useAdminOrder(id);

  if (order.isPending) return <Loading label="Loading order" />;
  if (order.isError) {
    if (order.error instanceof ApiError && order.error.status === 404) {
      return (
        <EmptyState title="Order not found">
          <Link to="/admin">Back to admin</Link>
        </EmptyState>
      );
    }
    return <ErrorNotice error={order.error} onRetry={() => void order.refetch()} />;
  }
  return <OrderDetail order={order.data} backTo="/admin" backLabel="Back to admin" />;
}
