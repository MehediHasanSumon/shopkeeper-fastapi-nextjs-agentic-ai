"use client";

import React, { useEffect, useState } from "react";
import {
  GripVertical,
  LayoutDashboard,
  Move,
  Pin,
  PinOff,
  Trash2,
} from "lucide-react";
import type { WidgetSpec } from "@/types/widgets";
import { WidgetRenderer } from "@/components/widgets";
import { DashboardSkeleton } from "@/components/ui/Skeleton";
import { useWorkspace } from "./WorkspaceContext";

function getWidgetColSpan(widget: WidgetSpec, totalCompact: number): string {
  if (widget.type === "stat-grid" || widget.type === "table") {
    return "xl:col-span-12";
  }
  if (totalCompact <= 1) {
    return "xl:col-span-12";
  }
  return "xl:col-span-6";
}

interface ContextMenuState {
  x: number;
  y: number;
  widget: WidgetSpec;
}

export function DashboardCanvas() {
  const {
    canvasWidgets,
    loadingWidgets,
    moveMode,
    setMoveMode,
    removeWidget,
    togglePin,
    reorderWidgets,
    sendMessage,
  } = useWorkspace();

  const [contextMenu, setContextMenu] = useState<ContextMenuState | null>(null);
  const [draggedId, setDraggedId] = useState<string | null>(null);
  const [dragOverId, setDragOverId] = useState<string | null>(null);

  useEffect(() => {
    if (!contextMenu) return;
    const close = () => setContextMenu(null);
    const onKey = (e: KeyboardEvent) => {
      if (e.key === "Escape") setContextMenu(null);
    };
    window.addEventListener("click", close);
    window.addEventListener("keydown", onKey);
    return () => {
      window.removeEventListener("click", close);
      window.removeEventListener("keydown", onKey);
    };
  }, [contextMenu]);

  const handleWidgetContextMenu = (
    e: React.MouseEvent,
    widget: WidgetSpec
  ) => {
    e.preventDefault();
    const menuWidth = 188;
    const menuHeight = 136;
    const x = Math.min(e.clientX, window.innerWidth - menuWidth - 12);
    const y = Math.min(e.clientY, window.innerHeight - menuHeight - 12);
    setContextMenu({ x: Math.max(8, x), y: Math.max(8, y), widget });
  };

  const handleDropOnWidget = async (targetId: string) => {
    if (!draggedId || draggedId === targetId) {
      setDraggedId(null);
      setDragOverId(null);
      return;
    }

    const fromIdx = canvasWidgets.findIndex((w) => w.id === draggedId);
    const toIdx = canvasWidgets.findIndex((w) => w.id === targetId);
    if (fromIdx === -1 || toIdx === -1) {
      setDraggedId(null);
      setDragOverId(null);
      return;
    }

    const reordered = [...canvasWidgets];
    const [moved] = reordered.splice(fromIdx, 1);
    reordered.splice(toIdx, 0, moved);

    setDraggedId(null);
    setDragOverId(null);
    await reorderWidgets(reordered);
  };

  if (loadingWidgets) {
    return <DashboardSkeleton />;
  }

  return (
    <div className="space-y-5">
      {moveMode && canvasWidgets.length > 0 && (
        <div className="flex items-center justify-between rounded-xl border border-teal-500/40 bg-[var(--accent-soft)] px-4 py-2.5 text-xs text-teal-800 dark:text-teal-200">
          <div className="flex items-center gap-2">
            <Move className="h-3.5 w-3.5" />
            <span>
              Move mode active — drag and drop any widget card to reorder your
              dashboard.
            </span>
          </div>
          <button
            type="button"
            onClick={() => setMoveMode(false)}
            className="font-semibold underline underline-offset-2"
          >
            Done
          </button>
        </div>
      )}

      {canvasWidgets.length > 0 ? (
        (() => {
          const compactCount = canvasWidgets.filter(
            (w) => w.type !== "stat-grid" && w.type !== "table"
          ).length;

          return (
            <div className="grid grid-cols-1 gap-5 xl:grid-cols-12">
              {canvasWidgets.map((widget) => {
                const isDragging = draggedId === widget.id;
                const isOver =
                  dragOverId === widget.id && draggedId !== widget.id;

                return (
                  <div
                    key={widget.id}
                    draggable={moveMode}
                    onContextMenu={(e) => handleWidgetContextMenu(e, widget)}
                    onDragStart={() => setDraggedId(widget.id)}
                    onDragOver={(e) => {
                      if (!moveMode) return;
                      e.preventDefault();
                      setDragOverId(widget.id);
                    }}
                    onDragLeave={() => {
                      if (dragOverId === widget.id) setDragOverId(null);
                    }}
                    onDrop={(e) => {
                      e.preventDefault();
                      handleDropOnWidget(widget.id);
                    }}
                    onDragEnd={() => {
                      setDraggedId(null);
                      setDragOverId(null);
                    }}
                    className={`relative min-w-0 rounded-xl transition-all ${getWidgetColSpan(
                      widget,
                      compactCount
                    )} ${
                      moveMode
                        ? "cursor-grab ring-2 ring-dashed ring-teal-500/60 active:cursor-grabbing"
                        : ""
                    } ${isDragging ? "scale-[0.99] opacity-45" : ""} ${
                      isOver
                        ? "ring-2 ring-solid ring-teal-600 ring-offset-2 ring-offset-[var(--surface-canvas)]"
                        : ""
                    }`}
                  >
                    {moveMode && (
                      <div className="mb-1.5 flex items-center justify-between rounded-lg bg-[var(--surface-subtle)] px-3 py-1.5 text-[11px] font-medium text-[var(--ink-secondary)]">
                        <span className="inline-flex items-center gap-1.5">
                          <GripVertical className="h-3.5 w-3.5 text-teal-600" />
                          Drag to reorder
                        </span>
                        {widget.pinned && (
                          <span className="inline-flex items-center gap-1 text-teal-700 dark:text-teal-300">
                            <Pin className="h-3 w-3" />
                            Pinned
                          </span>
                        )}
                      </div>
                    )}

                    {!moveMode && widget.pinned && (
                      <div
                        className="pointer-events-none absolute right-3 top-3 z-10 inline-flex items-center gap-1 rounded-full bg-[var(--accent-soft)] px-2 py-0.5 text-[10px] font-medium text-teal-700 dark:text-teal-300"
                        title="Pinned widget"
                      >
                        <Pin className="h-2.5 w-2.5" />
                        Pinned
                      </div>
                    )}

                    <WidgetRenderer
                      spec={widget}
                      onActionPrompt={sendMessage}
                    />
                  </div>
                );
              })}
            </div>
          );
        })()
      ) : (
        <div className="flex min-h-[64vh] flex-col items-center justify-center rounded-xl border border-dashed border-[var(--border-subtle)] bg-[var(--surface-card)] p-8 text-center">
          <div className="flex h-11 w-11 items-center justify-center rounded-xl bg-[var(--surface-subtle)] text-[var(--ink-muted)]">
            <LayoutDashboard className="h-5 w-5" />
          </div>
          <h2 className="mt-3 text-sm font-semibold text-[var(--ink-primary)]">
            Your workspace is ready
          </h2>
          <p className="mt-1 max-w-sm text-xs text-[var(--ink-muted)]">
            Ask Shopkeeper about revenue trends, orders, customers, or inventory
            to display interactive reports and charts here. Right-click any
            widget to move, pin, or delete it.
          </p>
        </div>
      )}

      {/* Right-Click Context Menu */}
      {contextMenu && (
        <div
          style={{ top: contextMenu.y, left: contextMenu.x }}
          onClick={(e) => e.stopPropagation()}
          className="fixed z-50 w-48 overflow-hidden rounded-xl border border-[var(--border-strong)] bg-[var(--surface-card)] p-1.5 shadow-xl"
        >
          <button
            type="button"
            onClick={() => {
              setMoveMode((prev) => !prev);
              setContextMenu(null);
            }}
            className="flex w-full items-center gap-2.5 rounded-lg px-2.5 py-2 text-left text-xs font-medium text-[var(--ink-primary)] transition-colors hover:bg-[var(--surface-subtle)]"
          >
            <Move className="h-3.5 w-3.5 text-teal-600" />
            <span>{moveMode ? "Exit Move Mode" : "Move (Drag & Drop)"}</span>
          </button>

          <button
            type="button"
            onClick={() => {
              const id = contextMenu.widget.id;
              setContextMenu(null);
              togglePin(id);
            }}
            className="flex w-full items-center gap-2.5 rounded-lg px-2.5 py-2 text-left text-xs font-medium text-[var(--ink-primary)] transition-colors hover:bg-[var(--surface-subtle)]"
          >
            {contextMenu.widget.pinned ? (
              <>
                <PinOff className="h-3.5 w-3.5 text-amber-600" />
                <span>Unpin Widget</span>
              </>
            ) : (
              <>
                <Pin className="h-3.5 w-3.5 text-teal-600" />
                <span>Pin to Top</span>
              </>
            )}
          </button>

          <div className="my-1 border-t border-[var(--border-subtle)]" />

          <button
            type="button"
            onClick={() => {
              const id = contextMenu.widget.id;
              setContextMenu(null);
              removeWidget(id);
            }}
            className="flex w-full items-center gap-2.5 rounded-lg px-2.5 py-2 text-left text-xs font-medium text-rose-600 transition-colors hover:bg-rose-50 dark:text-rose-400 dark:hover:bg-rose-950/40"
          >
            <Trash2 className="h-3.5 w-3.5" />
            <span>Delete Widget</span>
          </button>
        </div>
      )}
    </div>
  );
}
