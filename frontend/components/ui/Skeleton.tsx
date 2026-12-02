"use client";

import React from "react";

export function SkeletonBox({ className = "" }: { className?: string }) {
  return (
    <div
      className={`animate-pulse rounded-md bg-[var(--surface-subtle)] ${className}`}
    />
  );
}

export function TableSkeletonRows({
  columns,
  rows = 8,
  hasCheckbox = true,
}: {
  columns: number;
  rows?: number;
  hasCheckbox?: boolean;
}) {
  return (
    <>
      {Array.from({ length: rows }).map((_, rIdx) => (
        <tr key={rIdx} className="border-b border-[var(--border-subtle)] last:border-b-0">
          {hasCheckbox && (
            <td className="w-10 px-4 py-3.5">
              <SkeletonBox className="h-4 w-4 rounded" />
            </td>
          )}
          {Array.from({ length: columns }).map((__, cIdx) => {
            const widthClass =
              cIdx === 0
                ? "w-24"
                : cIdx === 1
                  ? "w-44"
                  : cIdx === columns - 1
                    ? "ml-auto w-14"
                    : cIdx % 2 === 0
                      ? "w-20"
                      : "w-28";
            return (
              <td key={cIdx} className="px-4 py-3.5">
                <SkeletonBox className={`h-3.5 ${widthClass}`} />
              </td>
            );
          })}
        </tr>
      ))}
    </>
  );
}

export function DashboardSkeleton() {
  return (
    <div className="space-y-5">
      {/* KPI Cards Skeleton */}
      <div className="grid grid-cols-1 gap-3.5 sm:grid-cols-2 xl:grid-cols-4">
        {Array.from({ length: 4 }).map((_, i) => (
          <div
            key={i}
            className="rounded-xl border border-[var(--border-subtle)] bg-[var(--surface-card)] p-5"
          >
            <div className="flex items-center justify-between">
              <SkeletonBox className="h-3.5 w-24" />
              <SkeletonBox className="h-7 w-7 rounded-lg" />
            </div>
            <SkeletonBox className="mt-4 h-7 w-28" />
            <div className="mt-3 flex items-center gap-2">
              <SkeletonBox className="h-4 w-16 rounded-full" />
              <SkeletonBox className="h-3 w-20" />
            </div>
          </div>
        ))}
      </div>

      {/* Chart / Breakdown Skeleton */}
      <div className="grid grid-cols-1 gap-5 xl:grid-cols-12">
        <div className="rounded-xl border border-[var(--border-subtle)] bg-[var(--surface-card)] p-5 xl:col-span-7">
          <SkeletonBox className="h-4 w-44" />
          <SkeletonBox className="mt-2 h-3 w-64" />
          <SkeletonBox className="mt-5 h-52 w-full rounded-xl" />
        </div>
        <div className="rounded-xl border border-[var(--border-subtle)] bg-[var(--surface-card)] p-5 xl:col-span-5">
          <SkeletonBox className="h-4 w-40" />
          <SkeletonBox className="mt-2 h-3 w-52" />
          <div className="mt-6 flex items-center gap-6">
            <SkeletonBox className="h-36 w-36 shrink-0 rounded-full" />
            <div className="flex-1 space-y-3">
              <SkeletonBox className="h-4 w-full" />
              <SkeletonBox className="h-4 w-5/6" />
              <SkeletonBox className="h-4 w-4/6" />
              <SkeletonBox className="h-4 w-3/4" />
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}

export function CrudPageSkeleton({ columns = 7 }: { columns?: number }) {
  return (
    <div className="space-y-4">
      <div className="flex items-center justify-between rounded-xl border border-[var(--border-subtle)] bg-[var(--surface-card)] p-4">
        <div className="flex items-center gap-2.5">
          <SkeletonBox className="h-9 w-60 rounded-lg" />
          <SkeletonBox className="h-9 w-36 rounded-lg" />
        </div>
        <SkeletonBox className="h-9 w-28 rounded-lg" />
      </div>
      <div className="overflow-hidden rounded-xl border border-[var(--border-subtle)] bg-[var(--surface-card)]">
        <table className="w-full border-collapse">
          <tbody>
            <TableSkeletonRows columns={columns} rows={8} hasCheckbox />
          </tbody>
        </table>
      </div>
    </div>
  );
}
