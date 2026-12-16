import { AlertTriangle, Car } from "@/components/icons/Icons";
import { formatDuration } from "@/lib/itinerary";

export default function TravelConnector({ travelMin, tightTiming = false }) {
  const label =
    typeof travelMin === "number" && travelMin > 0
      ? `${formatDuration(travelMin)} travel`
      : typeof travelMin === "number" && travelMin === 0
        ? "0 min travel"
        : "Travel time unknown";

  return (
    <div
      className="flex items-center gap-3 py-1 pl-3.5 text-xs text-text-muted"
      aria-label={label}
    >
      <div
        aria-hidden="true"
        className="h-5 w-0 border-l-2 border-dotted border-border"
      />
      <span className="inline-flex items-center gap-1.5">
        <Car className="h-3.5 w-3.5 shrink-0" />
        <span>{label}</span>
        {tightTiming && (
          <span title="Tight timing" className="inline-flex items-center text-[var(--accent-text)]">
            <AlertTriangle className="h-3.5 w-3.5" />
            <span className="sr-only">Tight timing</span>
          </span>
        )}
      </span>
    </div>
  );
}
