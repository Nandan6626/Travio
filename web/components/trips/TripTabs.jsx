"use client";

import { useRef } from "react";
import { cn } from "@/lib/cn";
import { TRIP_TABS } from "@/lib/trips";

export default function TripTabs({ activeTab, counts, onSelectTab }) {
  const tabRefs = useRef(new Map());

  function handleKeyDown(event, index) {
    if (event.key === "ArrowRight") {
      event.preventDefault();
      const next = TRIP_TABS[(index + 1) % TRIP_TABS.length];
      tabRefs.current.get(next.key)?.focus();
      onSelectTab?.(next.key);
    } else if (event.key === "ArrowLeft") {
      event.preventDefault();
      const prev = TRIP_TABS[(index - 1 + TRIP_TABS.length) % TRIP_TABS.length];
      tabRefs.current.get(prev.key)?.focus();
      onSelectTab?.(prev.key);
    }
  }

  return (
    <div
      role="tablist"
      aria-label="Trip schedule tabs"
      className="flex gap-1.5 overflow-x-auto border-b border-border pb-2"
    >
      {TRIP_TABS.map((tab, index) => {
        const selected = activeTab === tab.key;
        const count =
          counts && typeof counts[tab.key] === "number" ? counts[tab.key] : null;
        return (
          <button
            key={tab.key}
            ref={(el) => {
              if (el) tabRefs.current.set(tab.key, el);
              else tabRefs.current.delete(tab.key);
            }}
            type="button"
            role="tab"
            aria-selected={selected}
            tabIndex={selected ? 0 : -1}
            onClick={() => onSelectTab?.(tab.key)}
            onKeyDown={(e) => handleKeyDown(e, index)}
            className={cn(
              "inline-flex min-h-[40px] shrink-0 cursor-pointer items-center gap-2 rounded-pill border px-4 py-1.5 font-heading text-sm font-semibold transition-colors",
              selected
                ? "border-primary bg-primary text-primary-text"
                : "border-border bg-surface text-text hover:border-text-muted/60 hover:bg-bg"
            )}
          >
            <span>{tab.label}</span>
            {count !== null && (
              <span
                className={cn(
                  "rounded-pill px-1.5 py-0.5 text-xs font-bold tabular-nums",
                  selected
                    ? "bg-white/20 text-primary-text"
                    : "bg-bg text-text-muted"
                )}
              >
                {count}
              </span>
            )}
          </button>
        );
      })}
    </div>
  );
}
