"use client";

import { cn } from "@/lib/cn";

export default function CollectionChips({
  collections = [],
  total = 0,
  selected = "",
  onSelect,
}) {
  return (
    <div
      role="group"
      aria-label="Filter by collection"
      className="flex flex-wrap items-center gap-2"
    >
      <button
        type="button"
        onClick={() => onSelect?.("")}
        aria-pressed={!selected}
        className={cn(
          "min-h-[38px] rounded-pill border px-3.5 py-1.5 font-heading text-xs font-semibold transition-colors",
          !selected
            ? "border-accent bg-accent text-white"
            : "border-border bg-surface text-text-muted hover:border-text-muted hover:text-text"
        )}
      >
        All ({total})
      </button>

      {collections.map((col) => {
        const active = selected === col.name;
        return (
          <button
            key={col.name}
            type="button"
            onClick={() => onSelect?.(active ? "" : col.name)}
            aria-pressed={active}
            className={cn(
              "min-h-[38px] rounded-pill border px-3.5 py-1.5 font-heading text-xs font-semibold transition-colors",
              active
                ? "border-accent bg-accent text-white"
                : "border-border bg-surface text-text-muted hover:border-text-muted hover:text-text"
            )}
          >
            {col.name} ({col.count})
          </button>
        );
      })}
    </div>
  );
}
