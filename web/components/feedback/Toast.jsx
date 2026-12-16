"use client";

import { cn } from "@/lib/cn";

export default function Toast({ toast, onDismiss }) {
  const isError = toast.type === "error";

  return (
    <div
      role="status"
      className={cn(
        "pointer-events-auto flex items-center justify-between gap-3 rounded-card border bg-surface px-4 py-3 shadow-md",
        isError ? "border-danger/50" : "border-success/50"
      )}
    >
      <p
        className={cn(
          "text-sm font-medium",
          isError ? "text-[var(--danger-text)]" : "text-[var(--success-text)]"
        )}
      >
        {toast.message}
      </p>
      <button
        type="button"
        onClick={() => onDismiss(toast.id)}
        aria-label="Dismiss notification"
        className="rounded-card px-2 py-1 text-xs font-medium text-text-muted hover:bg-border/30"
      >
        Close
      </button>
    </div>
  );
}
