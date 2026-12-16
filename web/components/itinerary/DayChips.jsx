"use client";

import { cn } from "@/lib/cn";
import { dayColor } from "@/lib/map/colors";

export default function DayChips({ days, selectedDay, onSelectDay }) {
  if (!Array.isArray(days) || days.length === 0) return null;

  return (
    <div
      data-print="hide"
      aria-label="Filter by day"
      className="sticky top-0 z-10 -mx-4 border-b border-border bg-bg/95 px-4 py-2.5 backdrop-blur md:-mx-6 md:px-6"
    >
      <div className="flex gap-2 overflow-x-auto pb-0.5">
        <button
          type="button"
          aria-pressed={selectedDay === null}
          onClick={() => onSelectDay?.(null)}
          className={cn(
            "inline-flex min-h-[38px] shrink-0 cursor-pointer items-center rounded-pill border px-3.5 py-1.5 font-heading text-xs font-semibold transition-colors",
            selectedDay === null
              ? "border-primary bg-primary text-primary-text"
              : "border-border bg-surface text-text-muted hover:border-text-muted hover:text-text"
          )}
        >
          All days
        </button>

        {days.map((dayItem) => {
          const isSelected = selectedDay === dayItem.day;
          const color = dayColor(dayItem.day);

          return (
            <button
              key={dayItem.day}
              type="button"
              aria-pressed={isSelected}
              onClick={() => onSelectDay?.(dayItem.day)}
              className={cn(
                "inline-flex min-h-[38px] shrink-0 cursor-pointer items-center gap-2 rounded-pill border px-3.5 py-1.5 font-heading text-xs font-semibold transition-colors",
                isSelected
                  ? "border-primary bg-primary text-primary-text"
                  : "border-border bg-surface text-text-muted hover:border-text-muted hover:text-text"
              )}
            >
              <span
                aria-hidden="true"
                className="h-2.5 w-2.5 rounded-full"
                style={{ backgroundColor: color }}
              />
              <span>Day {dayItem.day}</span>
            </button>
          );
        })}
      </div>
    </div>
  );
}
