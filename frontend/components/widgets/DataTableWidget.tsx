"use client";

import React, { useMemo, useState } from "react";
import { ArrowDown, ArrowUp, ArrowUpDown, Search } from "lucide-react";
import type {
  DataTableWidgetSpec,
  TableColumn,
  TableRowValue,
} from "@/types/widgets";

function getBadgeStyle(value: string): string {
  const normalized = value.toLowerCase();
  if (
    normalized.includes("resolved") ||
    normalized.includes("completed") ||
    normalized.includes("active") ||
    normalized.includes("paid") ||
    normalized.includes("healthy")
  ) {
    return "bg-emerald-50 text-emerald-700 ring-emerald-600/20 dark:bg-emerald-950/60 dark:text-emerald-300 dark:ring-emerald-500/25";
  }
  if (
    normalized.includes("pending") ||
    normalized.includes("review") ||
    normalized.includes("escalated") ||
    normalized.includes("warning")
  ) {
    return "bg-amber-50 text-amber-700 ring-amber-600/20 dark:bg-amber-950/60 dark:text-amber-300 dark:ring-amber-500/25";
  }
  if (
    normalized.includes("failed") ||
    normalized.includes("cancelled") ||
    normalized.includes("error") ||
    normalized.includes("blocked")
  ) {
    return "bg-rose-50 text-rose-700 ring-rose-600/20 dark:bg-rose-950/60 dark:text-rose-300 dark:ring-rose-500/25";
  }
  return "bg-slate-100 text-slate-700 ring-slate-500/15 dark:bg-slate-800 dark:text-slate-300 dark:ring-slate-600/30";
}

function renderCell(col: TableColumn, value: TableRowValue | undefined) {
  if (value === undefined || value === null) return "—";

  switch (col.format) {
    case "mono":
      return (
        <span className="font-mono text-xs text-[var(--ink-secondary)]">
          {String(value)}
        </span>
      );
    case "currency": {
      const num = typeof value === "number" ? value : Number(value);
      return (
        <span className="font-medium tabular-nums text-[var(--ink-primary)]">
          {Number.isNaN(num)
            ? String(value)
            : `৳${num.toLocaleString("en-US", {
                minimumFractionDigits: num % 1 === 0 ? 0 : 2,
                maximumFractionDigits: 2,
              })}`}
        </span>
      );
    }
    case "number": {
      const num = typeof value === "number" ? value : Number(value);
      return (
        <span className="tabular-nums text-[var(--ink-secondary)]">
          {Number.isNaN(num) ? String(value) : num.toLocaleString("en-US")}
        </span>
      );
    }
    case "badge":
      return (
        <span
          className={`inline-flex items-center rounded-full px-2 py-0.5 text-[11px] font-medium ring-1 ring-inset ${getBadgeStyle(
            String(value)
          )}`}
        >
          {String(value)}
        </span>
      );
    case "progress": {
      const pct = Math.max(0, Math.min(100, Number(value) || 0));
      return (
        <div className="flex items-center gap-2 min-w-[96px]">
          <div className="h-1.5 flex-1 overflow-hidden rounded-full bg-[var(--surface-subtle)]">
            <div
              className="h-full rounded-full bg-teal-600 dark:bg-teal-400"
              style={{ width: `${pct}%` }}
            />
          </div>
          <span className="w-8 text-right text-[11px] tabular-nums text-[var(--ink-secondary)]">
            {pct}%
          </span>
        </div>
      );
    }
    default:
      return (
        <span className="text-[var(--ink-primary)]">{String(value)}</span>
      );
  }
}

export function DataTableWidget({
  spec,
  compact = false,
}: {
  spec: DataTableWidgetSpec;
  compact?: boolean;
}) {
  const [query, setQuery] = useState("");
  const [statusFilter, setStatusFilter] = useState<string>("All");
  const [sortKey, setSortKey] = useState<string | null>(null);
  const [sortDir, setSortDir] = useState<"asc" | "desc">("asc");

  const statusOptions = useMemo(() => {
    if (!spec.statusFilterKey) return [];
    const unique = Array.from(
      new Set(
        spec.rows
          .map((row) => String(row[spec.statusFilterKey!] ?? ""))
          .filter(Boolean)
      )
    );
    return ["All", ...unique];
  }, [spec.rows, spec.statusFilterKey]);

  const filteredAndSortedRows = useMemo(() => {
    const q = query.trim().toLowerCase();
    let rows = spec.rows.filter((row) => {
      if (
        spec.statusFilterKey &&
        statusFilter !== "All" &&
        String(row[spec.statusFilterKey]) !== statusFilter
      ) {
        return false;
      }
      if (!q) return true;
      return spec.columns.some((col) =>
        String(row[col.key] ?? "")
          .toLowerCase()
          .includes(q)
      );
    });

    if (sortKey) {
      rows = [...rows].sort((a, b) => {
        const av = a[sortKey];
        const bv = b[sortKey];
        if (typeof av === "number" && typeof bv === "number") {
          return sortDir === "asc" ? av - bv : bv - av;
        }
        const cmp = String(av ?? "").localeCompare(String(bv ?? ""));
        return sortDir === "asc" ? cmp : -cmp;
      });
    }

    return rows;
  }, [spec.rows, spec.columns, spec.statusFilterKey, query, statusFilter, sortKey, sortDir]);

  const handleSort = (key: string) => {
    if (sortKey === key) {
      setSortDir((prev) => (prev === "asc" ? "desc" : "asc"));
    } else {
      setSortKey(key);
      setSortDir("asc");
    }
  };

  return (
    <div className="overflow-hidden rounded-xl border border-[var(--border-subtle)] bg-[var(--surface-card)]">
      {/* Header */}
      <div className="flex flex-col gap-3 border-b border-[var(--border-subtle)] p-4 sm:flex-row sm:items-center sm:justify-between sm:px-5">
        <div>
          <h3 className="text-sm font-semibold text-[var(--ink-primary)]">
            {spec.title}
          </h3>
          {spec.subtitle && (
            <p className="mt-0.5 text-xs text-[var(--ink-muted)]">
              {spec.subtitle}
            </p>
          )}
        </div>

        <div className="flex flex-wrap items-center gap-2">
          {statusOptions.length > 0 && (
            <div className="inline-flex flex-wrap items-center gap-1 rounded-lg border border-[var(--border-subtle)] bg-[var(--surface-subtle)] p-0.5">
              {statusOptions.map((option) => (
                <button
                  key={option}
                  type="button"
                  onClick={() => setStatusFilter(option)}
                  className={`rounded-md px-2 py-1 text-[11px] font-medium transition-colors ${
                    statusFilter === option
                      ? "bg-[var(--surface-card)] text-[var(--ink-primary)] shadow-xs"
                      : "text-[var(--ink-muted)] hover:text-[var(--ink-primary)]"
                  }`}
                >
                  {option}
                </button>
              ))}
            </div>
          )}

          {spec.searchable !== false && (
            <div className="relative">
              <Search className="pointer-events-none absolute left-2.5 top-1/2 h-3.5 w-3.5 -translate-y-1/2 text-[var(--ink-muted)]" />
              <input
                type="text"
                value={query}
                onChange={(e) => setQuery(e.target.value)}
                placeholder="Filter rows..."
                className="h-8 w-44 rounded-lg border border-[var(--border-subtle)] bg-[var(--surface-canvas)] pl-8 pr-2.5 text-xs text-[var(--ink-primary)] placeholder:text-[var(--ink-muted)] focus:border-teal-600 focus:outline-none"
              />
            </div>
          )}
        </div>
      </div>

      {/* Table */}
      <div className="overflow-x-auto">
        <table className="w-full border-collapse text-left text-xs">
          <thead>
            <tr className="border-b border-[var(--border-subtle)] bg-[var(--surface-subtle)]/65">
              {spec.columns.map((col) => {
                const alignClass =
                  col.align === "right"
                    ? "text-right"
                    : col.align === "center"
                      ? "text-center"
                      : "text-left";
                const isSortable = col.sortable !== false;

                return (
                  <th
                    key={col.key}
                    className={`whitespace-nowrap font-medium text-[var(--ink-secondary)] ${
                      compact ? "px-3 py-2.5" : "px-4 py-3"
                    } ${alignClass}`}
                  >
                    {isSortable ? (
                      <button
                        type="button"
                        onClick={() => handleSort(col.key)}
                        className={`inline-flex items-center gap-1 hover:text-[var(--ink-primary)] ${
                          col.align === "right" ? "flex-row-reverse" : ""
                        }`}
                      >
                        <span>{col.label}</span>
                        {sortKey === col.key ? (
                          sortDir === "asc" ? (
                            <ArrowUp className="h-3 w-3 text-teal-600" />
                          ) : (
                            <ArrowDown className="h-3 w-3 text-teal-600" />
                          )
                        ) : (
                          <ArrowUpDown className="h-3 w-3 opacity-40" />
                        )}
                      </button>
                    ) : (
                      col.label
                    )}
                  </th>
                );
              })}
            </tr>
          </thead>
          <tbody className="divide-y divide-[var(--border-subtle)]">
            {filteredAndSortedRows.length === 0 ? (
              <tr>
                <td
                  colSpan={spec.columns.length}
                  className="px-4 py-8 text-center text-xs text-[var(--ink-muted)]"
                >
                  No matching records found.
                </td>
              </tr>
            ) : (
              filteredAndSortedRows.map((row) => (
                <tr
                  key={row.id}
                  className="transition-colors hover:bg-[var(--surface-subtle)]/50"
                >
                  {spec.columns.map((col) => {
                    const alignClass =
                      col.align === "right"
                        ? "text-right"
                        : col.align === "center"
                          ? "text-center"
                          : "text-left";

                    return (
                      <td
                        key={`${row.id}-${col.key}`}
                        className={`whitespace-nowrap ${
                          compact ? "px-3 py-2.5" : "px-4 py-3"
                        } ${alignClass}`}
                      >
                        {renderCell(col, row[col.key])}
                      </td>
                    );
                  })}
                </tr>
              ))
            )}
          </tbody>
        </table>
      </div>

      {/* Footer */}
      <div className="flex items-center justify-between border-t border-[var(--border-subtle)] bg-[var(--surface-subtle)]/40 px-4 py-2 text-[11px] text-[var(--ink-muted)] sm:px-5">
        <span>
          Showing{" "}
          <strong className="font-medium text-[var(--ink-secondary)]">
            {filteredAndSortedRows.length}
          </strong>{" "}
          of {spec.rows.length} rows
        </span>
        {sortKey && (
          <span>
            Sorted by <span className="font-medium">{sortKey}</span> ({sortDir})
          </span>
        )}
      </div>
    </div>
  );
}
