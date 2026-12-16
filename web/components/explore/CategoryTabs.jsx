"use client";

import { useRef } from "react";
import { Icon } from "@/components/icons/Icons";
import { cn } from "@/lib/cn";
import { CATEGORIES } from "@/lib/explore";

export default function CategoryTabs({ value = "food", onChange }) {
  const tabRefs = useRef([]);

  function handleKeyDown(event, index) {
    let nextIndex = null;
    if (event.key === "ArrowRight") {
      nextIndex = (index + 1) % CATEGORIES.length;
    } else if (event.key === "ArrowLeft") {
      nextIndex = (index - 1 + CATEGORIES.length) % CATEGORIES.length;
    } else if (event.key === "Home") {
      nextIndex = 0;
    } else if (event.key === "End") {
      nextIndex = CATEGORIES.length - 1;
    }

    if (nextIndex !== null) {
      event.preventDefault();
      const target = CATEGORIES[nextIndex];
      tabRefs.current[nextIndex]?.focus();
      onChange?.(target.id);
    }
  }

  return (
    <div
      role="tablist"
      aria-label="Place categories"
      className="flex max-w-full gap-2 overflow-x-auto pb-1"
    >
      {CATEGORIES.map((category, index) => {
        const selected = value === category.id;
        return (
          <button
            key={category.id}
            ref={(el) => {
              tabRefs.current[index] = el;
            }}
            type="button"
            role="tab"
            aria-selected={selected}
            tabIndex={selected ? 0 : -1}
            onClick={() => onChange?.(category.id)}
            onKeyDown={(e) => handleKeyDown(e, index)}
            className={cn(
              "inline-flex min-h-[44px] shrink-0 cursor-pointer items-center gap-2 rounded-pill border px-3.5 py-2 font-heading text-sm font-medium transition-colors",
              selected
                ? "border-primary bg-primary text-primary-text"
                : "border-border bg-surface text-text-muted hover:border-text-muted hover:text-text"
            )}
          >
            <Icon name={category.icon} className="h-4 w-4" />
            <span>{category.label}</span>
          </button>
        );
      })}
    </div>
  );
}
