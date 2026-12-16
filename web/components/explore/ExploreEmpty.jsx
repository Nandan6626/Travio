"use client";

import { Compass } from "@/components/icons/Icons";
import Card from "@/components/ui/Card";
import { POPULAR_CITIES } from "@/lib/explore";

export default function ExploreEmpty({ onSelectCity }) {
  return (
    <Card className="space-y-4">
      <div className="flex items-start gap-3">
        <span className="flex h-10 w-10 shrink-0 items-center justify-center rounded-card border border-border bg-bg text-text">
          <Compass className="h-5 w-5" />
        </span>
        <div className="space-y-1">
          <h2 className="font-heading text-lg font-bold text-text">
            Pick a city to start exploring
          </h2>
          <p className="text-sm text-text-muted">
            Search any destination above or choose a popular Indian city below.
          </p>
        </div>
      </div>

      <div className="flex flex-wrap gap-2">
        {POPULAR_CITIES.map((city) => (
          <button
            key={city}
            type="button"
            onClick={() => onSelectCity?.(city)}
            className="min-h-[40px] cursor-pointer rounded-pill border border-border bg-bg px-3.5 py-1.5 font-heading text-sm font-medium text-text transition-colors hover:border-text-muted"
          >
            {city}
          </button>
        ))}
      </div>
    </Card>
  );
}
