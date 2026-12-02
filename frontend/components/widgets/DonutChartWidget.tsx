"use client";

import React, { useMemo, useState } from "react";
import type { DonutSlice, DonutWidgetSpec } from "@/types/widgets";

export function DonutChartWidget({
  spec,
  compact = false,
}: {
  spec: DonutWidgetSpec;
  compact?: boolean;
}) {
  const [hoveredId, setHoveredId] = useState<string | null>(null);

  const total = useMemo(
    () => spec.slices.reduce((sum, slice) => sum + slice.value, 0) || 1,
    [spec.slices]
  );

  const radius = compact ? 54 : 64;
  const strokeWidth = compact ? 15 : 18;
  const size = (radius + strokeWidth) * 2;
  const center = size / 2;
  const circumference = 2 * Math.PI * radius;

  const segments = useMemo(() => {
    return spec.slices.reduce<
      Array<
        DonutSlice & {
          percentage: number;
          dashArray: string;
          dashOffset: number;
          nextOffsetRatio: number;
        }
      >
    >((acc, slice) => {
      const prevRatio = acc.length > 0 ? acc[acc.length - 1].nextOffsetRatio : 0;
      const ratio = slice.value / total;
      const dashLength = ratio * circumference;
      const dashOffset = -prevRatio * circumference;
      acc.push({
        ...slice,
        percentage: Math.round(ratio * 100),
        dashArray: `${Math.max(dashLength - 2, 1)} ${circumference}`,
        dashOffset,
        nextOffsetRatio: prevRatio + ratio,
      });
      return acc;
    }, []);
  }, [spec.slices, total, circumference]);

  const activeSlice = segments.find((s) => s.id === hoveredId) ?? null;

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

      <div className="mt-4 flex flex-col items-center gap-5 sm:flex-row sm:items-center">
        <div className="relative shrink-0">
          <svg
            width={size}
            height={size}
            viewBox={`0 0 ${size} ${size}`}
            className="-rotate-90"
            role="img"
            aria-label={spec.title}
          >
            <circle
              cx={center}
              cy={center}
              r={radius}
              fill="none"
              stroke="currentColor"
              className="text-[var(--surface-subtle)]"
              strokeWidth={strokeWidth}
            />
            {segments.map((seg) => {
              const isDimmed = hoveredId !== null && hoveredId !== seg.id;
              return (
                <circle
                  key={seg.id}
                  cx={center}
                  cy={center}
                  r={radius}
                  fill="none"
                  stroke={seg.color}
                  strokeWidth={hoveredId === seg.id ? strokeWidth + 3 : strokeWidth}
                  strokeDasharray={seg.dashArray}
                  strokeDashoffset={seg.dashOffset}
                  strokeLinecap="butt"
                  className="cursor-pointer transition-all duration-200"
                  style={{ opacity: isDimmed ? 0.35 : 1 }}
                  onMouseEnter={() => setHoveredId(seg.id)}
                  onMouseLeave={() => setHoveredId(null)}
                />
              );
            })}
          </svg>

          {/* Center Readout */}
          <div className="pointer-events-none absolute inset-0 flex flex-col items-center justify-center text-center">
            <span className="text-lg font-semibold tracking-tight tabular-nums text-[var(--ink-primary)]">
              {activeSlice ? `${activeSlice.percentage}%` : spec.centerValue}
            </span>
            <span className="max-w-[92px] truncate text-[11px] text-[var(--ink-muted)]">
              {activeSlice ? activeSlice.label : spec.centerLabel}
            </span>
          </div>
        </div>

        {/* Legend */}
        <div className="w-full flex-1 space-y-2">
          {segments.map((seg) => {
            const isActive = hoveredId === seg.id;
            return (
              <div
                key={seg.id}
                onMouseEnter={() => setHoveredId(seg.id)}
                onMouseLeave={() => setHoveredId(null)}
                className={`flex cursor-pointer items-center justify-between rounded-lg px-2.5 py-1.5 text-xs transition-colors ${
                  isActive
                    ? "bg-[var(--surface-subtle)]"
                    : "hover:bg-[var(--surface-subtle)]/60"
                }`}
              >
                <div className="flex items-center gap-2 min-w-0">
                  <span
                    className="h-2.5 w-2.5 shrink-0 rounded-full"
                    style={{ backgroundColor: seg.color }}
                  />
                  <span className="truncate font-medium text-[var(--ink-primary)]">
                    {seg.label}
                  </span>
                </div>
                <div className="flex items-center gap-2 tabular-nums">
                  <span className="text-[var(--ink-secondary)]">
                    {seg.value.toLocaleString("en-US")}
                    {spec.unit ? ` ${spec.unit}` : ""}
                  </span>
                  <span className="w-9 text-right text-[11px] text-[var(--ink-muted)]">
                    {seg.percentage}%
                  </span>
                </div>
              </div>
            );
          })}
        </div>
      </div>
    </div>
  );
}
