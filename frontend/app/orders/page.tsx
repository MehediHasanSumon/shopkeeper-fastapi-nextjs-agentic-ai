import type { Metadata } from "next";
import { OrdersPage } from "@/components/crud/OrdersPage";

export const metadata: Metadata = {
  title: "Orders",
};

export default function OrdersRoute() {
  return <OrdersPage />;
}
