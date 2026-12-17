"use client";

import { Icon } from "@/components/icons/Icons";
import Badge from "@/components/ui/Badge";
import Button from "@/components/ui/Button";
import { cn } from "@/lib/cn";
import { CATEGORIES } from "@/lib/explore";
import { CATEGORY_COLORS } from "@/lib/map/colors";

const CATEGORY_MAP = Object.fromEntries(CATEGORIES.map((c) => [c.id, c]));

export default function SavedPlaceCard({
  item,
  number,
  highlighted = false,
  removing = false,
  onHover,
  onSelect,
  onEdit,
  onAddToTrip,
  onRemove,
}) {
  const cat = CATEGORY_MAP[item.category] || {
    label: item.category || "Sight",
    icon: "compass",
  };
  const pinColor = CATEGORY_COLORS[item.category] || CATEGORY_COLORS.sights;

  return (
    <article
      onMouseEnter={() => onHover?.(item.id)}
      onMouseLeave={() => onHover?.(null)}
      onFocus={() => onHover?.(item.id)}
      onBlur={() => onHover?.(null)}
      className={cn(
        "rounded-card border bg-surface p-4 transition-colors",
        highlighted
          ? "border-accent bg-bg"
          : "border-border hover:border-text-muted"
      )}
    >
      <div className="flex items-start gap-3">
        <button
          type="button"
          onClick={() => onSelect?.(item)}
          aria-label={`Highlight ${item.name} on map`}
          className="mt-0.5 flex h-8 min-w-8 shrink-0 cursor-pointer items-center justify-center rounded-full px-1 font-heading text-xs font-bold text-white shadow-xs focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-accent"
          style={{ backgroundColor: pinColor }}
        >
          {number}
        </button>

        <div className="min-w-0 flex-1 space-y-2">
          <div className="flex flex-wrap items-start justify-between gap-2">
            <div className="min-w-0 flex-1">
              <button
                type="button"
                onClick={() => onSelect?.(item)}
                className="cursor-pointer text-left font-heading text-base font-bold text-text hover:text-accent focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-accent"
              >
                {item.name}
              </button>
              <div className="mt-0.5 flex flex-wrap items-center gap-2 text-xs text-text-muted">
                <span className="inline-flex items-center gap-1 font-medium">
                  <Icon name={cat.icon} className="h-3.5 w-3.5 shrink-0" />
                  <span>{cat.label}</span>
                </span>
                {item.city && <span>· {item.city}</span>}
              </div>
            </div>

            {item.collection && (
              <Badge tone="info" className="shrink-0">
                {item.collection}
              </Badge>
            )}
          </div>

          {item.address && (
            <p className="text-xs leading-relaxed text-text-muted">
              {item.address}
            </p>
          )}

          {item.note && (
            <p className="rounded-card border border-border/70 bg-bg/60 px-3 py-2 text-xs text-text">
              {item.note}
            </p>
          )}

          <div className="flex flex-wrap items-center gap-2 pt-1">
            <Button
              type="button"
              variant="secondary"
              size="sm"
              onClick={() => onAddToTrip?.(item)}
              className="min-h-[34px] px-3 text-xs"
            >
              Add to trip
            </Button>
            <Button
              type="button"
              variant="ghost"
              size="sm"
              onClick={() => onEdit?.(item)}
              className="min-h-[34px] px-3 text-xs"
            >
              Edit
            </Button>
            <Button
              type="button"
              variant="ghost"
              size="sm"
              loading={removing}
              onClick={() => onRemove?.(item)}
              className="ml-auto min-h-[34px] px-2.5 text-xs text-[var(--danger-text)] hover:bg-danger/10"
            >
              Remove
            </Button>
          </div>
        </div>
      </div>
    </article>
  );
}
