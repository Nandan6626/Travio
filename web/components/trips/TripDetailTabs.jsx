"use client";

import { useRef } from "react";
import { cn } from "@/lib/cn";

export const TRIP_DETAIL_TABS = [
  { id: "plan", label: "Plan" },
  { id: "map", label: "Map" },
  { id: "travel", label: "Flights & stays" },
  { id: "budget", label: "Budget" },
  { id: "people", label: "People" },
  { id: "details", label: "Details" },
];

export default function TripDetailTabs({ activeTab = "plan", onSelectTab }) {
  const tabRefs = useRef(new Map());

  function handleKeyDown(event, index) {
    if (event.key === "ArrowRight") {
      event.preventDefault();
      const next = TRIP_DETAIL_TABS[(index + 1) % TRIP_DETAIL_TABS.length];
      tabRefs.current.get(next.id)?.focus();
      onSelectTab?.(next.id);
    } else if (event.key === "ArrowLeft") {
      event.preventDefault();
      const prev =
        TRIP_DETAIL_TABS[
          (index - 1 + TRIP_DETAIL_TABS.length) % TRIP_DETAIL_TABS.length
        ];
      tabRefs.current.get(prev.id)?.focus();
      onSelectTab?.(prev.id);
    }
  }

  return (
    <div
      data-print="hide"
      role="tablist"
      aria-label="Trip sections"
      className="flex gap-1 overflow-x-auto whitespace-nowrap border-b border-border bg-surface px-4 md:px-6"
    >
      {TRIP_DETAIL_TABS.map((tab, index) => {
        const selected = activeTab === tab.id;
        return (
          <button
            key={tab.id}
            ref={(el) => {
              if (el) tabRefs.current.set(tab.id, el);
              else tabRefs.current.delete(tab.id);
            }}
            type="button"
            role="tab"
            aria-selected={selected}
            tabIndex={selected ? 0 : -1}
            onClick={() => onSelectTab?.(tab.id)}
            onKeyDown={(e) => handleKeyDown(e, index)}
            className={cn(
              "inline-flex min-h-[44px] cursor-pointer items-center px-3.5 font-heading text-sm font-semibold transition-colors",
              selected
                ? "border-b-2 border-accent text-text"
                : "text-text-muted hover:text-text"
            )}
          >
            {tab.label}
          </button>
        );
      })}
    </div>
  );
}
