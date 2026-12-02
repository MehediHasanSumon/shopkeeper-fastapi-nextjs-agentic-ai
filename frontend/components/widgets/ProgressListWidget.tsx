"use client";

import React from "react";
import type { ProgressListWidgetSpec } from "@/types/widgets";

export function ProgressListWidget({
  spec,
}: {
  spec: ProgressListWidgetSpec;
}) {
  return (
    <div className="rounded-xl border border-[var(--border-subtle)] bg-[var(--surface-card)] p-4 sm:p-5">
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

      <div className="mt-4 space-y-3.5">
        {spec.items.map((item) => {
          const pct = Math.max(
            2,
            Math.min(100, Math.round((item.value / (item.maxValue || 1)) * 100))
          );

          return (
            <div key={item.id} className="space-y-1.5">
              <div className="flex items-baseline justify-between gap-3 text-xs">
                <div className="min-w-0">
                  <span className="font-medium text-[var(--ink-primary)]">
                    {item.label}
                  </span>
                  {item.sublabel && (
                    <span className="ml-2 text-[11px] text-[var(--ink-muted)]">
                      {item.sublabel}
                    </span>
                  )}
                </div>
                <span className="shrink-0 font-medium tabular-nums text-[var(--ink-secondary)]">
                  {item.displayValue}
                </span>
              </div>

              <div className="h-2 w-full overflow-hidden rounded-full bg-[var(--surface-subtle)]">
                <div
                  className="h-full rounded-full transition-all duration-300"
                  style={{
                    width: `${pct}%`,
                    backgroundColor: item.color ?? "#0d9488",
                  }}
                />
              </div>
            </div>
          );
        })}
      </div>
    </div>
  );
}
