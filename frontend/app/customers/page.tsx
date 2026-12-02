import type { Metadata } from "next";
import { CustomersPage } from "@/components/crud/CustomersPage";

export const metadata: Metadata = {
  title: "Customers",
};

export default function CustomersRoute() {
  return <CustomersPage />;
}
