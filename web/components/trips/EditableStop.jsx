"use client";

import { useEffect, useRef, useState } from "react";
import { useSortable } from "@dnd-kit/sortable";
import { CSS } from "@dnd-kit/utilities";
import { GripVertical, Icon } from "@/components/icons/Icons";
import HeartButton from "@/components/saved/HeartButton";
import VoteButton from "@/components/trips/social/VoteButton";
import Badge from "@/components/ui/Badge";
import Button from "@/components/ui/Button";
import { cn } from "@/lib/cn";
import { categoryMeta, formatDuration, formatMoney } from "@/lib/itinerary";
import { dayColor } from "@/lib/map/colors";
import { validateTime } from "@/lib/tripEdit";

const PRESET_DURATIONS = [15, 30, 45, 60, 90, 120, 180];

export default function EditableStop({
  day,
  stop,
  index,
  totalInDay,
  days,
  currency = "INR",
  city = "",
  savedLookup = null,
  voteInfo = null,
  onToggleVote = null,
  disabled = false,
  isHighlighted = false,
  onHighlight,
  onInlineUpdate,
  onOpenEdit,
  onMoveUp,
  onMoveDown,
  onMoveToDay,
  onDelete,
  onOpenDetails,
}) {
  const {
    attributes,
    listeners,
    setNodeRef,
    transform,
    transition,
    isDragging,
  } = useSortable({
    id: stop.id,
    disabled,
    data: { type: "item", dayId: day.id },
  });

  const style = {
    transform: CSS.Transform.toString(transform),
    transition,
  };

  const serverTime = stop.start_time || "";
  const serverDur =
    typeof stop.duration_min === "number" ? String(stop.duration_min) : "";

  const [localTime, setLocalTime] = useState(serverTime);
  const [localDur, setLocalDur] = useState(serverDur);
  const [confirmDelete, setConfirmDelete] = useState(false);

  const debounceRef = useRef(null);
  const detailsBtnRef = useRef(null);

  useEffect(() => {
    const t = setTimeout(() => {
      setLocalTime(serverTime);
      setLocalDur(serverDur);
    }, 0);
    return () => clearTimeout(t);
  }, [serverDur, serverTime]);

  useEffect(() => {
    return () => {
      if (debounceRef.current) clearTimeout(debounceRef.current);
    };
  }, []);

  function schedulePatch(patch) {
    if (debounceRef.current) clearTimeout(debounceRef.current);
    debounceRef.current = setTimeout(() => {
      onInlineUpdate?.(stop.id, patch);
    }, 600);
  }

  function handleTimeChange(nextVal) {
    setLocalTime(nextVal);
    if (nextVal === "" || validateTime(nextVal)) {
      if (nextVal !== serverTime) {
        schedulePatch({ start_time: nextVal });
      }
    }
  }

  function handleDurationChange(nextVal) {
    if (nextVal === "__custom__") {
      onOpenEdit?.(stop);
      return;
    }
    setLocalDur(nextVal);
    if (nextVal !== serverDur) {
      const parsed = nextVal ? Number(nextVal) : null;
      schedulePatch({ duration_min: parsed });
    }
  }

  const pinColor = dayColor(day.day_number);
  const cat = categoryMeta(stop.category);
  const hasPlaceId = Boolean(stop.place_id);
  const hasCustomPreset =
    localDur !== "" && !PRESET_DURATIONS.includes(Number(localDur));

  return (
    <div
      ref={setNodeRef}
      style={style}
      data-stop-id={stop.id}
      onMouseEnter={() => onHighlight?.(stop.id)}
      onMouseLeave={() => onHighlight?.(null)}
      className={cn(
        "rounded-card border border-border bg-bg/80 p-3.5 transition-colors",
        isHighlighted && "border-accent ring-2 ring-accent bg-surface",
        isDragging && "z-20 opacity-65 shadow-lg"
      )}
    >
      <div className="flex items-start gap-2.5">
        <button
          type="button"
          aria-label={`Drag to move ${stop.name}`}
          disabled={disabled}
          {...attributes}
          {...listeners}
          className="mt-0.5 flex h-8 w-7 shrink-0 touch-none cursor-grab items-center justify-center rounded-card text-text-muted transition-colors hover:bg-surface hover:text-text active:cursor-grabbing disabled:cursor-not-allowed disabled:opacity-50"
        >
          <GripVertical className="h-4 w-4" />
        </button>

        <span
          aria-hidden="true"
          className="mt-1 flex h-7 w-7 shrink-0 items-center justify-center rounded-full font-heading text-xs font-bold text-white shadow-xs"
          style={{ backgroundColor: pinColor }}
        >
          {stop.position}
        </span>

        <div className="min-w-0 flex-1 space-y-2">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div className="flex flex-wrap items-center gap-2">
              <label className="sr-only" htmlFor={`time-${stop.id}`}>
                Start time for {stop.name}
              </label>
              <input
                id={`time-${stop.id}`}
                type="time"
                step={900}
                disabled={disabled}
                value={localTime}
                onChange={(e) => handleTimeChange(e.target.value)}
                className="min-h-[34px] rounded-card border border-border bg-surface px-2 py-1 font-heading text-xs font-semibold tabular-nums text-text focus:border-accent focus:outline-none disabled:opacity-60"
              />

              <label className="sr-only" htmlFor={`dur-${stop.id}`}>
                Duration for {stop.name}
              </label>
              <select
                id={`dur-${stop.id}`}
                disabled={disabled}
                value={localDur}
                onChange={(e) => handleDurationChange(e.target.value)}
                className="min-h-[34px] rounded-card border border-border bg-surface px-2 py-1 text-xs font-medium text-text focus:border-accent focus:outline-none disabled:opacity-60"
              >
                <option value="">No duration</option>
                {PRESET_DURATIONS.map((mins) => (
                  <option key={mins} value={String(mins)}>
                    {formatDuration(mins)}
                  </option>
                ))}
                {hasCustomPreset && (
                  <option value={localDur}>
                    {formatDuration(Number(localDur))}
                  </option>
                )}
                <option value="__custom__">Custom…</option>
              </select>
            </div>

            {typeof stop.cost_estimate === "number" && stop.cost_estimate > 0 && (
              <Badge tone="estimated" title="Estimated price per person">
                ~{formatMoney(stop.cost_estimate, currency)}
              </Badge>
            )}
          </div>

          <div className="flex items-start justify-between gap-2">
            <div>
              <h4 className="font-heading text-base font-bold leading-snug text-text">
                {stop.name}
              </h4>
              <p className="mt-0.5 inline-flex items-center gap-1.5 text-xs font-medium text-text-muted">
                <Icon name={cat.icon} className="h-3.5 w-3.5 shrink-0" />
                <span>{cat.label}</span>
              </p>
            </div>
            <div className="-mr-2 -mt-2 flex shrink-0 items-center gap-0.5">
              {onToggleVote && (
                <VoteButton
                  itemId={stop.id}
                  voteInfo={voteInfo}
                  onToggle={onToggleVote}
                />
              )}
              <HeartButton
                item={stop}
                source="trip"
                city={city}
                savedLookup={savedLookup}
              />
            </div>
          </div>

          {stop.notes && (
            <p className="line-clamp-2 text-sm text-text-muted">{stop.notes}</p>
          )}

          <div className="flex flex-wrap items-center gap-1.5 pt-0.5">
            <Button
              type="button"
              variant="secondary"
              size="sm"
              disabled={disabled}
              onClick={() => onOpenEdit?.(stop)}
              className="min-h-[32px] px-2.5 text-xs"
            >
              Edit
            </Button>

            <Button
              type="button"
              variant="ghost"
              size="sm"
              disabled={disabled || index === 0}
              aria-label={`Move ${stop.name} up`}
              onClick={() => onMoveUp?.(day.id, index)}
              className="min-h-[32px] px-2 text-xs"
            >
              Up
            </Button>

            <Button
              type="button"
              variant="ghost"
              size="sm"
              disabled={disabled || index >= totalInDay - 1}
              aria-label={`Move ${stop.name} down`}
              onClick={() => onMoveDown?.(day.id, index)}
              className="min-h-[32px] px-2 text-xs"
            >
              Down
            </Button>

            {Array.isArray(days) && days.length > 1 && (
              <select
                aria-label={`Move ${stop.name} to another day`}
                disabled={disabled}
                value=""
                onChange={(e) => {
                  if (e.target.value) {
                    onMoveToDay?.(stop.id, e.target.value);
                  }
                }}
                className="min-h-[32px] rounded-card border border-border bg-surface px-2 py-1 text-xs font-medium text-text-muted focus:border-accent focus:outline-none disabled:opacity-60"
              >
                <option value="">Move to day…</option>
                {days
                  .filter((d) => d.id !== day.id)
                  .map((otherDay) => (
                    <option key={otherDay.id} value={otherDay.id}>
                      Day {otherDay.day_number}
                    </option>
                  ))}
              </select>
            )}

            {hasPlaceId && (
              <Button
                ref={detailsBtnRef}
                type="button"
                variant="ghost"
                size="sm"
                onClick={() => onOpenDetails?.(stop, detailsBtnRef.current)}
                className="min-h-[32px] px-2.5 text-xs font-semibold text-[var(--success-text)]"
              >
                Details
              </Button>
            )}

            {!confirmDelete ? (
              <Button
                type="button"
                variant="ghost"
                size="sm"
                disabled={disabled}
                onClick={() => setConfirmDelete(true)}
                className="ml-auto min-h-[32px] px-2 text-xs text-[var(--danger-text)] hover:bg-danger/10"
              >
                Delete
              </Button>
            ) : (
              <span className="ml-auto inline-flex items-center gap-1.5 text-xs">
                <span className="font-medium text-[var(--danger-text)]">Delete?</span>
                <Button
                  type="button"
                  variant="danger"
                  size="sm"
                  disabled={disabled}
                  onClick={() => {
                    setConfirmDelete(false);
                    onDelete?.(stop.id);
                  }}
                  className="min-h-[30px] px-2 text-xs"
                >
                  Yes
                </Button>
                <Button
                  type="button"
                  variant="secondary"
                  size="sm"
                  disabled={disabled}
                  onClick={() => setConfirmDelete(false)}
                  className="min-h-[30px] px-2 text-xs"
                >
                  No
                </Button>
              </span>
            )}
          </div>
        </div>
      </div>
    </div>
  );
}
