"use client";

import React, { useState } from "react";
import { usePathname } from "next/navigation";
import { Check, Menu, Trash2 } from "lucide-react";
import { Sidebar } from "./Sidebar";
import { ChatbotPanel } from "./ChatbotPanel";
import { useWorkspace, WorkspaceProvider } from "./WorkspaceContext";

function getRouteMeta(pathname: string): { title: string; subtitle: string } {
  if (pathname.startsWith("/products")) {
    return {
      title: "Products",
      subtitle: "Manage catalog items, pricing, and inventory stock",
    };
  }
  if (pathname.startsWith("/customers")) {
    return {
      title: "Customers",
      subtitle: "View, add, edit, and organize customer records",
    };
  }
  if (pathname.startsWith("/orders")) {
    return {
      title: "Orders",
      subtitle: "Create, update, and track customer orders",
    };
  }
  return {
    title: "Analytics Dashboard",
    subtitle: "Sales, orders, inventory, and customer insights",
  };
}

function AppShellInner({ children }: { children: React.ReactNode }) {
  const pathname = usePathname();
  const [mobileMenuOpen, setMobileMenuOpen] = useState(false);

  const {
    messages,
    isThinking,
    canvasWidgets,
    darkMode,
    moveMode,
    setMoveMode,
    toggleDarkMode,
    sendMessage,
    clearCanvas,
  } = useWorkspace();

  const isDashboard = pathname === "/";
  const meta = getRouteMeta(pathname);

  return (
    <div className="flex h-screen w-full overflow-hidden bg-[var(--surface-canvas)] text-[var(--ink-primary)]">
      <Sidebar
        darkMode={darkMode}
        onToggleDarkMode={toggleDarkMode}
        mobileOpen={mobileMenuOpen}
        onCloseMobile={() => setMobileMenuOpen(false)}
      />

      <div className="relative flex min-w-0 flex-1 flex-col overflow-hidden">
        <header className="flex h-14 shrink-0 items-center justify-between border-b border-[var(--border-subtle)] bg-[var(--surface-card)] px-4 sm:px-6">
          <div className="flex items-center gap-3 min-w-0">
            <button
              type="button"
              onClick={() => setMobileMenuOpen(true)}
              className="rounded-lg p-1.5 text-[var(--ink-secondary)] hover:bg-[var(--surface-subtle)] lg:hidden"
              aria-label="Open navigation"
            >
              <Menu className="h-5 w-5" />
            </button>
            <div className="min-w-0">
              <h1 className="truncate text-sm font-semibold text-[var(--ink-primary)]">
                {meta.title}
              </h1>
              <p className="hidden truncate text-[11px] text-[var(--ink-muted)] sm:block">
                {meta.subtitle}
              </p>
            </div>
          </div>

          {isDashboard && (
            <div className="flex items-center gap-2">
              {moveMode && (
                <button
                  type="button"
                  onClick={() => setMoveMode(false)}
                  className="inline-flex items-center gap-1.5 rounded-lg bg-teal-600 px-3 py-1.5 text-xs font-medium text-white transition-colors hover:bg-teal-700"
                >
                  <Check className="h-3.5 w-3.5" />
                  <span>Done Moving</span>
                </button>
              )}

              {canvasWidgets.length > 0 && (
                <button
                  type="button"
                  onClick={clearCanvas}
                  className="inline-flex items-center gap-1.5 rounded-lg border border-[var(--border-subtle)] bg-[var(--surface-canvas)] px-2.5 py-1.5 text-xs font-medium text-[var(--ink-secondary)] transition-colors hover:border-rose-300 hover:text-rose-600"
                >
                  <Trash2 className="h-3.5 w-3.5" />
                  <span className="hidden sm:inline">Clear Canvas</span>
                </button>
              )}
            </div>
          )}
        </header>

        <main className="min-w-0 flex-1 overflow-y-auto p-4 pb-24 sm:p-6 sm:pb-24">
          <div className="mx-auto max-w-6xl">{children}</div>
        </main>

        <ChatbotPanel
          messages={messages}
          isThinking={isThinking}
          onSendMessage={sendMessage}
        />
      </div>
    </div>
  );
}

export function AppShell({ children }: { children: React.ReactNode }) {
  return (
    <WorkspaceProvider>
      <AppShellInner>{children}</AppShellInner>
    </WorkspaceProvider>
  );
}
