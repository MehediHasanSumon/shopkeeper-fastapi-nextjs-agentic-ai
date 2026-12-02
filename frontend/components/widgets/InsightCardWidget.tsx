"use client";

import React from "react";
import {
  AlertTriangle,
  ArrowRight,
  CheckCircle2,
  Lightbulb,
} from "lucide-react";
import type { InsightWidgetSpec } from "@/types/widgets";

export function InsightCardWidget({
  spec,
  onAction,
}: {
  spec: InsightWidgetSpec;
  onAction?: (prompt: string) => void;
}) {
  const toneConfig = {
    info: {
      icon: Lightbulb,
      border: "border-teal-200 dark:border-teal-900/60",
      bg: "bg-teal-50/50 dark:bg-teal-950/20",
      iconWrap: "bg-teal-100 text-teal-700 dark:bg-teal-900/60 dark:text-teal-300",
      badge: "bg-teal-100/80 text-teal-800 dark:bg-teal-900/50 dark:text-teal-200",
    },
    success: {
      icon: CheckCircle2,
      border: "border-emerald-200 dark:border-emerald-900/60",
      bg: "bg-emerald-50/50 dark:bg-emerald-950/20",
      iconWrap:
        "bg-emerald-100 text-emerald-700 dark:bg-emerald-900/60 dark:text-emerald-300",
      badge:
        "bg-emerald-100/80 text-emerald-800 dark:bg-emerald-900/50 dark:text-emerald-200",
    },
    warning: {
      icon: AlertTriangle,
      border: "border-amber-200 dark:border-amber-900/60",
      bg: "bg-amber-50/50 dark:bg-amber-950/20",
      iconWrap:
        "bg-amber-100 text-amber-700 dark:bg-amber-900/60 dark:text-amber-300",
      badge:
        "bg-amber-100/80 text-amber-800 dark:bg-amber-900/50 dark:text-amber-200",
    },
  }[spec.tone];

  const Icon = toneConfig.icon;

  return (
    <div
      className={`rounded-xl border p-4 sm:p-5 ${toneConfig.border} ${toneConfig.bg}`}
    >
      <div className="flex items-start gap-3">
        <span
          className={`mt-0.5 flex h-8 w-8 shrink-0 items-center justify-center rounded-lg ${toneConfig.iconWrap}`}
        >
          <Icon className="h-4 w-4" />
        </span>

        <div className="min-w-0 flex-1">
          <div className="flex flex-wrap items-center gap-2">
            <h3 className="text-sm font-semibold text-[var(--ink-primary)]">
              {spec.title}
            </h3>
            {spec.badge && (
              <span
                className={`rounded-full px-2 py-0.5 text-[10px] font-medium ${toneConfig.badge}`}
              >
                {spec.badge}
              </span>
            )}
          </div>

          <p className="mt-1 text-xs leading-relaxed text-[var(--ink-secondary)]">
            {spec.summary}
          </p>

          {spec.highlights.length > 0 && (
            <ul className="mt-3 space-y-1.5">
              {spec.highlights.map((point, idx) => (
                <li
                  key={idx}
                  className="flex items-start gap-2 text-xs text-[var(--ink-primary)]"
                >
                  <span className="mt-1.5 h-1.5 w-1.5 shrink-0 rounded-full bg-teal-600 dark:bg-teal-400" />
                  <span>{point}</span>
                </li>
              ))}
            </ul>
          )}

          {spec.actionLabel && spec.actionPrompt && onAction && (
            <button
              type="button"
              onClick={() => onAction(spec.actionPrompt!)}
              className="mt-3.5 inline-flex items-center gap-1.5 rounded-lg border border-[var(--border-subtle)] bg-[var(--surface-card)] px-3 py-1.5 text-xs font-medium text-[var(--ink-primary)] transition-colors hover:border-teal-600 hover:text-teal-700 dark:hover:text-teal-300"
            >
              <span>{spec.actionLabel}</span>
              <ArrowRight className="h-3.5 w-3.5" />
            </button>
          )}
        </div>
      </div>
    </div>
  );
}
