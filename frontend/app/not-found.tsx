import Link from "next/link";
import { ArrowLeft } from "lucide-react";

export default function NotFound() {
  return (
    <div className="flex min-h-[60vh] flex-col items-center justify-center rounded-xl border border-[var(--border-subtle)] bg-[var(--surface-card)] p-8 text-center">
      <span className="rounded-full bg-[var(--surface-subtle)] px-3 py-1 text-xs font-semibold tabular-nums text-[var(--ink-secondary)]">
        404
      </span>
      <h2 className="mt-3 text-base font-semibold text-[var(--ink-primary)]">
        Page not found
      </h2>
      <p className="mt-1 max-w-sm text-xs text-[var(--ink-muted)]">
        The page you are looking for does not exist or has been moved.
      </p>
      <Link
        href="/"
        className="mt-5 inline-flex items-center gap-1.5 rounded-lg bg-teal-600 px-4 py-2 text-xs font-medium text-white transition-colors hover:bg-teal-700"
      >
        <ArrowLeft className="h-3.5 w-3.5" />
        Back to Dashboard
      </Link>
    </div>
  );
}
