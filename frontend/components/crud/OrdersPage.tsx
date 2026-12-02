"use client";

import React, { useCallback, useEffect, useMemo, useState } from "react";
import {
  ChevronLeft,
  ChevronRight,
  Pencil,
  Plus,
  Search,
  Trash2,
  X,
} from "lucide-react";
import {
  bulkDeleteOrdersApi,
  createOrderApi,
  deleteOrderApi,
  fetchCustomers,
  fetchOrders,
  fetchProducts,
  updateOrderApi,
  type CustomerRecord,
  type OrderRecord,
  type ProductRecord,
} from "@/lib/api";
import { TableSkeletonRows } from "@/components/ui/Skeleton";

const ORDER_STATUSES: OrderRecord["status"][] = [
  "Pending",
  "Processing",
  "Shipped",
  "Completed",
  "Cancelled",
  "Refunded",
];

const PAYMENT_METHODS: OrderRecord["payment_method"][] = [
  "Card",
  "Bank Transfer",
  "Mobile Pay",
  "Invoice",
];

function getStatusBadge(status: OrderRecord["status"]): string {
  switch (status) {
    case "Completed":
    case "Shipped":
      return "bg-emerald-50 text-emerald-700 dark:bg-emerald-950/60 dark:text-emerald-300";
    case "Pending":
    case "Processing":
      return "bg-amber-50 text-amber-700 dark:bg-amber-950/60 dark:text-amber-300";
    case "Cancelled":
    case "Refunded":
      return "bg-rose-50 text-rose-700 dark:bg-rose-950/60 dark:text-rose-300";
  }
}

interface DraftLineItem {
  product_id: number;
  quantity: number;
}

export function OrdersPage() {
  const [items, setItems] = useState<OrderRecord[]>([]);
  const [total, setTotal] = useState(0);
  const [page, setPage] = useState(1);
  const pageSize = 15;

  const [query, setQuery] = useState("");
  const [status, setStatus] = useState("All");
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [selectedIds, setSelectedIds] = useState<Set<number>>(new Set());
  const [bulkDeleting, setBulkDeleting] = useState(false);

  const [customers, setCustomers] = useState<CustomerRecord[]>([]);
  const [products, setProducts] = useState<ProductRecord[]>([]);

  const [modalOpen, setModalOpen] = useState(false);
  const [editing, setEditing] = useState<OrderRecord | null>(null);
  const [customerId, setCustomerId] = useState<number>(0);
  const [orderStatus, setOrderStatus] = useState<OrderRecord["status"]>("Pending");
  const [paymentMethod, setPaymentMethod] = useState<OrderRecord["payment_method"]>("Card");
  const [discountAmount, setDiscountAmount] = useState<string>("0");
  const [draftItems, setDraftItems] = useState<DraftLineItem[]>([]);
  const [saving, setSaving] = useState(false);
  const [formError, setFormError] = useState<string | null>(null);

  const load = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const res = await fetchOrders({
        q: query.trim() || undefined,
        status,
        page,
        page_size: pageSize,
      });
      setItems(res.items);
      setTotal(res.total);
      setSelectedIds(new Set());
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load orders.");
    } finally {
      setLoading(false);
    }
  }, [query, status, page]);

  useEffect(() => {
    const timer = window.setTimeout(() => {
      load();
    }, 180);
    return () => window.clearTimeout(timer);
  }, [load]);

  const loadLookups = useCallback(async (): Promise<{
    customersList: CustomerRecord[];
    productsList: ProductRecord[];
  }> => {
    if (customers.length > 0 && products.length > 0) {
      return { customersList: customers, productsList: products };
    }
    try {
      const [cRes, pRes] = await Promise.all([
        fetchCustomers({ page: 1, page_size: 200 }),
        fetchProducts({ page: 1, page_size: 200 }),
      ]);
      setCustomers(cRes.items);
      setProducts(pRes.items);
      return { customersList: cRes.items, productsList: pRes.items };
    } catch {
      return { customersList: customers, productsList: products };
    }
  }, [customers, products]);

  const productMap = useMemo(() => {
    const map = new Map<number, ProductRecord>();
    products.forEach((p) => map.set(p.id, p));
    return map;
  }, [products]);

  const estimatedSubtotal = useMemo(() => {
    return draftItems.reduce((sum, li) => {
      const prod = productMap.get(li.product_id);
      return sum + (prod ? prod.price * li.quantity : 0);
    }, 0);
  }, [draftItems, productMap]);

  const estimatedTotal = Math.max(
    0,
    estimatedSubtotal - (Number(discountAmount) || 0)
  );

  const totalPages = Math.max(1, Math.ceil(total / pageSize));

  const openCreate = async () => {
    const { customersList, productsList } = await loadLookups();
    setEditing(null);
    setFormError(null);
    setCustomerId(customersList[0]?.id ?? 0);
    setOrderStatus("Pending");
    setPaymentMethod("Card");
    setDiscountAmount("0");
    setDraftItems(
      productsList[0] ? [{ product_id: productsList[0].id, quantity: 1 }] : []
    );
    setModalOpen(true);
  };

  const openEdit = async (o: OrderRecord) => {
    await loadLookups();
    setEditing(o);
    setFormError(null);
    setCustomerId(o.customer_id);
    setOrderStatus(o.status);
    setPaymentMethod(o.payment_method);
    setDiscountAmount(String(o.discount_amount));
    setDraftItems(
      o.items.map((it) => ({ product_id: it.product_id, quantity: it.quantity }))
    );
    setModalOpen(true);
  };

  const addLineItem = () => {
    if (products.length === 0) return;
    setDraftItems((prev) => [...prev, { product_id: products[0].id, quantity: 1 }]);
  };

  const updateLineItem = (idx: number, patch: Partial<DraftLineItem>) => {
    setDraftItems((prev) =>
      prev.map((item, i) => (i === idx ? { ...item, ...patch } : item))
    );
  };

  const removeLineItem = (idx: number) => {
    setDraftItems((prev) => prev.filter((_, i) => i !== idx));
  };

  const handleSave = async (e: React.FormEvent) => {
    e.preventDefault();
    setFormError(null);
    if (!customerId) {
      setFormError("Please select a customer.");
      return;
    }
    if (draftItems.length === 0) {
      setFormError("Add at least one product line item.");
      return;
    }
    const discount = Number(discountAmount) || 0;
    if (discount < 0) {
      setFormError("Discount cannot be negative.");
      return;
    }

    setSaving(true);
    try {
      const payload = {
        customer_id: customerId,
        status: orderStatus,
        payment_method: paymentMethod,
        discount_amount: discount,
        items: draftItems.map((li) => ({
          product_id: li.product_id,
          quantity: Math.max(1, Math.floor(li.quantity)),
        })),
      };
      if (editing) {
        await updateOrderApi(editing.id, payload);
      } else {
        await createOrderApi(payload);
      }
      setModalOpen(false);
      await load();
    } catch (err) {
      setFormError(err instanceof Error ? err.message : "Could not save order.");
    } finally {
      setSaving(false);
    }
  };

  const handleDelete = async (o: OrderRecord) => {
    if (!window.confirm(`Delete order ${o.order_number}?`)) return;
    setError(null);
    try {
      await deleteOrderApi(o.id);
      await load();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not delete order.");
    }
  };

  const allOnPageSelected =
    items.length > 0 && items.every((item) => selectedIds.has(item.id));

  const toggleSelectAll = () => {
    if (allOnPageSelected) {
      setSelectedIds(new Set());
    } else {
      setSelectedIds(new Set(items.map((item) => item.id)));
    }
  };

  const toggleSelectRow = (id: number) => {
    setSelectedIds((prev) => {
      const next = new Set(prev);
      if (next.has(id)) next.delete(id);
      else next.add(id);
      return next;
    });
  };

  const handleBulkDelete = async () => {
    const ids = Array.from(selectedIds);
    if (ids.length === 0) return;
    if (!window.confirm(`Delete ${ids.length} selected order(s)?`)) return;
    setBulkDeleting(true);
    setError(null);
    try {
      await bulkDeleteOrdersApi(ids);
      setSelectedIds(new Set());
      await load();
    } catch (err) {
      setError(
        err instanceof Error ? err.message : "Could not delete selected orders."
      );
    } finally {
      setBulkDeleting(false);
    }
  };

  return (
    <div className="space-y-4">
      {/* Toolbar */}
      <div className="flex flex-col gap-3 rounded-xl border border-[var(--border-subtle)] bg-[var(--surface-card)] p-4 sm:flex-row sm:items-center sm:justify-between">
        <div className="flex flex-wrap items-center gap-2.5">
          <div className="relative">
            <Search className="pointer-events-none absolute left-3 top-1/2 h-3.5 w-3.5 -translate-y-1/2 text-[var(--ink-muted)]" />
            <input
              type="text"
              value={query}
              onChange={(e) => {
                setQuery(e.target.value);
                setPage(1);
              }}
              placeholder="Search order # or customer..."
              className="h-9 w-60 rounded-lg border border-[var(--border-subtle)] bg-[var(--surface-canvas)] pl-9 pr-3 text-xs text-[var(--ink-primary)] placeholder:text-[var(--ink-muted)] focus:border-teal-600 focus:outline-none"
            />
          </div>

          <select
            value={status}
            onChange={(e) => {
              setStatus(e.target.value);
              setPage(1);
            }}
            className="h-9 rounded-lg border border-[var(--border-subtle)] bg-[var(--surface-canvas)] px-3 text-xs text-[var(--ink-primary)] focus:border-teal-600 focus:outline-none"
          >
            <option value="All">All Statuses</option>
            {ORDER_STATUSES.map((st) => (
              <option key={st} value={st}>
                {st}
              </option>
            ))}
          </select>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          {selectedIds.size > 0 && (
            <>
              <button
                type="button"
                disabled={bulkDeleting}
                onClick={handleBulkDelete}
                className="inline-flex h-9 items-center gap-1.5 rounded-lg bg-rose-600 px-3 text-xs font-medium text-white transition-colors hover:bg-rose-700 disabled:opacity-50"
              >
                <Trash2 className="h-3.5 w-3.5" />
                {bulkDeleting
                  ? "Deleting..."
                  : `Delete Selected (${selectedIds.size})`}
              </button>
              <button
                type="button"
                onClick={() => setSelectedIds(new Set())}
                className="h-9 rounded-lg border border-[var(--border-subtle)] px-2.5 text-xs font-medium text-[var(--ink-secondary)] hover:bg-[var(--surface-subtle)]"
              >
                Clear
              </button>
            </>
          )}

          <button
            type="button"
            onClick={openCreate}
            className="inline-flex h-9 items-center justify-center gap-1.5 rounded-lg bg-teal-600 px-3.5 text-xs font-medium text-white transition-colors hover:bg-teal-700"
          >
            <Plus className="h-3.5 w-3.5" />
            New Order
          </button>
        </div>
      </div>

      {error && (
        <div className="flex items-center justify-between rounded-lg border border-rose-200 bg-rose-50 px-4 py-2.5 text-xs text-rose-700 dark:border-rose-900/50 dark:bg-rose-950/30 dark:text-rose-300">
          <span>{error}</span>
          <button type="button" onClick={() => setError(null)} aria-label="Dismiss error">
            <X className="h-3.5 w-3.5" />
          </button>
        </div>
      )}

      {/* Table */}
      <div className="overflow-hidden rounded-xl border border-[var(--border-subtle)] bg-[var(--surface-card)]">
        <div className="overflow-x-auto">
          <table className="w-full border-collapse text-left text-xs">
            <thead>
              <tr className="border-b border-[var(--border-subtle)] bg-[var(--surface-subtle)]/70 text-[var(--ink-secondary)]">
                <th className="w-10 px-4 py-3">
                  <input
                    type="checkbox"
                    checked={allOnPageSelected}
                    onChange={toggleSelectAll}
                    aria-label="Select all orders"
                    className="h-3.5 w-3.5 rounded accent-teal-600"
                  />
                </th>
                <th className="px-4 py-3 font-medium">Order #</th>
                <th className="px-4 py-3 font-medium">Customer</th>
                <th className="px-4 py-3 text-right font-medium">Items</th>
                <th className="px-4 py-3 font-medium">Payment</th>
                <th className="px-4 py-3 text-right font-medium">Total</th>
                <th className="px-4 py-3 font-medium">Status</th>
                <th className="px-4 py-3 font-medium">Date</th>
                <th className="px-4 py-3 text-right font-medium">Actions</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-[var(--border-subtle)]">
              {loading ? (
                <TableSkeletonRows columns={8} rows={8} hasCheckbox />
              ) : items.length === 0 ? (
                <tr>
                  <td colSpan={9} className="px-4 py-10 text-center text-[var(--ink-muted)]">
                    No orders found.
                  </td>
                </tr>
              ) : (
                items.map((o) => (
                  <tr
                    key={o.id}
                    className={`transition-colors hover:bg-[var(--surface-subtle)]/40 ${
                      selectedIds.has(o.id) ? "bg-[var(--accent-soft)]/50" : ""
                    }`}
                  >
                    <td className="w-10 px-4 py-3">
                      <input
                        type="checkbox"
                        checked={selectedIds.has(o.id)}
                        onChange={() => toggleSelectRow(o.id)}
                        aria-label={`Select order ${o.order_number}`}
                        className="h-3.5 w-3.5 rounded accent-teal-600"
                      />
                    </td>
                    <td className="whitespace-nowrap px-4 py-3 font-mono text-[11px] font-medium text-[var(--ink-primary)]">
                      {o.order_number}
                    </td>
                    <td className="whitespace-nowrap px-4 py-3">
                      <div className="font-medium text-[var(--ink-primary)]">
                        {o.customer_name}
                      </div>
                      <div className="text-[11px] text-[var(--ink-muted)]">
                        {o.customer_email}
                      </div>
                    </td>
                    <td className="whitespace-nowrap px-4 py-3 text-right tabular-nums text-[var(--ink-secondary)]">
                      {o.items.length}
                    </td>
                    <td className="whitespace-nowrap px-4 py-3 text-[var(--ink-secondary)]">
                      {o.payment_method}
                    </td>
                    <td className="whitespace-nowrap px-4 py-3 text-right font-medium tabular-nums text-[var(--ink-primary)]">
                      ৳{o.total_amount.toLocaleString("en-US", { minimumFractionDigits: 2, maximumFractionDigits: 2 })}
                    </td>
                    <td className="whitespace-nowrap px-4 py-3">
                      <span
                        className={`inline-flex rounded-full px-2.5 py-0.5 text-[11px] font-medium ${getStatusBadge(
                          o.status
                        )}`}
                      >
                        {o.status}
                      </span>
                    </td>
                    <td className="whitespace-nowrap px-4 py-3 tabular-nums text-[var(--ink-muted)]">
                      {new Date(o.ordered_at).toLocaleDateString("en-US", {
                        month: "short",
                        day: "numeric",
                        year: "numeric",
                      })}
                    </td>
                    <td className="whitespace-nowrap px-4 py-3 text-right">
                      <div className="inline-flex items-center gap-1">
                        <button
                          type="button"
                          onClick={() => openEdit(o)}
                          className="rounded-md p-1.5 text-[var(--ink-muted)] hover:bg-[var(--surface-subtle)] hover:text-[var(--ink-primary)]"
                          title="Edit order"
                        >
                          <Pencil className="h-3.5 w-3.5" />
                        </button>
                        <button
                          type="button"
                          onClick={() => handleDelete(o)}
                          className="rounded-md p-1.5 text-[var(--ink-muted)] hover:bg-rose-50 hover:text-rose-600 dark:hover:bg-rose-950/40"
                          title="Delete order"
                        >
                          <Trash2 className="h-3.5 w-3.5" />
                        </button>
                      </div>
                    </td>
                  </tr>
                ))
              )}
            </tbody>
          </table>
        </div>

        {/* Pagination */}
        <div className="flex items-center justify-between border-t border-[var(--border-subtle)] bg-[var(--surface-subtle)]/40 px-4 py-2.5 text-xs text-[var(--ink-muted)]">
          <span>
            Showing <strong className="text-[var(--ink-primary)]">{items.length}</strong> of{" "}
            <strong className="text-[var(--ink-primary)]">{total}</strong> orders
          </span>
          <div className="flex items-center gap-2">
            <button
              type="button"
              disabled={page <= 1}
              onClick={() => setPage((p) => Math.max(1, p - 1))}
              className="inline-flex h-7 w-7 items-center justify-center rounded-md border border-[var(--border-subtle)] bg-[var(--surface-card)] disabled:opacity-40"
            >
              <ChevronLeft className="h-3.5 w-3.5" />
            </button>
            <span className="tabular-nums">
              {page} / {totalPages}
            </span>
            <button
              type="button"
              disabled={page >= totalPages}
              onClick={() => setPage((p) => Math.min(totalPages, p + 1))}
              className="inline-flex h-7 w-7 items-center justify-center rounded-md border border-[var(--border-subtle)] bg-[var(--surface-card)] disabled:opacity-40"
            >
              <ChevronRight className="h-3.5 w-3.5" />
            </button>
          </div>
        </div>
      </div>

      {/* Create / Edit Order Modal */}
      {modalOpen && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/40 p-4 backdrop-blur-[1px]">
          <div className="max-h-[90vh] w-full max-w-2xl overflow-y-auto rounded-2xl border border-[var(--border-subtle)] bg-[var(--surface-card)] p-5 shadow-2xl">
            <div className="flex items-center justify-between border-b border-[var(--border-subtle)] pb-3">
              <h2 className="text-sm font-semibold text-[var(--ink-primary)]">
                {editing ? `Edit Order ${editing.order_number}` : "Create Order"}
              </h2>
              <button
                type="button"
                onClick={() => setModalOpen(false)}
                className="rounded-md p-1 text-[var(--ink-muted)] hover:bg-[var(--surface-subtle)]"
              >
                <X className="h-4 w-4" />
              </button>
            </div>

            <form onSubmit={handleSave} className="mt-4 space-y-4">
              {formError && (
                <div className="rounded-lg bg-rose-50 px-3 py-2 text-xs text-rose-700 dark:bg-rose-950/40 dark:text-rose-300">
                  {formError}
                </div>
              )}

              <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
                <label className="space-y-1 text-xs">
                  <span className="font-medium text-[var(--ink-secondary)]">Customer</span>
                  <select
                    value={customerId}
                    onChange={(e) => setCustomerId(Number(e.target.value))}
                    className="h-9 w-full rounded-lg border border-[var(--border-subtle)] bg-[var(--surface-canvas)] px-3 text-xs text-[var(--ink-primary)] focus:border-teal-600 focus:outline-none"
                  >
                    {customers.map((c) => (
                      <option key={c.id} value={c.id}>
                        {c.full_name} ({c.segment})
                      </option>
                    ))}
                  </select>
                </label>

                <label className="space-y-1 text-xs">
                  <span className="font-medium text-[var(--ink-secondary)]">Status</span>
                  <select
                    value={orderStatus}
                    onChange={(e) =>
                      setOrderStatus(e.target.value as OrderRecord["status"])
                    }
                    className="h-9 w-full rounded-lg border border-[var(--border-subtle)] bg-[var(--surface-canvas)] px-3 text-xs text-[var(--ink-primary)] focus:border-teal-600 focus:outline-none"
                  >
                    {ORDER_STATUSES.map((st) => (
                      <option key={st} value={st}>
                        {st}
                      </option>
                    ))}
                  </select>
                </label>
              </div>

              <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
                <label className="space-y-1 text-xs">
                  <span className="font-medium text-[var(--ink-secondary)]">
                    Payment Method
                  </span>
                  <select
                    value={paymentMethod}
                    onChange={(e) =>
                      setPaymentMethod(
                        e.target.value as OrderRecord["payment_method"]
                      )
                    }
                    className="h-9 w-full rounded-lg border border-[var(--border-subtle)] bg-[var(--surface-canvas)] px-3 text-xs text-[var(--ink-primary)] focus:border-teal-600 focus:outline-none"
                  >
                    {PAYMENT_METHODS.map((pm) => (
                      <option key={pm} value={pm}>
                        {pm}
                      </option>
                    ))}
                  </select>
                </label>

                <label className="space-y-1 text-xs">
                  <span className="font-medium text-[var(--ink-secondary)]">
                    Discount (৳)
                  </span>
                  <input
                    type="number"
                    step="0.01"
                    min="0"
                    value={discountAmount}
                    onChange={(e) => setDiscountAmount(e.target.value)}
                    className="h-9 w-full rounded-lg border border-[var(--border-subtle)] bg-[var(--surface-canvas)] px-3 text-xs text-[var(--ink-primary)] focus:border-teal-600 focus:outline-none"
                  />
                </label>
              </div>

              {/* Line Items */}
              <div className="space-y-2">
                <div className="flex items-center justify-between">
                  <span className="text-xs font-medium text-[var(--ink-secondary)]">
                    Order Items
                  </span>
                  <button
                    type="button"
                    onClick={addLineItem}
                    className="inline-flex items-center gap-1 rounded-md bg-[var(--accent-soft)] px-2 py-1 text-[11px] font-medium text-teal-700 hover:bg-teal-100 dark:text-teal-300"
                  >
                    <Plus className="h-3 w-3" />
                    Add Item
                  </button>
                </div>

                <div className="space-y-2">
                  {draftItems.map((li, idx) => (
                    <div
                      key={idx}
                      className="flex items-center gap-2 rounded-lg border border-[var(--border-subtle)] bg-[var(--surface-canvas)] p-2"
                    >
                      <select
                        value={li.product_id}
                        onChange={(e) =>
                          updateLineItem(idx, { product_id: Number(e.target.value) })
                        }
                        className="h-8 min-w-0 flex-1 rounded-md border border-[var(--border-subtle)] bg-[var(--surface-card)] px-2 text-xs text-[var(--ink-primary)] focus:border-teal-600 focus:outline-none"
                      >
                        {products.map((p) => (
                          <option key={p.id} value={p.id}>
                            {p.name} — ৳{p.price.toFixed(2)}
                          </option>
                        ))}
                      </select>
                      <input
                        type="number"
                        min="1"
                        value={li.quantity}
                        onChange={(e) =>
                          updateLineItem(idx, {
                            quantity: Math.max(1, Number(e.target.value) || 1),
                          })
                        }
                        className="h-8 w-20 rounded-md border border-[var(--border-subtle)] bg-[var(--surface-card)] px-2 text-right text-xs tabular-nums text-[var(--ink-primary)] focus:border-teal-600 focus:outline-none"
                      />
                      <button
                        type="button"
                        disabled={draftItems.length <= 1}
                        onClick={() => removeLineItem(idx)}
                        className="rounded-md p-1.5 text-[var(--ink-muted)] hover:text-rose-600 disabled:opacity-30"
                        title="Remove item"
                      >
                        <Trash2 className="h-3.5 w-3.5" />
                      </button>
                    </div>
                  ))}
                </div>
              </div>

              {/* Live Totals */}
              <div className="flex items-center justify-between rounded-lg bg-[var(--surface-subtle)] px-4 py-2.5 text-xs">
                <span className="text-[var(--ink-secondary)]">
                  Subtotal:{" "}
                  <strong className="tabular-nums text-[var(--ink-primary)]">
                    ৳{estimatedSubtotal.toFixed(2)}
                  </strong>
                </span>
                <span className="text-[var(--ink-secondary)]">
                  Total:{" "}
                  <strong className="text-sm tabular-nums text-teal-700 dark:text-teal-300">
                    ৳{estimatedTotal.toFixed(2)}
                  </strong>
                </span>
              </div>

              <div className="flex items-center justify-end gap-2 border-t border-[var(--border-subtle)] pt-3">
                <button
                  type="button"
                  onClick={() => setModalOpen(false)}
                  className="h-9 rounded-lg border border-[var(--border-subtle)] px-3.5 text-xs font-medium text-[var(--ink-secondary)] hover:bg-[var(--surface-subtle)]"
                >
                  Cancel
                </button>
                <button
                  type="submit"
                  disabled={saving}
                  className="h-9 rounded-lg bg-teal-600 px-4 text-xs font-medium text-white hover:bg-teal-700 disabled:opacity-50"
                >
                  {saving ? "Saving..." : editing ? "Save Changes" : "Create Order"}
                </button>
              </div>
            </form>
          </div>
        </div>
      )}
    </div>
  );
}
