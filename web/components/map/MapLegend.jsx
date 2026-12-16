"use client";

import { useState } from "react";
import { ChevronDown } from "@/components/icons/Icons";
import { cn } from "@/lib/cn";
import { formatDistance, formatDuration } from "@/lib/itinerary";
import { dayColor } from "@/lib/map/colors";

export default function MapLegend({ days, selectedDay = null, onSelectDay }) {
  const [openMobile, setOpenMobile] = useState(false);

  if (!Array.isArray(days) || days.length === 0) return null;

  return (
    <div className="pointer-events-auto absolute bottom-10 left-3 z-20 max-w-[calc(100%-1.5rem)]">
      <button
        type="button"
        aria-expanded={openMobile}
        onClick={() => setOpenMobile((prev) => !prev)}
        className="inline-flex min-h-[38px] cursor-pointer items-center gap-1.5 rounded-card border border-border bg-surface/95 px-3 py-1.5 font-heading text-xs font-semibold text-text shadow-md backdrop-blur md:hidden"
      >
        <span>Days ({days.length})</span>
        <ChevronDown
          className={cn(
            "h-3.5 w-3.5 transition-transform",
            openMobile && "rotate-180"
          )}
        />
      </button>

      <div
        aria-label="Day routes legend"
        className={cn(
          "mt-1.5 rounded-card border border-border bg-surface/95 p-1.5 shadow-md backdrop-blur md:mt-0 md:block",
          openMobile ? "block" : "hidden"
        )}
      >
        <div className="flex max-h-48 flex-col gap-0.5 overflow-y-auto">
          <button
            type="button"
            aria-pressed={selectedDay === null}
            onClick={() => {
              onSelectDay?.(null);
              setOpenMobile(false);
            }}
            className={cn(
              "flex min-h-[32px] cursor-pointer items-center justify-between gap-3 rounded-card px-2.5 py-1 text-left font-heading text-xs font-semibold transition-colors",
              selectedDay === null
                ? "bg-primary text-primary-text"
                : "text-text hover:bg-bg"
            )}
          >
            <span>Show all</span>
          </button>

          {days.map((dayItem) => {
            const dayNum = Number(dayItem.day) || 1;
            const isSelected = selectedDay === dayNum;
            const color = dayColor(dayNum);
            const route = dayItem.route;

            let meta = "approx.";
            if (route?.source === "osrm") {
              const dist = formatDistance(route.distance_km);
              const dur = formatDuration(route.duration_min);
              meta = [dist, dur ? `${dur} drive` : null]
                .filter(Boolean)
                .join(" · ") || "by road";
            } else if (route?.distance_km != null) {
              meta = `approx. ${formatDistance(route.distance_km)}`;
            }

            return (
              <button
                key={dayNum}
                type="button"
                aria-pressed={isSelected}
                onClick={() => {
                  onSelectDay?.(dayNum);
                  setOpenMobile(false);
                }}
                className={cn(
                  "flex min-h-[32px] cursor-pointer items-center gap-2 rounded-card px-2.5 py-1 text-left text-xs transition-colors",
                  isSelected
                    ? "bg-primary font-semibold text-primary-text"
                    : "text-text hover:bg-bg"
                )}
              >
                <span
                  aria-hidden="true"
                  className="h-2.5 w-2.5 shrink-0 rounded-full"
                  style={{ backgroundColor: color }}
                />
                <span className="truncate whitespace-nowrap">
                  Day {dayNum} · {meta}
                </span>
              </button>
            );
          })}
        </div>
      </div>
    </div>
  );
}
