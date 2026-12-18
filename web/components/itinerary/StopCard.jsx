"use client";

import { useEffect, useRef, useState } from "react";
import { ExternalLink, Icon, Sparkle } from "@/components/icons/Icons";
import HeartButton from "@/components/saved/HeartButton";
import VoteButton from "@/components/trips/social/VoteButton";
import Badge from "@/components/ui/Badge";
import Button from "@/components/ui/Button";
import { cn } from "@/lib/cn";
import {
  categoryMeta,
  formatDuration,
  formatMoney,
  formatTimeRange,
} from "@/lib/itinerary";
import { dayColor } from "@/lib/map/colors";
import { isValidCoord } from "@/lib/map/geo";

const CHANGE_BADGES = {
  added: { tone: "verified", label: "New" },
  moved: { tone: "info", label: "Moved" },
  retimed: { tone: "estimated", label: "Time changed" },
};

export default function StopCard({
  day,
  stop,
  currency = "INR",
  city = "",
  savedLookup = null,
  voteInfo = null,
  onToggleVote = null,
  isHighlighted = false,
  changeType = null,
  variant = "default",
  onHighlight,
  onOpenStop,
}) {
  const isPublic = variant === "public";
  const cardRef = useRef(null);
  const detailsButtonRef = useRef(null);
  const [expanded, setExpanded] = useState(false);

  useEffect(() => {
    if (!isHighlighted || !cardRef.current) return;
    const reducedMotion =
      typeof window !== "undefined" &&
      window.matchMedia("(prefers-reduced-motion: reduce)").matches;
    cardRef.current.scrollIntoView({
      block: "nearest",
      behavior: reducedMotion ? "auto" : "smooth",
    });
  }, [isHighlighted]);

  const pinColor = dayColor(day);
  const cat = categoryMeta(stop.category);
  const timeRange = formatTimeRange(stop.start_time, stop.duration_min);
  const durationLabel = formatDuration(stop.duration_min);
  const hasPlaceId = Boolean(stop.place_id);
  const hasValidCoords = isValidCoord(stop.lat, stop.lon);
  const osmUrl = hasValidCoords
    ? `https://www.openstreetmap.org/?mlat=${stop.lat}&mlon=${stop.lon}#map=18/${stop.lat}/${stop.lon}`
    : null;

  const notesText = typeof stop.notes === "string" ? stop.notes.trim() : "";
  const whyText = typeof stop.why === "string" ? stop.why.trim() : "";
  const isLongNote = notesText.length > 140;

  let costBadge = null;
  if (typeof stop.cost_estimate === "number" && Number.isFinite(stop.cost_estimate)) {
    if (stop.cost_estimate === 0) {
      costBadge = (
        <Badge tone="neutral" title="Free entry">
          Free
        </Badge>
      );
    } else if (stop.cost_kind === "verified") {
      costBadge = (
        <Badge tone="verified" title="Verified price per person">
          {formatMoney(stop.cost_estimate, currency)} · Verified
        </Badge>
      );
    } else {
      costBadge = (
        <Badge tone="estimated" title="Estimated price per person">
          ~{formatMoney(stop.cost_estimate, currency)}
        </Badge>
      );
    }
  }

  const hasInnerInteractive = hasPlaceId || Boolean(osmUrl) || isLongNote;

  return (
    <div
      ref={cardRef}
      data-stop-id={stop.id}
      tabIndex={hasInnerInteractive ? undefined : 0}
      onMouseEnter={() => onHighlight?.(stop.id)}
      onMouseLeave={() => onHighlight?.(null)}
      onFocus={() => onHighlight?.(stop.id)}
      onBlur={(e) => {
        if (!cardRef.current?.contains(e.relatedTarget)) {
          onHighlight?.(null);
        }
      }}
      className={cn(
        "rounded-card border border-border bg-bg/70 p-3.5 transition-colors",
        isHighlighted
          ? "border-accent ring-2 ring-accent bg-surface"
          : "hover:border-text-muted/60 hover:bg-surface"
      )}
    >
      <div className="flex items-start gap-3">
        <span
          aria-hidden="true"
          className="mt-0.5 flex h-7 w-7 shrink-0 items-center justify-center rounded-full font-heading text-xs font-bold text-white shadow-xs"
          style={{ backgroundColor: pinColor }}
        >
          {stop.order}
        </span>

        <div className="min-w-0 flex-1 space-y-1.5">
          <div className="flex flex-wrap items-baseline justify-between gap-2">
            {(timeRange || durationLabel) && (
              <p className="font-heading text-xs font-bold tabular-nums text-text">
                {timeRange}
                {durationLabel && timeRange && (
                  <span className="ml-2 font-normal text-text-muted">
                    ({durationLabel})
                  </span>
                )}
                {durationLabel && !timeRange && durationLabel}
              </p>
            )}
            <div className="flex flex-wrap items-center gap-1.5">
              {changeType && CHANGE_BADGES[changeType] && (
                <Badge tone={CHANGE_BADGES[changeType].tone}>
                  {CHANGE_BADGES[changeType].label}
                </Badge>
              )}
              {costBadge}
            </div>
          </div>

          <div className="flex items-start justify-between gap-2">
            <h4 className="font-heading text-base font-bold leading-snug text-text">
              {stop.name}
            </h4>
            {!isPublic && (
              <div data-print="hide" className="-mr-2 -mt-2 flex shrink-0 items-center gap-0.5">
                {onToggleVote && (
                  <VoteButton
                    itemId={stop.id}
                    voteInfo={voteInfo}
                    onToggle={onToggleVote}
                  />
                )}
                <HeartButton
                  item={stop}
                  source="plan"
                  city={city}
                  savedLookup={savedLookup}
                />
              </div>
            )}
          </div>

          {!isPublic && whyText && (
            <p className="inline-flex items-start gap-1.5 text-xs font-medium text-primary">
              <Sparkle className="mt-0.5 h-3.5 w-3.5 shrink-0" />
              <span>Why: {whyText}</span>
            </p>
          )}

          <p className="inline-flex items-center gap-1.5 text-xs font-medium text-text-muted">
            <Icon name={cat.icon} className="h-3.5 w-3.5 shrink-0" />
            <span>{cat.label}</span>
          </p>

          {!isPublic && notesText && (
            <div className="pt-0.5 text-sm leading-relaxed text-text-muted">
              <p className={!expanded && isLongNote ? "line-clamp-3" : undefined}>
                {notesText}
              </p>
              {isLongNote && (
                <button
                  type="button"
                  onClick={() => setExpanded((prev) => !prev)}
                  className="mt-1 cursor-pointer font-heading text-xs font-semibold text-[var(--success-text)] underline-offset-4 hover:underline"
                >
                  {expanded ? "Less" : "More"}
                </button>
              )}
            </div>
          )}

          {(hasPlaceId || osmUrl) && (
            <div data-print="hide" className="pt-1">
              {hasPlaceId ? (
                <Button
                  ref={detailsButtonRef}
                  type="button"
                  variant="ghost"
                  size="sm"
                  onClick={() => onOpenStop?.(stop, detailsButtonRef.current)}
                  className="-ml-2 min-h-[36px] px-2.5 text-xs font-semibold text-[var(--success-text)]"
                >
                  Details
                </Button>
              ) : (
                <a
                  href={osmUrl}
                  target="_blank"
                  rel="noopener noreferrer"
                  className="inline-flex min-h-[36px] items-center gap-1 font-heading text-xs font-semibold text-[var(--success-text)] underline-offset-4 hover:underline"
                >
                  <span>Open in map</span>
                  <ExternalLink className="h-3.5 w-3.5" />
                </a>
              )}
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
