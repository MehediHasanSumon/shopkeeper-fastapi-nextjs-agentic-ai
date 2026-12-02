"use client";

import React from "react";
import { Check, Pin } from "lucide-react";
import type { WidgetSpec } from "@/types/widgets";
import { StatCardGrid } from "./StatCardWidget";
import { ChartWidget } from "./ChartWidget";
import { DonutChartWidget } from "./DonutChartWidget";
import { DataTableWidget } from "./DataTableWidget";
import { ProgressListWidget } from "./ProgressListWidget";
import { InsightCardWidget } from "./InsightCardWidget";

interface WidgetRendererProps {
  spec: WidgetSpec;
  compact?: boolean;
  isPinned?: boolean;
  onPin?: (spec: WidgetSpec) => void;
  onActionPrompt?: (prompt: string) => void;
}

export function WidgetRenderer({
  spec,
  compact = false,
  isPinned = false,
  onPin,
  onActionPrompt,
}: WidgetRendererProps) {
  const renderBody = () => {
    switch (spec.type) {
      case "stat-grid":
        return <StatCardGrid spec={spec} compact={compact} />;
      case "chart":
        return <ChartWidget spec={spec} compact={compact} />;
      case "donut":
        return <DonutChartWidget spec={spec} compact={compact} />;
      case "table":
        return <DataTableWidget spec={spec} compact={compact} />;
      case "progress-list":
        return <ProgressListWidget spec={spec} />;
      case "insight":
        return <InsightCardWidget spec={spec} onAction={onActionPrompt} />;
      default:
        return null;
    }
  };

  if (!onPin) {
    return renderBody();
  }

  return (
    <div className="group relative">
      {renderBody()}
      <button
        type="button"
        onClick={() => onPin(spec)}
        className={`mt-2 inline-flex items-center gap-1.5 rounded-lg border px-2.5 py-1 text-[11px] font-medium transition-colors ${
          isPinned
            ? "border-teal-600/30 bg-teal-50 text-teal-700 dark:bg-teal-950/60 dark:text-teal-300"
            : "border-[var(--border-subtle)] bg-[var(--surface-card)] text-[var(--ink-secondary)] hover:border-[var(--border-strong)] hover:text-[var(--ink-primary)]"
        }`}
      >
        {isPinned ? (
          <>
            <Check className="h-3 w-3" />
            Pinned to Dashboard
          </>
        ) : (
          <>
            <Pin className="h-3 w-3" />
            Pin to Dashboard
          </>
        )}
      </button>
    </div>
  );
}
