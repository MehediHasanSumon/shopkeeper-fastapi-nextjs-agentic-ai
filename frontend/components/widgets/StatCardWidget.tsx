"use client";

import React from "react";
import {
  Activity,
  ArrowDownRight,
  ArrowUpRight,
  Banknote,
  CheckCircle2,
  Clock,
  Cpu,
  MessageSquare,
  Minus,
  TrendingUp,
  Users,
} from "lucide-react";
import type {
  StatCardItem,
  StatGridWidgetSpec,
  StatIconName,
} from "@/types/widgets";

const ICON_MAP: Record<StatIconName, React.ComponentType<{ className?: string }>> = {
  messages: MessageSquare,
  clock: Clock,
  check: CheckCircle2,
  dollar: Banknote,
  users: Users,
  cpu: Cpu,
  activity: Activity,
  trending: TrendingUp,
};

function MiniSparkline({
  values,
  trend,
}: {
  values: number[];
  trend: StatCardItem["trend"];
}) {
  if (values.length < 2) return null;

  const width = 76;
  const height = 28;
  const pad = 2;
  const min = Math.min(...values);
  const max = Math.max(...values);
  const range = max - min || 1;

  const points = values
    .map((val, idx) => {
      const x = pad + (idx / (values.length - 1)) * (width - pad * 2);
      const y = height - pad - ((val - min) / range) * (height - pad * 2);
      return `${x.toFixed(1)},${y.toFixed(1)}`;
    })
    .join(" ");

  const strokeColor =
    trend === "up"
      ? "#0d9488"
      : trend === "down"
        ? "#e11d48"
        : "#64748b";

  return (
    <svg
      width={width}
      height={height}
      viewBox={`0 0 ${width} ${height}`}
      className="shrink-0 overflow-visible"
      aria-hidden="true"
    >
      <polyline
        fill="none"
        stroke={strokeColor}
        strokeWidth="1.75"
        strokeLinecap="round"
        strokeLinejoin="round"
        points={points}
      />
    </svg>
  );
}

export function StatCardWidget({
  item,
  compact = false,
}: {
  item: StatCardItem;
  compact?: boolean;
}) {
  const Icon = item.icon ? ICON_MAP[item.icon] : null;

  const trendClasses =
    item.trend === "up"
      ? "bg-emerald-50 text-emerald-700 dark:bg-emerald-950/60 dark:text-emerald-300"
      : item.trend === "down"
        ? "bg-rose-50 text-rose-700 dark:bg-rose-950/60 dark:text-rose-300"
        : "bg-slate-100 text-slate-600 dark:bg-slate-800 dark:text-slate-300";

  const TrendIcon =
    item.trend === "up"
      ? ArrowUpRight
      : item.trend === "down"
        ? ArrowDownRight
        : Minus;

  return (
    <div
      className={`rounded-xl border border-[var(--border-subtle)] bg-[var(--surface-card)] transition-colors hover:border-[var(--border-strong)] ${
        compact ? "p-3.5" : "p-4 sm:p-5"
      }`}
    >
      <div className="flex items-start justify-between gap-2">
        <span className="text-xs font-medium text-[var(--ink-secondary)]">
          {item.label}
        </span>
        {Icon && (
          <span className="flex h-7 w-7 items-center justify-center rounded-lg bg-[var(--surface-subtle)] text-[var(--ink-secondary)]">
            <Icon className="h-3.5 w-3.5" />
          </span>
        )}
      </div>

      <div className="mt-2.5 flex items-end justify-between gap-3">
        <div>
          <div
            className={`font-semibold tracking-tight tabular-nums text-[var(--ink-primary)] ${
              compact ? "text-xl" : "text-2xl"
            }`}
          >
            {item.value}
          </div>
          <div className="mt-2 flex flex-wrap items-center gap-1.5">
            <span
              className={`inline-flex items-center gap-0.5 rounded-md px-1.5 py-0.5 text-[11px] font-medium tabular-nums ${trendClasses}`}
            >
              <TrendIcon className="h-3 w-3" />
              {item.change}
            </span>
            {item.comparison && (
              <span className="text-[11px] text-[var(--ink-muted)]">
                {item.comparison}
              </span>
            )}
          </div>
        </div>

        {item.sparkline && item.sparkline.length > 1 && (
          <MiniSparkline values={item.sparkline} trend={item.trend} />
        )}
      </div>
    </div>
  );
}

export function StatCardGrid({
  spec,
  compact = false,
}: {
  spec: StatGridWidgetSpec;
  compact?: boolean;
}) {
  const cols = spec.columns ?? (compact ? 2 : 4);
  const gridColsClass =
    cols === 2
      ? "grid-cols-1 sm:grid-cols-2"
      : cols === 3
        ? "grid-cols-1 sm:grid-cols-2 lg:grid-cols-3"
        : "grid-cols-1 sm:grid-cols-2 xl:grid-cols-4";

  return (
    <div className="space-y-3">
      {(spec.title || spec.subtitle) && (
        <div>
          {spec.title && (
            <h3 className="text-sm font-semibold text-[var(--ink-primary)]">
              {spec.title}
            </h3>
          )}
          {spec.subtitle && (
            <p className="text-xs text-[var(--ink-muted)]">{spec.subtitle}</p>
          )}
        </div>
      )}
      <div className={`grid gap-3.5 ${gridColsClass}`}>
        {spec.items.map((item) => (
          <StatCardWidget key={item.id} item={item} compact={compact} />
        ))}
      </div>
    </div>
  );
}
