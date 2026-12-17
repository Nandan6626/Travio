"use client";

import Button from "@/components/ui/Button";
import { cn } from "@/lib/cn";

export default function ChoiceChip({
  label,
  description = "",
  selected = false,
  onClick,
}) {
  return (
    <Button
      type="button"
      variant={selected ? "primary" : "secondary"}
      aria-pressed={selected}
      onClick={onClick}
      className={cn(
        "h-auto min-h-[48px] w-full justify-start px-4 py-3 text-left font-normal",
        selected
          ? "border-primary ring-2 ring-primary/25"
          : "border-border bg-surface text-text hover:border-text-muted"
      )}
    >
      <div className="space-y-0.5 text-left">
        <p className="font-heading text-sm font-bold">{label}</p>
        {description && (
          <p
            className={cn(
              "text-xs",
              selected ? "text-white/90" : "text-text-muted"
            )}
          >
            {description}
          </p>
        )}
      </div>
    </Button>
  );
}
