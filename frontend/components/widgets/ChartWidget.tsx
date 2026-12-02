"use client";

import React, { useMemo, useState } from "react";
import { BarChart3, TrendingUp } from "lucide-react";
import type { ChartDataPoint, ChartWidgetSpec } from "@/types/widgets";

function formatMetric(
  value: number,
  prefix = "",
  suffix = ""
): string {
  const formatted =
    Math.abs(value) >= 1000
      ? value.toLocaleString("en-US", { maximumFractionDigits: 1 })
      : value.toString();
  return `${prefix}${formatted}${suffix}`;
}

export function ChartWidget({
  spec,
  compact = false,
}: {
  spec: ChartWidgetSpec;
  compact?: boolean;
}) {
  const timeframeKeys = spec.timeframes ? Object.keys(spec.timeframes) : [];
  const [selectedTimeframe, setSelectedTimeframe] = useState<string>(
    timeframeKeys[0] ?? ""
  );
  const [variant, setVariant] = useState<"area" | "bar">(spec.variant);
  const [hoveredIndex, setHoveredIndex] = useState<number | null>(null);

  const activeData: ChartDataPoint[] = useMemo(() => {
    if (spec.timeframes && selectedTimeframe && spec.timeframes[selectedTimeframe]) {
      return spec.timeframes[selectedTimeframe];
    }
    return spec.data;
  }, [spec.data, spec.timeframes, selectedTimeframe]);

  const hasSecondary = activeData.some((d) => typeof d.secondary === "number");

  const maxValue = useMemo(() => {
    const rawMax = Math.max(
      ...activeData.map((d) => Math.max(d.primary, d.secondary ?? 0)),
      1
    );
    return Math.ceil((rawMax * 1.15) / 10) * 10 || rawMax;
  }, [activeData]);

  const chartWidth = 640;
  const chartHeight = compact ? 190 : 240;
  const padLeft = 48;
  const padRight = 16;
  const padTop = 16;
  const padBottom = 30;
  const innerWidth = chartWidth - padLeft - padRight;
  const innerHeight = chartHeight - padTop - padBottom;

  const yTicks = [0, 0.25, 0.5, 0.75, 1].map((ratio) => ({
    ratio,
    value: Math.round(maxValue * ratio),
    y: padTop + innerHeight - ratio * innerHeight,
  }));

  const getX = (index: number) => {
    if (variant === "bar") {
      const slot = innerWidth / Math.max(activeData.length, 1);
      return padLeft + slot * index + slot / 2;
    }
    if (activeData.length <= 1) return padLeft + innerWidth / 2;
    return padLeft + (index / (activeData.length - 1)) * innerWidth;
  };

  const getY = (val: number) =>
    padTop + innerHeight - (val / maxValue) * innerHeight;

  const { primaryLinePath, primaryAreaPath, secondaryLinePath } = useMemo(() => {
    if (activeData.length === 0) {
      return { primaryLinePath: "", primaryAreaPath: "", secondaryLinePath: "" };
    }

    const computeX = (index: number) => {
      if (variant === "bar") {
        const slot = innerWidth / Math.max(activeData.length, 1);
        return padLeft + slot * index + slot / 2;
      }
      if (activeData.length <= 1) return padLeft + innerWidth / 2;
      return padLeft + (index / (activeData.length - 1)) * innerWidth;
    };

    const computeY = (val: number) =>
      padTop + innerHeight - (val / maxValue) * innerHeight;

    const line = activeData
      .map(
        (d, i) =>
          `${i === 0 ? "M" : "L"} ${computeX(i).toFixed(1)} ${computeY(d.primary).toFixed(1)}`
      )
      .join(" ");

    const firstX = computeX(0).toFixed(1);
    const lastX = computeX(activeData.length - 1).toFixed(1);
    const baseline = (padTop + innerHeight).toFixed(1);
    const area = `${line} L ${lastX} ${baseline} L ${firstX} ${baseline} Z`;

    const secondary = hasSecondary
      ? activeData
          .map(
            (d, i) =>
              `${i === 0 ? "M" : "L"} ${computeX(i).toFixed(1)} ${computeY(d.secondary ?? 0).toFixed(1)}`
          )
          .join(" ")
      : "";

    return {
      primaryLinePath: line,
      primaryAreaPath: area,
      secondaryLinePath: secondary,
    };
  }, [activeData, hasSecondary, maxValue, variant, innerWidth, innerHeight]);

  const hoveredPoint =
    hoveredIndex !== null && activeData[hoveredIndex]
      ? activeData[hoveredIndex]
      : null;

  const gradientId = `area-grad-${spec.id.replace(/[^a-zA-Z0-9_-]/g, "")}`;

  return (
    <div className="rounded-xl border border-[var(--border-subtle)] bg-[var(--surface-card)] p-4 sm:p-5">
      <div className="flex flex-wrap items-start justify-between gap-3">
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
          {timeframeKeys.length > 0 && (
            <div className="inline-flex rounded-lg border border-[var(--border-subtle)] bg-[var(--surface-subtle)] p-0.5">
              {timeframeKeys.map((key) => (
                <button
                  key={key}
                  type="button"
                  onClick={() => setSelectedTimeframe(key)}
                  className={`rounded-md px-2 py-1 text-[11px] font-medium transition-colors ${
                    selectedTimeframe === key
                      ? "bg-[var(--surface-card)] text-[var(--ink-primary)] shadow-xs"
                      : "text-[var(--ink-muted)] hover:text-[var(--ink-primary)]"
                  }`}
                >
                  {key}
                </button>
              ))}
            </div>
          )}

          {spec.allowVariantSwitch !== false && (
            <div className="inline-flex rounded-lg border border-[var(--border-subtle)] bg-[var(--surface-subtle)] p-0.5">
              <button
                type="button"
                onClick={() => setVariant("area")}
                className={`inline-flex items-center gap-1 rounded-md px-2 py-1 text-[11px] font-medium transition-colors ${
                  variant === "area"
                    ? "bg-[var(--surface-card)] text-[var(--ink-primary)] shadow-xs"
                    : "text-[var(--ink-muted)] hover:text-[var(--ink-primary)]"
                }`}
                title="Line / Area chart"
              >
                <TrendingUp className="h-3 w-3" />
                <span className="hidden sm:inline">Line</span>
              </button>
              <button
                type="button"
                onClick={() => setVariant("bar")}
                className={`inline-flex items-center gap-1 rounded-md px-2 py-1 text-[11px] font-medium transition-colors ${
                  variant === "bar"
                    ? "bg-[var(--surface-card)] text-[var(--ink-primary)] shadow-xs"
                    : "text-[var(--ink-muted)] hover:text-[var(--ink-primary)]"
                }`}
                title="Bar chart"
              >
                <BarChart3 className="h-3 w-3" />
                <span className="hidden sm:inline">Bar</span>
              </button>
            </div>
          )}
        </div>
      </div>

      {/* Legend + Active Readout */}
      <div className="mt-3 flex flex-wrap items-center justify-between gap-2 text-xs">
        <div className="flex items-center gap-4">
          <span className="inline-flex items-center gap-1.5 text-[var(--ink-secondary)]">
            <span className="h-2 w-2 rounded-full bg-teal-600 dark:bg-teal-400" />
            {spec.primaryLabel}
          </span>
          {hasSecondary && spec.secondaryLabel && (
            <span className="inline-flex items-center gap-1.5 text-[var(--ink-secondary)]">
              <span className="h-2 w-2 rounded-full bg-slate-400 dark:bg-slate-500" />
              {spec.secondaryLabel}
            </span>
          )}
        </div>

        <div className="min-h-[18px] text-[11px] tabular-nums text-[var(--ink-secondary)]">
          {hoveredPoint ? (
            <span className="inline-flex items-center gap-2 rounded-md bg-[var(--surface-subtle)] px-2 py-0.5 font-medium">
              <span className="text-[var(--ink-muted)]">{hoveredPoint.label}:</span>
              <span className="text-teal-700 dark:text-teal-300">
                {formatMetric(
                  hoveredPoint.primary,
                  spec.valuePrefix,
                  spec.valueSuffix
                )}
              </span>
              {typeof hoveredPoint.secondary === "number" && (
                <span className="text-[var(--ink-muted)]">
                  /{" "}
                  {formatMetric(
                    hoveredPoint.secondary,
                    spec.valuePrefix,
                    spec.valueSuffix
                  )}
                </span>
              )}
            </span>
          ) : (
            <span className="text-[var(--ink-muted)]">
              Hover points for exact values
            </span>
          )}
        </div>
      </div>

      {/* Responsive SVG */}
      <div className="mt-3 w-full overflow-hidden">
        <svg
          viewBox={`0 0 ${chartWidth} ${chartHeight}`}
          className="h-auto w-full select-none"
          role="img"
          aria-label={spec.title}
          onMouseLeave={() => setHoveredIndex(null)}
        >
          <defs>
            <linearGradient id={gradientId} x1="0" y1="0" x2="0" y2="1">
              <stop offset="0%" stopColor="#0d9488" stopOpacity="0.22" />
              <stop offset="100%" stopColor="#0d9488" stopOpacity="0.01" />
            </linearGradient>
          </defs>

          {/* Horizontal Gridlines & Y Labels */}
          {yTicks.map((tick) => (
            <g key={tick.ratio}>
              <line
                x1={padLeft}
                y1={tick.y}
                x2={chartWidth - padRight}
                y2={tick.y}
                stroke="currentColor"
                className="text-[var(--border-subtle)]"
                strokeDasharray={tick.ratio === 0 ? undefined : "3 3"}
                strokeWidth="1"
              />
              <text
                x={padLeft - 8}
                y={tick.y + 3.5}
                textAnchor="end"
                className="fill-[var(--ink-muted)] text-[10px] tabular-nums"
              >
                {spec.valuePrefix ?? ""}
                {tick.value >= 1000
                  ? `${(tick.value / 1000).toFixed(tick.value % 1000 === 0 ? 0 : 1)}k`
                  : tick.value}
              </text>
            </g>
          ))}

          {/* Area / Line Mode */}
          {variant === "area" && (
            <>
              <path d={primaryAreaPath} fill={`url(#${gradientId})`} />
              {hasSecondary && (
                <path
                  d={secondaryLinePath}
                  fill="none"
                  stroke="#94a3b8"
                  strokeWidth="1.75"
                  strokeDasharray="4 4"
                  strokeLinecap="round"
                  strokeLinejoin="round"
                />
              )}
              <path
                d={primaryLinePath}
                fill="none"
                stroke="#0d9488"
                strokeWidth="2.25"
                strokeLinecap="round"
                strokeLinejoin="round"
              />
            </>
          )}

          {/* Bar Mode */}
          {variant === "bar" &&
            activeData.map((d, i) => {
              const slot = innerWidth / Math.max(activeData.length, 1);
              const centerX = getX(i);
              const barGroupWidth = Math.min(slot * 0.62, 36);
              const singleBarWidth = hasSecondary
                ? barGroupWidth / 2 - 2
                : barGroupWidth;
              const primaryH = (d.primary / maxValue) * innerHeight;
              const secondaryH = ((d.secondary ?? 0) / maxValue) * innerHeight;
              const isHovered = hoveredIndex === i;

              return (
                <g key={d.label}>
                  <rect
                    x={
                      hasSecondary
                        ? centerX - singleBarWidth - 1.5
                        : centerX - singleBarWidth / 2
                    }
                    y={padTop + innerHeight - primaryH}
                    width={Math.max(singleBarWidth, 6)}
                    height={Math.max(primaryH, 2)}
                    rx="4"
                    className={
                      isHovered
                        ? "fill-teal-500 transition-colors"
                        : "fill-teal-600/90 transition-colors dark:fill-teal-500/85"
                    }
                  />
                  {hasSecondary && (
                    <rect
                      x={centerX + 1.5}
                      y={padTop + innerHeight - secondaryH}
                      width={Math.max(singleBarWidth, 6)}
                      height={Math.max(secondaryH, 2)}
                      rx="4"
                      className={
                        isHovered
                          ? "fill-slate-400 transition-colors"
                          : "fill-slate-300 transition-colors dark:fill-slate-600"
                      }
                    />
                  )}
                </g>
              );
            })}

          {/* Hover Vertical Guideline & Dots */}
          {hoveredIndex !== null && activeData[hoveredIndex] && (
            <g>
              {variant === "area" && (
                <>
                  <line
                    x1={getX(hoveredIndex)}
                    y1={padTop}
                    x2={getX(hoveredIndex)}
                    y2={padTop + innerHeight}
                    stroke="#0d9488"
                    strokeOpacity="0.35"
                    strokeWidth="1"
                    strokeDasharray="3 3"
                  />
                  <circle
                    cx={getX(hoveredIndex)}
                    cy={getY(activeData[hoveredIndex].primary)}
                    r="4.5"
                    fill="#0d9488"
                    stroke="#ffffff"
                    strokeWidth="2"
                  />
                  {hasSecondary && (
                    <circle
                      cx={getX(hoveredIndex)}
                      cy={getY(activeData[hoveredIndex].secondary ?? 0)}
                      r="3.5"
                      fill="#94a3b8"
                      stroke="#ffffff"
                      strokeWidth="1.5"
                    />
                  )}
                </>
              )}
            </g>
          )}

          {/* X Axis Labels + Invisible Hover Hit Zones */}
          {activeData.map((d, i) => {
            const x = getX(i);
            const slotWidth = innerWidth / Math.max(activeData.length, 1);
            const showLabel =
              activeData.length <= 8 || i % 2 === 0 || i === activeData.length - 1;

            return (
              <g key={`x-${d.label}-${i}`}>
                {showLabel && (
                  <text
                    x={x}
                    y={chartHeight - 8}
                    textAnchor="middle"
                    className={`text-[10px] ${
                      hoveredIndex === i
                        ? "fill-[var(--ink-primary)] font-medium"
                        : "fill-[var(--ink-muted)]"
                    }`}
                  >
                    {d.label}
                  </text>
                )}
                <rect
                  x={x - slotWidth / 2}
                  y={padTop}
                  width={slotWidth}
                  height={innerHeight + padBottom}
                  fill="transparent"
                  className="cursor-pointer"
                  onMouseEnter={() => setHoveredIndex(i)}
                />
              </g>
            );
          })}
        </svg>
      </div>
    </div>
  );
}
