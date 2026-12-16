"use client";

import Badge from "@/components/ui/Badge";
import { cn } from "@/lib/cn";
import { CATEGORIES, formatAddress } from "@/lib/explore";
import { CATEGORY_COLORS } from "@/lib/map/colors";

const CATEGORY_LABELS = Object.fromEntries(CATEGORIES.map((c) => [c.id, c.label]));

export default function PlaceCard({
  place,
  number,
  highlighted = false,
  onSelect,
  onHover,
}) {
  const color = CATEGORY_COLORS[place.category] || CATEGORY_COLORS.food;
  const address = formatAddress(place);
  const categoryLabel = CATEGORY_LABELS[place.category] || place.category;

  return (
    <button
      type="button"
      onClick={() => onSelect?.(place)}
      onMouseEnter={() => onHover?.(place.id)}
      onMouseLeave={() => onHover?.(null)}
      onFocus={() => onHover?.(place.id)}
      onBlur={() => onHover?.(null)}
      className={cn(
        "flex min-h-[64px] w-full cursor-pointer items-center gap-3 rounded-card border bg-surface px-4 py-3 text-left transition-colors",
        highlighted
          ? "border-accent bg-bg"
          : "border-border hover:border-text-muted"
      )}
    >
      <span
        aria-hidden="true"
        className="flex h-8 min-w-8 shrink-0 items-center justify-center rounded-full px-1 font-heading text-xs font-bold text-white"
        style={{ backgroundColor: color }}
      >
        {number}
      </span>

      <div className="min-w-0 flex-1 space-y-0.5">
        <p className="truncate font-heading text-sm font-bold text-text">
          {place.name}
        </p>
        {address && (
          <p className="truncate text-xs text-text-muted">{address}</p>
        )}
      </div>

      <Badge tone="neutral" className="shrink-0">
        {categoryLabel}
      </Badge>
    </button>
  );
}
