"use client";

import { MapPin } from "@/components/icons/Icons";
import Button from "@/components/ui/Button";
import Card from "@/components/ui/Card";
import { cn } from "@/lib/cn";
import { dayColor } from "@/lib/map/colors";
import { cleanStops } from "@/lib/map/geo";

const MESSAGES = {
  "no-key": {
    title: "Map not set up yet",
    body: "Add NEXT_PUBLIC_GEOAPIFY_MAP_KEY to web/.env.local and restart npm run dev.",
  },
  "load-failed": {
    title: "The map couldn't load",
    body: "Check your internet or the map key, then try again.",
  },
  "no-webgl": {
    title: "Your browser can't show maps",
    body: "Try another browser. Here are the stops as a list.",
  },
};

export default function MapFallback({
  reason = "no-key",
  stops = [],
  onRetry,
  height = 480,
  className,
}) {
  const copy = MESSAGES[reason] || MESSAGES["no-key"];
  const orderedStops = cleanStops(stops);

  const grouped = [];
  const byDay = new Map();
  for (const stop of orderedStops) {
    const day = Number(stop.day) || 1;
    if (!byDay.has(day)) {
      const list = [];
      byDay.set(day, list);
      grouped.push({ day, items: list });
    }
    byDay.get(day).push(stop);
  }

  const heightStyle = {
    minHeight: typeof height === "number" ? `${height}px` : height,
  };

  return (
    <Card
      className={cn("flex flex-col justify-between gap-5 overflow-y-auto", className)}
      style={heightStyle}
    >
      <div className="space-y-3">
        <div className="flex items-start gap-3">
          <span className="flex h-10 w-10 shrink-0 items-center justify-center rounded-card border border-border bg-bg text-text">
            <MapPin className="h-5 w-5" />
          </span>
          <div className="space-y-1">
            <h3 className="font-heading text-lg font-bold text-text">
              {copy.title}
            </h3>
            <p className="text-sm text-text-muted">{copy.body}</p>
          </div>
        </div>

        {reason === "load-failed" && onRetry && (
          <Button variant="secondary" size="md" onClick={onRetry}>
            Try again
          </Button>
        )}
      </div>

      {grouped.length > 0 && (
        <div className="space-y-4 border-t border-border pt-4">
          {grouped.map(({ day, items }) => (
            <div key={day} className="space-y-2">
              <div className="flex items-center gap-2">
                <span
                  aria-hidden="true"
                  className="h-2.5 w-2.5 rounded-full"
                  style={{ backgroundColor: dayColor(day) }}
                />
                <p className="font-heading text-sm font-bold text-text">
                  Day {day}
                </p>
              </div>
              <ol className="space-y-1 pl-4 text-sm text-text-muted">
                {items.map((stop) => (
                  <li key={stop.id}>
                    <span className="font-medium text-text">{stop.order}.</span>{" "}
                    {stop.name}
                  </li>
                ))}
              </ol>
            </div>
          ))}
        </div>
      )}
    </Card>
  );
}
