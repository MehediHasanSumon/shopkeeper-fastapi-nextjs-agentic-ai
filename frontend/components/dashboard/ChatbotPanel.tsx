"use client";

import React, { useEffect, useRef, useState } from "react";
import {
  Bot,
  Maximize2,
  MessageSquare,
  Minimize2,
  Minus,
  SendHorizontal,
} from "lucide-react";
import type { ChatMessage } from "@/types/widgets";
import { MarkdownViewer } from "./MarkdownViewer";

interface ChatbotPanelProps {
  messages: ChatMessage[];
  isThinking: boolean;
  onSendMessage: (text: string) => void;
}

export function ChatbotPanel({
  messages,
  isThinking,
  onSendMessage,
}: ChatbotPanelProps) {
  const [input, setInput] = useState("");
  const [isOpen, setIsOpen] = useState(false);
  const [isExpanded, setIsExpanded] = useState(false);
  const scrollRef = useRef<HTMLDivElement | null>(null);

  useEffect(() => {
    const el = scrollRef.current;
    if (el && isOpen) {
      el.scrollTo({ top: el.scrollHeight, behavior: "smooth" });
    }
  }, [messages, isThinking, isOpen]);

  const handleSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    const trimmed = input.trim();
    if (!trimmed || isThinking) return;
    onSendMessage(trimmed);
    setInput("");
  };

  if (!isOpen) {
    return (
      <div className="fixed bottom-5 right-5 z-40">
        <button
          type="button"
          onClick={() => setIsOpen(true)}
          className="inline-flex items-center gap-2.5 rounded-full border border-teal-700/20 bg-teal-600 px-4 py-3 text-xs font-semibold text-white shadow-lg transition-all hover:bg-teal-700 hover:shadow-xl"
          aria-label="Open Shopkeeper chat"
        >
          <Bot className="h-4 w-4" />
          <span>Shopkeeper</span>
          {messages.length > 0 && (
            <span className="inline-flex h-5 min-w-5 items-center justify-center rounded-full bg-white/20 px-1.5 text-[10px] font-semibold tabular-nums text-white">
              {messages.length}
            </span>
          )}
        </button>
      </div>
    );
  }

  return (
    <div
      className={`fixed bottom-5 right-5 z-40 flex flex-col overflow-hidden rounded-2xl border border-[var(--border-strong)] bg-[var(--surface-card)] shadow-2xl transition-all duration-200 ${
        isExpanded
          ? "h-[78vh] w-[min(560px,calc(100vw-2.5rem))]"
          : "h-[520px] max-h-[calc(100vh-5rem)] w-[min(390px,calc(100vw-2.5rem))]"
      }`}
    >
      {/* Header */}
      <div className="flex h-12 shrink-0 items-center justify-between border-b border-[var(--border-subtle)] bg-[var(--surface-card)] px-4">
        <div className="flex items-center gap-2.5 min-w-0">
          <span className="flex h-7 w-7 shrink-0 items-center justify-center rounded-lg bg-[var(--accent-soft)] text-teal-700 dark:text-teal-300">
            <Bot className="h-4 w-4" />
          </span>
          <div className="min-w-0">
            <h2 className="truncate text-xs font-semibold text-[var(--ink-primary)]">
              Shopkeeper
            </h2>
            <p className="truncate text-[10px] text-[var(--ink-muted)]">
              Business insights &amp; reporting
            </p>
          </div>
        </div>

        <div className="flex items-center gap-1">
          <button
            type="button"
            onClick={() => setIsExpanded((prev) => !prev)}
            className="flex h-7 w-7 items-center justify-center rounded-lg text-[var(--ink-muted)] transition-colors hover:bg-[var(--surface-subtle)] hover:text-[var(--ink-primary)]"
            title={isExpanded ? "Restore size" : "Expand chat"}
            aria-label={isExpanded ? "Restore chat size" : "Expand chat"}
          >
            {isExpanded ? (
              <Minimize2 className="h-3.5 w-3.5" />
            ) : (
              <Maximize2 className="h-3.5 w-3.5" />
            )}
          </button>
          <button
            type="button"
            onClick={() => setIsOpen(false)}
            className="flex h-7 w-7 items-center justify-center rounded-lg text-[var(--ink-muted)] transition-colors hover:bg-[var(--surface-subtle)] hover:text-[var(--ink-primary)]"
            title="Hide chat"
            aria-label="Hide chat"
          >
            <Minus className="h-4 w-4" />
          </button>
        </div>
      </div>

      {/* Messages Area */}
      <div ref={scrollRef} className="flex-1 space-y-4 overflow-y-auto p-4">
        {messages.length === 0 && !isThinking && (
          <div className="flex h-full flex-col items-center justify-center px-4 text-center">
            <div className="flex h-10 w-10 items-center justify-center rounded-xl bg-[var(--surface-subtle)] text-teal-600 dark:text-teal-400">
              <MessageSquare className="h-5 w-5" />
            </div>
            <p className="mt-3 text-xs font-semibold text-[var(--ink-primary)]">
              Hi, I&apos;m Shopkeeper
            </p>
            <p className="mt-1 text-[11px] leading-relaxed text-[var(--ink-muted)]">
              Ask about sales, orders, products, or customers to get instant
              answers and interactive reports.
            </p>
          </div>
        )}

        {messages.map((msg) => {
          const isUser = msg.role === "user";
          return (
            <div
              key={msg.id}
              className={`flex flex-col ${isUser ? "items-end" : "items-start"}`}
            >
              <div
                className={`max-w-[85%] rounded-2xl px-3.5 py-2.5 text-xs leading-relaxed ${
                  isUser
                    ? "rounded-br-sm whitespace-pre-wrap bg-teal-600 text-white"
                    : "rounded-bl-sm border border-[var(--border-subtle)] bg-[var(--surface-canvas)] text-[var(--ink-secondary)]"
                }`}
              >
                {isUser ? (
                  msg.content
                ) : (
                  <MarkdownViewer content={msg.content} />
                )}
              </div>

              <span className="mt-1 px-1 text-[10px] text-[var(--ink-muted)]">
                {msg.timestamp}
              </span>
            </div>
          );
        })}

        {isThinking && (
          <div className="flex items-start">
            <div className="inline-flex items-center gap-1.5 rounded-2xl rounded-bl-sm border border-[var(--border-subtle)] bg-[var(--surface-canvas)] px-3.5 py-2.5 text-xs text-[var(--ink-muted)]">
              <span>Shopkeeper is analyzing</span>
              <span className="inline-flex gap-0.5">
                <span className="h-1 w-1 animate-bounce rounded-full bg-teal-600 [animation-delay:-0.2s]" />
                <span className="h-1 w-1 animate-bounce rounded-full bg-teal-600 [animation-delay:-0.1s]" />
                <span className="h-1 w-1 animate-bounce rounded-full bg-teal-600" />
              </span>
            </div>
          </div>
        )}
      </div>

      {/* Input Bar */}
      <form
        onSubmit={handleSubmit}
        className="flex shrink-0 items-center gap-2 border-t border-[var(--border-subtle)] bg-[var(--surface-card)] p-2.5"
      >
        <input
          type="text"
          value={input}
          onChange={(e) => setInput(e.target.value)}
          placeholder="Ask Shopkeeper..."
          className="h-9 min-w-0 flex-1 rounded-xl border border-[var(--border-subtle)] bg-[var(--surface-canvas)] px-3 text-xs text-[var(--ink-primary)] placeholder:text-[var(--ink-muted)] focus:border-teal-600 focus:outline-none"
        />
        <button
          type="submit"
          disabled={!input.trim() || isThinking}
          className="inline-flex h-9 w-9 shrink-0 items-center justify-center rounded-xl bg-teal-600 text-white transition-colors hover:bg-teal-700 disabled:cursor-not-allowed disabled:opacity-50"
          aria-label="Send message"
        >
          <SendHorizontal className="h-4 w-4" />
        </button>
      </form>
    </div>
  );
}
