"use client";

import { cn } from "@/lib/cn";
import { dayColor } from "@/lib/map/colors";
import { markerLabel } from "@/lib/map/geo";

export default function StopMarker({
  stop,
  highlighted = false,
  onClick,
  onHover,
}) {
  const color = stop.color ?? dayColor(stop.day);
  const displayLabel = stop.label ?? stop.order;

  return (
    <button
      type="button"
      aria-label={markerLabel(stop)}
      title={stop.name}
      onClick={() => onClick?.(stop)}
      onMouseEnter={() => onHover?.(stop.id)}
      onMouseLeave={() => onHover?.(null)}
      onFocus={() => onHover?.(stop.id)}
      onBlur={() => onHover?.(null)}
      className={cn(
        "relative flex cursor-pointer flex-col items-center focus:outline-none motion-safe:transition-transform",
        highlighted ? "z-20 scale-125" : "z-10 hover:scale-110"
      )}
    >
      <span
        className={cn(
          "flex h-8 min-w-8 items-center justify-center rounded-full border-2 border-white px-1 font-heading text-xs font-bold text-white shadow-md",
          highlighted && "ring-2 ring-accent ring-offset-2"
        )}
        style={{ backgroundColor: color }}
      >
        {displayLabel}
      </span>
      <span
        aria-hidden="true"
        className="-mt-0.5 h-0 w-0 border-x-[6px] border-x-transparent border-t-[7px]"
        style={{ borderTopColor: color }}
      />
    </button>
  );
}
