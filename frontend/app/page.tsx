import type { Metadata } from "next";
import { DashboardCanvas } from "@/components/dashboard/DashboardCanvas";

export const metadata: Metadata = {
  title: "Dashboard",
};

export default function DashboardPage() {
  return <DashboardCanvas />;
}
