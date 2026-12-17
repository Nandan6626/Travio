"use client";

import Link from "next/link";
import { cn } from "@/lib/cn";

export default function Toast({ toast, onDismiss }) {
  const isError = toast.type === "error";
  const isInfo = toast.type === "info";

  return (
    <div
      role="status"
      className={cn(
        "pointer-events-auto flex items-center justify-between gap-3 rounded-card border bg-surface px-4 py-3 shadow-md",
        isError
          ? "border-danger/50"
          : isInfo
            ? "border-border"
            : "border-success/50"
      )}
    >
      <p
        className={cn(
          "text-sm font-medium",
          isError
            ? "text-[var(--danger-text)]"
            : isInfo
              ? "text-text"
              : "text-[var(--success-text)]"
        )}
      >
        {toast.message}
      </p>
      <div className="flex shrink-0 items-center gap-1.5">
        {toast.action?.label &&
          (toast.action.href ? (
            <Link
              href={toast.action.href}
              onClick={() => onDismiss(toast.id)}
              className="rounded-card px-2 py-1 text-xs font-semibold text-accent hover:bg-accent/10"
            >
              {toast.action.label}
            </Link>
          ) : (
            <button
              type="button"
              onClick={() => {
                toast.action.onClick?.();
                onDismiss(toast.id);
              }}
              className="rounded-card px-2 py-1 text-xs font-semibold text-accent hover:bg-accent/10"
            >
              {toast.action.label}
            </button>
          ))}
        <button
          type="button"
          onClick={() => onDismiss(toast.id)}
          aria-label="Dismiss notification"
          className="rounded-card px-2 py-1 text-xs font-medium text-text-muted hover:bg-border/30"
        >
          Close
        </button>
      </div>
    </div>
  );
}
