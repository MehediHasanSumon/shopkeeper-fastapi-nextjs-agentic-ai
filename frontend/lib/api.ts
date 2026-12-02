import type { WidgetSpec } from "@/types/widgets";

export const API_BASE_URL =
  process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000";

export interface ChatHistoryPayload {
  role: "user" | "assistant";
  content: string;
}

export interface ChatApiReply {
  content: string;
  widgets: WidgetSpec[];
  dashboardUpdated: boolean;
  toolsUsed: string[];
  mode: "text" | "widgets";
  source: "fastapi" | "error";
}

export interface ProductRecord {
  id: number;
  sku: string;
  name: string;
  category: string;
  brand: string;
  price: number;
  cost: number;
  stock_qty: number;
  is_active: boolean;
  created_at: string;
}

export interface CustomerRecord {
  id: number;
  full_name: string;
  email: string;
  phone: string;
  city: string;
  country: string;
  segment: "Enterprise" | "SMB" | "Retail" | "VIP";
  created_at: string;
}

export interface OrderItemRecord {
  id: number;
  product_id: number;
  sku: string;
  product_name: string;
  quantity: number;
  unit_price: number;
  line_total: number;
}

export interface OrderRecord {
  id: number;
  order_number: string;
  customer_id: number;
  customer_name: string;
  customer_email: string;
  status:
    | "Pending"
    | "Processing"
    | "Shipped"
    | "Completed"
    | "Cancelled"
    | "Refunded";
  payment_method: "Card" | "Bank Transfer" | "Mobile Pay" | "Invoice";
  subtotal: number;
  discount_amount: number;
  total_amount: number;
  ordered_at: string;
  items: OrderItemRecord[];
}

export interface PaginatedResponse<T> {
  items: T[];
  total: number;
  page: number;
  page_size: number;
  categories?: string[];
}

async function parseErrorDetail(res: Response, fallback: string): Promise<string> {
  try {
    const body = (await res.json()) as { detail?: string };
    if (body?.detail) return body.detail;
  } catch {
    // ignore
  }
  return fallback;
}

// ---------------------------------------------------------------------------
// Dashboard Widgets API (component.json)
// ---------------------------------------------------------------------------

export async function fetchSavedWidgets(): Promise<WidgetSpec[]> {
  try {
    const res = await fetch(`${API_BASE_URL}/api/widgets`, {
      method: "GET",
      cache: "no-store",
      signal: AbortSignal.timeout(5000),
    });
    if (!res.ok) return [];
    const data = (await res.json()) as { widgets?: WidgetSpec[] };
    return data.widgets ?? [];
  } catch {
    return [];
  }
}

export async function deleteSavedWidget(
  widgetId: string
): Promise<WidgetSpec[] | null> {
  try {
    const res = await fetch(
      `${API_BASE_URL}/api/widgets/${encodeURIComponent(widgetId)}`,
      {
        method: "DELETE",
        signal: AbortSignal.timeout(5000),
      }
    );
    if (!res.ok) return null;
    const data = (await res.json()) as { widgets?: WidgetSpec[] };
    return data.widgets ?? [];
  } catch {
    return null;
  }
}

export async function togglePinWidget(
  widgetId: string
): Promise<WidgetSpec[] | null> {
  try {
    const res = await fetch(
      `${API_BASE_URL}/api/widgets/${encodeURIComponent(widgetId)}/pin`,
      {
        method: "PATCH",
        signal: AbortSignal.timeout(5000),
      }
    );
    if (!res.ok) return null;
    const data = (await res.json()) as { widgets?: WidgetSpec[] };
    return data.widgets ?? [];
  } catch {
    return null;
  }
}

export async function reorderSavedWidgets(
  orderedIds: string[]
): Promise<WidgetSpec[] | null> {
  try {
    const res = await fetch(`${API_BASE_URL}/api/widgets/order`, {
      method: "PUT",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ ordered_ids: orderedIds }),
      signal: AbortSignal.timeout(5000),
    });
    if (!res.ok) return null;
    const data = (await res.json()) as { widgets?: WidgetSpec[] };
    return data.widgets ?? [];
  } catch {
    return null;
  }
}

export async function clearSavedWidgets(): Promise<boolean> {
  try {
    const res = await fetch(`${API_BASE_URL}/api/widgets`, {
      method: "DELETE",
      signal: AbortSignal.timeout(5000),
    });
    return res.ok;
  } catch {
    return false;
  }
}

// ---------------------------------------------------------------------------
// Chat API
// ---------------------------------------------------------------------------

export async function sendChatMessage(
  message: string,
  history: ChatHistoryPayload[] = []
): Promise<ChatApiReply> {
  try {
    const res = await fetch(`${API_BASE_URL}/api/chat`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ message, history: history.slice(-6) }),
      signal: AbortSignal.timeout(60000),
    });

    const data = (await res.json().catch(() => null)) as {
      content?: string;
      widgets?: WidgetSpec[];
      dashboard_updated?: boolean;
      tools_used?: string[];
      mode?: "text" | "widgets";
    } | null;

    if (!res.ok) {
      return {
        content:
          "Sorry, I couldn't process that request right now. Please try again.",
        widgets: [],
        dashboardUpdated: false,
        toolsUsed: [],
        mode: "text",
        source: "error",
      };
    }

    const widgets = data?.widgets ?? [];
    const dashboardUpdated = Boolean(data?.dashboard_updated);
    return {
      content: data?.content ?? "",
      widgets,
      dashboardUpdated,
      toolsUsed: data?.tools_used ?? [],
      mode: dashboardUpdated ? "widgets" : (data?.mode ?? "text"),
      source: "fastapi",
    };
  } catch {
    return {
      content:
        "Unable to connect right now. Please check your connection and try again.",
      widgets: [],
      dashboardUpdated: false,
      toolsUsed: [],
      mode: "text",
      source: "error",
    };
  }
}

// ---------------------------------------------------------------------------
// Products CRUD API
// ---------------------------------------------------------------------------

export async function fetchProducts(params: {
  q?: string;
  category?: string;
  page?: number;
  page_size?: number;
}): Promise<PaginatedResponse<ProductRecord>> {
  const qs = new URLSearchParams();
  if (params.q) qs.set("q", params.q);
  if (params.category && params.category !== "All") qs.set("category", params.category);
  qs.set("page", String(params.page ?? 1));
  qs.set("page_size", String(params.page_size ?? 15));

  const res = await fetch(`${API_BASE_URL}/api/products?${qs.toString()}`, {
    cache: "no-store",
  });
  if (!res.ok) throw new Error(await parseErrorDetail(res, "Failed to load products."));
  return (await res.json()) as PaginatedResponse<ProductRecord>;
}

export async function createProductApi(
  payload: Omit<ProductRecord, "id" | "created_at">
): Promise<ProductRecord> {
  const res = await fetch(`${API_BASE_URL}/api/products`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
  if (!res.ok) throw new Error(await parseErrorDetail(res, "Failed to create product."));
  return (await res.json()) as ProductRecord;
}

export async function updateProductApi(
  id: number,
  payload: Partial<Omit<ProductRecord, "id" | "created_at">>
): Promise<ProductRecord> {
  const res = await fetch(`${API_BASE_URL}/api/products/${id}`, {
    method: "PUT",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
  if (!res.ok) throw new Error(await parseErrorDetail(res, "Failed to update product."));
  return (await res.json()) as ProductRecord;
}

export async function deleteProductApi(id: number): Promise<void> {
  const res = await fetch(`${API_BASE_URL}/api/products/${id}`, {
    method: "DELETE",
  });
  if (!res.ok) throw new Error(await parseErrorDetail(res, "Failed to delete product."));
}

// ---------------------------------------------------------------------------
// Customers CRUD API
// ---------------------------------------------------------------------------

export async function fetchCustomers(params: {
  q?: string;
  segment?: string;
  page?: number;
  page_size?: number;
}): Promise<PaginatedResponse<CustomerRecord>> {
  const qs = new URLSearchParams();
  if (params.q) qs.set("q", params.q);
  if (params.segment && params.segment !== "All") qs.set("segment", params.segment);
  qs.set("page", String(params.page ?? 1));
  qs.set("page_size", String(params.page_size ?? 15));

  const res = await fetch(`${API_BASE_URL}/api/customers?${qs.toString()}`, {
    cache: "no-store",
  });
  if (!res.ok) throw new Error(await parseErrorDetail(res, "Failed to load customers."));
  return (await res.json()) as PaginatedResponse<CustomerRecord>;
}

export async function createCustomerApi(
  payload: Omit<CustomerRecord, "id" | "created_at">
): Promise<CustomerRecord> {
  const res = await fetch(`${API_BASE_URL}/api/customers`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
  if (!res.ok) throw new Error(await parseErrorDetail(res, "Failed to create customer."));
  return (await res.json()) as CustomerRecord;
}

export async function updateCustomerApi(
  id: number,
  payload: Partial<Omit<CustomerRecord, "id" | "created_at">>
): Promise<CustomerRecord> {
  const res = await fetch(`${API_BASE_URL}/api/customers/${id}`, {
    method: "PUT",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
  if (!res.ok) throw new Error(await parseErrorDetail(res, "Failed to update customer."));
  return (await res.json()) as CustomerRecord;
}

export async function deleteCustomerApi(id: number): Promise<void> {
  const res = await fetch(`${API_BASE_URL}/api/customers/${id}`, {
    method: "DELETE",
  });
  if (!res.ok) throw new Error(await parseErrorDetail(res, "Failed to delete customer."));
}

// ---------------------------------------------------------------------------
// Orders CRUD API
// ---------------------------------------------------------------------------

export async function fetchOrders(params: {
  q?: string;
  status?: string;
  page?: number;
  page_size?: number;
}): Promise<PaginatedResponse<OrderRecord>> {
  const qs = new URLSearchParams();
  if (params.q) qs.set("q", params.q);
  if (params.status && params.status !== "All") qs.set("status", params.status);
  qs.set("page", String(params.page ?? 1));
  qs.set("page_size", String(params.page_size ?? 15));

  const res = await fetch(`${API_BASE_URL}/api/orders?${qs.toString()}`, {
    cache: "no-store",
  });
  if (!res.ok) throw new Error(await parseErrorDetail(res, "Failed to load orders."));
  return (await res.json()) as PaginatedResponse<OrderRecord>;
}

export async function createOrderApi(payload: {
  customer_id: number;
  status: OrderRecord["status"];
  payment_method: OrderRecord["payment_method"];
  discount_amount: number;
  items: { product_id: number; quantity: number }[];
}): Promise<OrderRecord> {
  const res = await fetch(`${API_BASE_URL}/api/orders`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
  if (!res.ok) throw new Error(await parseErrorDetail(res, "Failed to create order."));
  return (await res.json()) as OrderRecord;
}

export async function updateOrderApi(
  id: number,
  payload: {
    customer_id?: number;
    status?: OrderRecord["status"];
    payment_method?: OrderRecord["payment_method"];
    discount_amount?: number;
    items?: { product_id: number; quantity: number }[];
  }
): Promise<OrderRecord> {
  const res = await fetch(`${API_BASE_URL}/api/orders/${id}`, {
    method: "PUT",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
  if (!res.ok) throw new Error(await parseErrorDetail(res, "Failed to update order."));
  return (await res.json()) as OrderRecord;
}

export interface BulkDeleteResponse {
  deleted_count: number;
  deleted_ids: number[];
  skipped_count: number;
  skipped_ids: number[];
  message: string;
}

export async function deleteOrderApi(id: number): Promise<void> {
  const res = await fetch(`${API_BASE_URL}/api/orders/${id}`, {
    method: "DELETE",
  });
  if (!res.ok) throw new Error(await parseErrorDetail(res, "Failed to delete order."));
}

export async function bulkDeleteProductsApi(ids: number[]): Promise<BulkDeleteResponse> {
  const res = await fetch(`${API_BASE_URL}/api/products/bulk-delete`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ ids }),
  });
  if (!res.ok) throw new Error(await parseErrorDetail(res, "Failed to delete selected products."));
  return (await res.json()) as BulkDeleteResponse;
}

export async function bulkDeleteCustomersApi(ids: number[]): Promise<BulkDeleteResponse> {
  const res = await fetch(`${API_BASE_URL}/api/customers/bulk-delete`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ ids }),
  });
  if (!res.ok) throw new Error(await parseErrorDetail(res, "Failed to delete selected customers."));
  return (await res.json()) as BulkDeleteResponse;
}

export async function bulkDeleteOrdersApi(ids: number[]): Promise<BulkDeleteResponse> {
  const res = await fetch(`${API_BASE_URL}/api/orders/bulk-delete`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ ids }),
  });
  if (!res.ok) throw new Error(await parseErrorDetail(res, "Failed to delete selected orders."));
  return (await res.json()) as BulkDeleteResponse;
}
