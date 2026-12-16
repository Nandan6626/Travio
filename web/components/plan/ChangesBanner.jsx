"use client";

import { useState } from "react";
import Badge from "@/components/ui/Badge";
import Button from "@/components/ui/Button";
import { Close, RotateCcw } from "@/components/icons/Icons";

function buildSummaryBadges(diff) {
  const items = [];
  if (diff.added.length > 0) {
    items.push({
      key: "added",
      tone: "verified",
      label: `+${diff.added.length} added`,
    });
  }
  if (diff.removed.length > 0) {
    items.push({
      key: "removed",
      tone: "warning",
      label: `−${diff.removed.length} removed`,
    });
  }
  if (diff.moved.length > 0) {
    items.push({
      key: "moved",
      tone: "info",
      label: `${diff.moved.length} moved`,
    });
  }
  if (diff.retimed.length > 0) {
    items.push({
      key: "retimed",
      tone: "estimated",
      label: `${diff.retimed.length} time changed`,
    });
  }
  return items;
}

export default function ChangesBanner({
  summary,
  diff,
  canUndo = false,
  undoing = false,
  onUndo,
  onDismiss,
}) {
  const [expanded, setExpanded] = useState(false);

  if (!diff && !summary) return null;

  const badges = diff ? buildSummaryBadges(diff) : [];
  const hasDetails = Boolean(diff && diff.count > 0);

  return (
    <div
      data-print="hide"
      role="region"
      aria-label="Recent plan changes"
      className="rounded-card border border-accent/50 bg-surface p-4 shadow-xs"
    >
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div className="min-w-0 flex-1 space-y-2">
          <p className="font-heading text-sm font-bold text-text">
            {summary || "Plan updated"}
          </p>

          {badges.length > 0 && (
            <div className="flex flex-wrap items-center gap-1.5">
              {badges.map((item) => (
                <Badge key={item.key} tone={item.tone}>
                  {item.label}
                </Badge>
              ))}
            </div>
          )}
        </div>

        <div className="flex shrink-0 flex-wrap items-center gap-2">
          {canUndo && (
            <Button
              type="button"
              variant="secondary"
              size="sm"
              loading={undoing}
              onClick={onUndo}
              className="[&>span]:inline-flex [&>span]:items-center [&>span]:gap-1.5"
            >
              <RotateCcw className="h-3.5 w-3.5" />
              <span>Undo</span>
            </Button>
          )}

          <button
            type="button"
            aria-label="Dismiss change summary"
            onClick={onDismiss}
            className="inline-flex h-9 w-9 cursor-pointer items-center justify-center rounded-card border border-border bg-bg text-text-muted transition-colors hover:border-text-muted hover:text-text"
          >
            <Close className="h-4 w-4" />
          </button>
        </div>
      </div>

      {hasDetails && (
        <div className="mt-2.5 border-t border-border/70 pt-2">
          <button
            type="button"
            aria-expanded={expanded}
            onClick={() => setExpanded((prev) => !prev)}
            className="cursor-pointer font-heading text-xs font-semibold text-[var(--accent-text)] underline-offset-4 hover:underline"
          >
            {expanded
              ? "Hide details"
              : `Show details (${diff.count})`}
          </button>

          {expanded && (
            <ul className="mt-2 space-y-1 text-xs text-text-muted">
              {diff.added.map((entry, idx) => (
                <li key={`add-${entry.day}-${idx}`}>
                  <span className="font-semibold text-[var(--success-text)]">
                    + Added:
                  </span>{" "}
                  {entry.stop?.name} (Day {entry.day})
                </li>
              ))}
              {diff.removed.map((entry, idx) => (
                <li key={`rem-${entry.day}-${idx}`}>
                  <span className="font-semibold text-[var(--danger-text)]">
                    − Removed:
                  </span>{" "}
                  {entry.stop?.name} (was Day {entry.day})
                </li>
              ))}
              {diff.moved.map((entry, idx) => (
                <li key={`mov-${idx}`}>
                  <span className="font-semibold text-text">Moved:</span>{" "}
                  {entry.stop?.name} (Day {entry.fromDay} #{entry.fromOrder} → Day{" "}
                  {entry.toDay} #{entry.toOrder})
                </li>
              ))}
              {diff.retimed.map((entry, idx) => (
                <li key={`tim-${idx}`}>
                  <span className="font-semibold text-[var(--accent-text)]">
                    Time:
                  </span>{" "}
                  {entry.stop?.name} (Day {entry.day}: {entry.from || "—"} →{" "}
                  {entry.to || "—"})
                </li>
              ))}
            </ul>
          )}
        </div>
      )}
    </div>
  );
}
