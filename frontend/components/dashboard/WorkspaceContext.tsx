"use client";

import React, {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useState,
} from "react";
import type { ChatMessage, WidgetSpec } from "@/types/widgets";
import {
  clearSavedWidgets,
  deleteSavedWidget,
  fetchSavedWidgets,
  reorderSavedWidgets,
  sendChatMessage,
  togglePinWidget,
} from "@/lib/api";

function formatClockNow(): string {
  const now = new Date();
  return now.toLocaleTimeString("en-US", {
    hour: "2-digit",
    minute: "2-digit",
    hour12: false,
  });
}

interface WorkspaceContextValue {
  messages: ChatMessage[];
  isThinking: boolean;
  canvasWidgets: WidgetSpec[];
  loadingWidgets: boolean;
  darkMode: boolean;
  moveMode: boolean;
  setMoveMode: React.Dispatch<React.SetStateAction<boolean>>;
  toggleDarkMode: () => void;
  sendMessage: (text: string) => Promise<void>;
  removeWidget: (widgetId: string) => Promise<void>;
  togglePin: (widgetId: string) => Promise<void>;
  reorderWidgets: (reordered: WidgetSpec[]) => Promise<void>;
  clearCanvas: () => Promise<void>;
}

const WorkspaceContext = createContext<WorkspaceContextValue | null>(null);

export function WorkspaceProvider({ children }: { children: React.ReactNode }) {
  const [messages, setMessages] = useState<ChatMessage[]>([]);
  const [isThinking, setIsThinking] = useState(false);
  const [canvasWidgets, setCanvasWidgets] = useState<WidgetSpec[]>([]);
  const [loadingWidgets, setLoadingWidgets] = useState(true);
  const [darkMode, setDarkMode] = useState(false);
  const [moveMode, setMoveMode] = useState(false);

  useEffect(() => {
    let active = true;
    fetchSavedWidgets()
      .then((savedWidgets) => {
        if (!active) return;
        setCanvasWidgets(savedWidgets);
      })
      .finally(() => {
        if (active) setLoadingWidgets(false);
      });
    return () => {
      active = false;
    };
  }, []);

  const toggleDarkMode = useCallback(() => {
    setDarkMode((prev) => {
      const next = !prev;
      if (typeof document !== "undefined") {
        document.documentElement.classList.toggle("dark", next);
      }
      return next;
    });
  }, []);

  const removeWidget = useCallback(async (widgetId: string) => {
    setCanvasWidgets((prev) => prev.filter((w) => w.id !== widgetId));
    const remaining = await deleteSavedWidget(widgetId);
    if (remaining !== null) {
      setCanvasWidgets(remaining);
    }
  }, []);

  const togglePin = useCallback(async (widgetId: string) => {
    const updated = await togglePinWidget(widgetId);
    if (updated !== null) {
      setCanvasWidgets(updated);
    }
  }, []);

  const reorderWidgets = useCallback(async (reordered: WidgetSpec[]) => {
    setCanvasWidgets(reordered);
    const saved = await reorderSavedWidgets(reordered.map((w) => w.id));
    if (saved !== null) {
      setCanvasWidgets(saved);
    }
  }, []);

  const clearCanvas = useCallback(async () => {
    setMoveMode(false);
    setCanvasWidgets([]);
    await clearSavedWidgets();
  }, []);

  const sendMessage = useCallback(
    async (text: string) => {
      const userMessage: ChatMessage = {
        id: `user-${Date.now()}`,
        role: "user",
        content: text,
        timestamp: formatClockNow(),
      };

      const historyPayload = messages.slice(-6).map((m) => ({
        role: m.role,
        content: m.content,
      }));

      setMessages((prev) => [...prev, userMessage]);
      setIsThinking(true);

      try {
        const reply = await sendChatMessage(text, historyPayload);

        if (reply.dashboardUpdated) {
          setCanvasWidgets(reply.widgets);
        }

        const botMessage: ChatMessage = {
          id: `bot-${Date.now()}`,
          role: "assistant",
          content: reply.content,
          toolsUsed: reply.toolsUsed,
          renderedWidgetCount: reply.dashboardUpdated ? 1 : 0,
          timestamp: formatClockNow(),
        };
        setMessages((prev) => [...prev, botMessage]);
      } finally {
        setIsThinking(false);
      }
    },
    [messages]
  );

  return (
    <WorkspaceContext.Provider
      value={{
        messages,
        isThinking,
        canvasWidgets,
        loadingWidgets,
        darkMode,
        moveMode,
        setMoveMode,
        toggleDarkMode,
        sendMessage,
        removeWidget,
        togglePin,
        reorderWidgets,
        clearCanvas,
      }}
    >
      {children}
    </WorkspaceContext.Provider>
  );
}

export function useWorkspace(): WorkspaceContextValue {
  const ctx = useContext(WorkspaceContext);
  if (!ctx) {
    throw new Error("useWorkspace must be used within WorkspaceProvider");
  }
  return ctx;
}
