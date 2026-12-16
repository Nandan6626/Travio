"use client";

import Link from "next/link";
import Badge from "@/components/ui/Badge";
import Card from "@/components/ui/Card";
import { formatRelativeTime } from "@/lib/plan";
import { formatRole, tripSummaryLine } from "@/lib/trips";

export default function TripCard({ trip, nowMs }) {
  const summary = tripSummaryLine(trip);
  const rel =
    nowMs !== null && trip.updated_at
      ? formatRelativeTime(trip.updated_at, nowMs)
      : "";
  const isNotOwner = trip.my_role && trip.my_role !== "OWNER";

  return (
    <Link href={`/trips/${trip.id}`} className="block group">
      <Card className="space-y-2 border-border bg-surface p-5 transition-colors group-hover:border-text-muted/60 group-hover:bg-bg/70">
        <div className="flex flex-wrap items-start justify-between gap-2">
          <h2 className="font-heading text-lg font-extrabold tracking-tight text-text">
            {trip.title}
          </h2>
          {isNotOwner && <Badge tone="info">{formatRole(trip.my_role)}</Badge>}
        </div>

        {summary && <p className="text-sm text-text-muted">{summary}</p>}

        <div className="flex flex-wrap items-center justify-between gap-2 pt-1 text-xs text-text-muted">
          <span>
            {trip.day_count} {trip.day_count === 1 ? "day" : "days"} ·{" "}
            {trip.stop_count} {trip.stop_count === 1 ? "stop" : "stops"}
          </span>
          {rel && <span>Updated {rel}</span>}
        </div>
      </Card>
    </Link>
  );
}
