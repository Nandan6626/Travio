"use client";

import { useEffect, useState } from "react";
import { MapPin } from "@/components/icons/Icons";
import { cn } from "@/lib/cn";

export default function MessageBubble({ message }) {
  const isUser = message?.role === "user";
  const kind = message?.kind || "note";
  const [timeTitle, setTimeTitle] = useState("");

  useEffect(() => {
    if (!message?.created_at) return;
    const parsed = new Date(message.created_at);
    if (Number.isNaN(parsed.getTime())) return;
    const formatted = parsed.toLocaleTimeString([], {
      hour: "2-digit",
      minute: "2-digit",
    });
    const timer = setTimeout(() => setTimeTitle(formatted), 0);
    return () => clearTimeout(timer);
  }, [message?.created_at]);

  if (isUser) {
    return (
      <div className="flex justify-end">
        <div
          title={timeTitle || undefined}
          className="max-w-[85%] rounded-card bg-primary px-3.5 py-2.5 text-sm leading-relaxed text-primary-text shadow-xs"
        >
          {kind === "edit" && (
            <p className="mb-1 font-heading text-[11px] font-bold uppercase tracking-wide text-primary-text/75">
              Change request
            </p>
          )}
          <p className="whitespace-pre-wrap break-words">{message.content}</p>
        </div>
      </div>
    );
  }

  const label =
    kind === "question" ? "Question" : kind === "error" ? "Problem" : null;

  return (
    <div className="flex items-start gap-2.5">
      <div
        aria-hidden="true"
        className="mt-0.5 flex h-7 w-7 shrink-0 items-center justify-center rounded-full border border-border bg-surface text-accent"
      >
        <MapPin className="h-4 w-4" />
      </div>

      <div
        title={timeTitle || undefined}
        className={cn(
          "max-w-[85%] rounded-card border border-border bg-surface px-3.5 py-2.5 text-sm leading-relaxed text-text",
          kind === "question" && "border-l-4 border-l-accent",
          kind === "error" && "border-l-4 border-l-danger"
        )}
      >
        {label && (
          <p
            className={cn(
              "mb-1 font-heading text-xs font-bold uppercase tracking-wide",
              kind === "question" && "text-[var(--accent-text)]",
              kind === "error" && "text-[var(--danger-text)]"
            )}
          >
            {label}
          </p>
        )}
        <p className="whitespace-pre-wrap break-words">{message.content}</p>
      </div>
    </div>
  );
}
