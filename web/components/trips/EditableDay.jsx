"use client";

import { useEffect, useRef, useState } from "react";
import { useDroppable } from "@dnd-kit/core";
import { SortableContext, verticalListSortingStrategy } from "@dnd-kit/sortable";
import { MoreHorizontal, Trash } from "@/components/icons/Icons";
import TravelConnector from "@/components/itinerary/TravelConnector";
import EditableStop from "@/components/trips/EditableStop";
import DayCommentsButton from "@/components/trips/social/DayCommentsButton";
import WeatherChip from "@/components/itinerary/WeatherChip";
import Button from "@/components/ui/Button";
import Card from "@/components/ui/Card";
import {
  formatDayDate,
  formatDistance,
  formatDuration,
  formatMoney,
  parseTimeMinutes,
} from "@/lib/itinerary";
import { dayColor } from "@/lib/map/colors";

function hasTightTiming(prevStop, nextStop) {
  const prevStart = parseTimeMinutes(prevStop?.start_time);
  const nextStart = parseTimeMinutes(nextStop?.start_time);
  if (prevStart === null || nextStart === null) return false;
  const dur =
    typeof prevStop?.duration_min === "number" ? prevStop.duration_min : 0;
  const travel =
    typeof nextStop?.travel_from_prev_min === "number"
      ? nextStop.travel_from_prev_min
      : 0;
  return nextStart < prevStart + dur + travel;
}

export default function EditableDay({
  day,
  days,
  currency = "INR",
  city = "",
  savedLookup = null,
  tripId = null,
  socialSummary = null,
  onToggleVote = null,
  onOpenDayComments = null,
  collapsed = false,
  disabled = false,
  isSaving = false,
  highlightedStopId,
  onExpandDay,
  onHighlightStop,
  onRenameDay,
  onRequestDeleteDay,
  onOpenAddStop,
  onInlineUpdateStop,
  onOpenEditStop,
  onMoveUp,
  onMoveDown,
  onMoveToDay,
  onDeleteStop,
  onOpenDetails,
  cardRef,
}) {
  const { setNodeRef: setDropRef, isOver } = useDroppable({
    id: `day:${day.id}`,
    data: { type: "day", dayId: day.id },
  });

  const [editingTitle, setEditingTitle] = useState(false);
  const [titleDraft, setTitleDraft] = useState(day.title || `Day ${day.day_number}`);
  const [menuOpen, setMenuOpen] = useState(false);
  const menuRef = useRef(null);
  const titleInputRef = useRef(null);

  useEffect(() => {
    if (!menuOpen) return;
    function handleOutside(event) {
      if (menuRef.current && !menuRef.current.contains(event.target)) {
        setMenuOpen(false);
      }
    }
    document.addEventListener("mousedown", handleOutside);
    return () => document.removeEventListener("mousedown", handleOutside);
  }, [menuOpen]);

  function startEditingTitle() {
    if (disabled) return;
    setTitleDraft(day.title || `Day ${day.day_number}`);
    setEditingTitle(true);
    setMenuOpen(false);
    requestAnimationFrame(() => titleInputRef.current?.focus());
  }

  function commitTitle() {
    setEditingTitle(false);
    const cleaned = titleDraft.trim();
    if (!cleaned || cleaned === (day.title || "")) return;
    onRenameDay?.(day.id, cleaned);
  }

  const items = Array.isArray(day.items) ? day.items : [];
  const itemIds = items.map((i) => i.id);
  const borderColor = dayColor(day.day_number);
  const dateText = formatDayDate(day.date);

  const spend = items.reduce(
    (sum, s) => sum + (typeof s.cost_estimate === "number" ? s.cost_estimate : 0),
    0
  );
  const travelMin = items.reduce(
    (sum, s) =>
      sum + (typeof s.travel_from_prev_min === "number" ? s.travel_from_prev_min : 0),
    0
  );

  let routeSummary = null;
  if (day.route?.source === "osrm") {
    const dist = formatDistance(day.route.distance_km);
    const dur = formatDuration(day.route.duration_min);
    routeSummary = [
      dist ? `${dist} by road` : null,
      dur ? `${dur} drive` : null,
    ]
      .filter(Boolean)
      .join(" · ");
  } else if (day.route?.source === "estimate") {
    const dist = formatDistance(day.route.distance_km);
    routeSummary = dist ? `about ${dist} · estimate` : "estimate";
  } else if (travelMin > 0) {
    routeSummary = `${formatDuration(travelMin)} travel`;
  }

  const summaryBits = [
    `${items.length} ${items.length === 1 ? "stop" : "stops"}`,
    routeSummary || null,
    spend > 0 ? `about ${formatMoney(spend, currency)} per person` : null,
  ].filter(Boolean);

  return (
    <Card
      ref={cardRef}
      className="scroll-mt-16 space-y-4 border-l-4 border-border bg-surface p-4 sm:p-5"
      style={{ borderLeftColor: borderColor }}
    >
      <div className="flex items-start justify-between gap-2">
        <div className="min-w-0 flex-1 space-y-1">
          <p className="font-heading text-xs font-bold uppercase tracking-wide text-text-muted">
            Day {day.day_number}
            {dateText ? ` · ${dateText}` : ""}
          </p>

          {editingTitle ? (
            <input
              ref={titleInputRef}
              type="text"
              maxLength={120}
              value={titleDraft}
              onChange={(e) => setTitleDraft(e.target.value)}
              onBlur={commitTitle}
              onKeyDown={(e) => {
                if (e.key === "Enter") {
                  e.preventDefault();
                  commitTitle();
                } else if (e.key === "Escape") {
                  setEditingTitle(false);
                }
              }}
              className="w-full rounded-card border border-accent bg-bg px-2.5 py-1 font-heading text-lg font-extrabold text-text focus:outline-none"
            />
          ) : (
            <button
              type="button"
              onClick={startEditingTitle}
              title="Click to rename day"
              className="block w-full cursor-pointer text-left font-heading text-lg font-extrabold tracking-tight text-text hover:underline"
            >
              {day.title || `Day ${day.day_number}`}
            </button>
          )}
        </div>

        <div className="flex shrink-0 items-center gap-2">
          <WeatherChip weather={day.weather} />

          <div ref={menuRef} className="relative">
            <button
              type="button"
              aria-label={`Day ${day.day_number} options`}
              aria-haspopup="menu"
              aria-expanded={menuOpen}
              disabled={disabled}
              onClick={() => setMenuOpen((prev) => !prev)}
              className="inline-flex h-9 w-9 cursor-pointer items-center justify-center rounded-card border border-border bg-bg text-text hover:border-text-muted disabled:opacity-50"
            >
              <MoreHorizontal className="h-4 w-4" />
            </button>

            {menuOpen && (
              <div
                role="menu"
                className="absolute right-0 z-30 mt-1.5 w-40 rounded-card border border-border bg-surface p-1 shadow-lg"
              >
                <button
                  type="button"
                  role="menuitem"
                  onClick={startEditingTitle}
                  className="flex min-h-[36px] w-full cursor-pointer items-center rounded-card px-3 py-1.5 text-left text-sm font-medium text-text hover:bg-bg"
                >
                  Rename
                </button>
                <button
                  type="button"
                  role="menuitem"
                  onClick={() => {
                    setMenuOpen(false);
                    onRequestDeleteDay?.(day);
                  }}
                  className="flex min-h-[36px] w-full cursor-pointer items-center gap-2 rounded-card px-3 py-1.5 text-left text-sm font-medium text-[var(--danger-text)] hover:bg-danger/10"
                >
                  <Trash className="h-4 w-4" />
                  <span>Delete day</span>
                </button>
              </div>
            )}
          </div>
        </div>
      </div>

      <div className="flex flex-wrap items-center justify-between gap-2 border-t border-border/70 pt-3">
        <p className="text-xs font-medium text-text-muted">
          {summaryBits.join(" · ")}
        </p>

        <div className="flex items-center gap-2">
          {onOpenDayComments && tripId && day?.id && (
            <DayCommentsButton
              tripId={tripId}
              dayId={day.id}
              dayNumber={day.day_number}
              count={socialSummary?.comment_counts?.[day.id] || 0}
              latestActivityAt={socialSummary?.latest_activity_at || null}
              onClick={() => onOpenDayComments(day)}
            />
          )}

          {collapsed && (
            <Button
              type="button"
              variant="secondary"
              size="sm"
              onClick={() => onExpandDay?.()}
            >
              Show day
            </Button>
          )}
        </div>
      </div>

      {!collapsed && (
        <div
          ref={setDropRef}
          className={
            isOver
              ? "rounded-card bg-accent/10 p-1.5 transition-colors"
              : "transition-colors"
          }
        >
          <SortableContext
            id={`day:${day.id}`}
            items={itemIds}
            strategy={verticalListSortingStrategy}
          >
            {items.length === 0 ? (
              <p className="rounded-card border border-dashed border-border py-5 text-center text-xs text-text-muted">
                Drop a stop here or add one below.
              </p>
            ) : (
              <ol className="space-y-1.5">
                {items.map((stop, idx) => (
                  <li key={stop.id}>
                    {idx > 0 && (
                      <div className="relative">
                        <TravelConnector
                          travelMin={stop.travel_from_prev_min}
                          tightTiming={hasTightTiming(items[idx - 1], stop)}
                        />
                        {isSaving && (
                          <span className="ml-8 text-[11px] text-text-muted">
                            Updating…
                          </span>
                        )}
                      </div>
                    )}
                    <EditableStop
                      day={day}
                      stop={stop}
                      index={idx}
                      totalInDay={items.length}
                      days={days}
                      currency={currency}
                      city={city}
                      savedLookup={savedLookup}
                      voteInfo={socialSummary?.votes?.[stop.id] || null}
                      onToggleVote={onToggleVote}
                      disabled={disabled}
                      isHighlighted={highlightedStopId === stop.id}
                      onHighlight={onHighlightStop}
                      onInlineUpdate={onInlineUpdateStop}
                      onOpenEdit={onOpenEditStop}
                      onMoveUp={onMoveUp}
                      onMoveDown={onMoveDown}
                      onMoveToDay={onMoveToDay}
                      onDelete={onDeleteStop}
                      onOpenDetails={onOpenDetails}
                    />
                  </li>
                ))}
              </ol>
            )}
          </SortableContext>

          <div className="mt-3">
            <Button
              type="button"
              variant="secondary"
              size="sm"
              disabled={disabled || items.length >= 15}
              onClick={() => onOpenAddStop?.(day)}
            >
              + Add stop
            </Button>
          </div>
        </div>
      )}
    </Card>
  );
}
