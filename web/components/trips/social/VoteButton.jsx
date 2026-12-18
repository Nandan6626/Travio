"use client";

import { cn } from "@/lib/cn";
import { voteLabel, votersText } from "@/lib/social";

export default function VoteButton({
  itemId,
  voteInfo = null,
  disabled = false,
  onToggle,
}) {
  const count = Number(voteInfo?.count) || 0;
  const mine = Boolean(voteInfo?.mine);
  const voters = Array.isArray(voteInfo?.voters) ? voteInfo.voters : [];

  const titleText =
    voters.length > 0
      ? `Liked by ${votersText(voters, count)}`
      : mine
        ? "Remove your like"
        : "Like this stop";

  return (
    <button
      type="button"
      disabled={disabled}
      onClick={(e) => {
        e.stopPropagation();
        onToggle?.(itemId);
      }}
      aria-label={voteLabel(count, mine)}
      aria-pressed={mine}
      title={titleText}
      className={cn(
        "inline-flex min-h-[44px] min-w-[44px] shrink-0 cursor-pointer items-center justify-center gap-1.5 rounded-card border px-2.5 py-1.5 text-xs font-semibold transition-colors focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-accent disabled:opacity-60",
        mine
          ? "border-accent/50 bg-accent/10 text-accent"
          : "border-border bg-surface text-text-muted hover:border-text-muted hover:text-text"
      )}
    >
      <svg
        aria-hidden="true"
        viewBox="0 0 24 24"
        className="h-4 w-4 shrink-0"
        fill={mine ? "currentColor" : "none"}
        stroke="currentColor"
        strokeWidth="2"
        strokeLinecap="round"
        strokeLinejoin="round"
      >
        <path d="M7 10v12" />
        <path d="M15 5.88 14 10h5.83a2 2 0 0 1 1.92 2.56l-2.33 8A2 2 0 0 1 17.5 22H4a2 2 0 0 1-2-2v-8a2 2 0 0 1 2-2h2.76a2 2 0 0 0 1.79-1.11L12 2a3.13 3.13 0 0 1 3 3.88Z" />
      </svg>
      {count > 0 && <span className="tabular-nums">{count}</span>}
    </button>
  );
}
