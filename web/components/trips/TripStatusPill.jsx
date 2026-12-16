import Badge from "@/components/ui/Badge";
import { statusLabel } from "@/lib/trips";

export default function TripStatusPill({ trip, className }) {
  const label = statusLabel(trip);
  if (!label) return null;

  let tone = "neutral";
  if (trip?.status === "ongoing" || trip?.days_until === 0) {
    tone = "verified";
  } else if (trip?.status === "upcoming") {
    tone = "estimated";
  }

  return (
    <Badge tone={tone} className={className}>
      {label}
    </Badge>
  );
}
