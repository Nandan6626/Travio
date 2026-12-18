"use client";

import { useEffect, useState } from "react";
import { cn } from "@/lib/cn";

export function markDayCommentsSeen(tripId, dayId, isoTimestamp) {
  if (typeof window === "undefined" || !tripId || !dayId) return;
  try {
    const val = isoTimestamp || new Date().toISOString();
    window.localStorage.setItem(`travio:comments:seen:${tripId}:${dayId}`, val);
  } catch {
    // Ignore storage quota errors
  }
}

export default function DayCommentsButton({
  tripId,
  dayId,
  dayNumber,
  count = 0,
  latestActivityAt = null,
  onClick,
}) {
  const [seenAt, setSeenAt] = useState(null);

  useEffect(() => {
    if (!tripId || !dayId) return;
    const t = setTimeout(() => {
      try {
        const stored = window.localStorage.getItem(
          `travio:comments:seen:${tripId}:${dayId}`
        );
        setSeenAt(stored || "");
      } catch {
        setSeenAt("");
      }
    }, 0);
    return () => clearTimeout(t);
  }, [tripId, dayId, count]);

  let hasUnread = false;
  if (count > 0 && latestActivityAt && seenAt !== null) {
    const latestMs = Date.parse(latestActivityAt);
    const seenMs = seenAt ? Date.parse(seenAt) : 0;
    if (!Number.isNaN(latestMs) && latestMs > seenMs) {
      hasUnread = true;
    }
  }

  return (
    <button
      type="button"
      data-print="hide"
      onClick={() => {
        markDayCommentsSeen(tripId, dayId, latestActivityAt);
        setSeenAt(latestActivityAt || new Date().toISOString());
        onClick?.();
      }}
      aria-label={
        count > 0
          ? `Open Day ${dayNumber} comments (${count})`
          : `Open Day ${dayNumber} comments`
      }
      className={cn(
        "relative inline-flex min-h-[36px] cursor-pointer items-center gap-1.5 rounded-card border border-border bg-bg px-2.5 py-1 font-heading text-xs font-semibold text-text transition-colors hover:border-accent"
      )}
    >
      <svg
        aria-hidden="true"
        viewBox="0 0 24 24"
        className="h-3.5 w-3.5 shrink-0 text-text-muted"
        fill="none"
        stroke="currentColor"
        strokeWidth="2"
        strokeLinecap="round"
        strokeLinejoin="round"
      >
        <path d="M21 15a2 2 0 0 1-2 2H7l-4 4V5a2 2 0 0 1 2-2h14a2 2 0 0 1 2 2z" />
      </svg>
      <span>{count > 0 ? `Comments (${count})` : "Comments"}</span>
      {hasUnread && (
        <span
          aria-label="New comments"
          className="h-2 w-2 shrink-0 rounded-full bg-accent"
        />
      )}
    </button>
  );
}
