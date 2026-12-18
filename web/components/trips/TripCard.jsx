"use client";

import Link from "next/link";
import TripCover from "@/components/trips/TripCover";
import TripStatusPill from "@/components/trips/TripStatusPill";
import Badge from "@/components/ui/Badge";
import Card from "@/components/ui/Card";
import { formatTripDates } from "@/lib/itinerary";
import { formatRole, peopleLabel } from "@/lib/trips";

export default function TripCard({ trip }) {
  const daysNum = trip.num_days ?? trip.day_count ?? 0;
  const dateText = formatTripDates(trip.start_date, daysNum);
  const isNotOwner = trip.my_role && trip.my_role !== "OWNER";

  const metaParts = [
    daysNum > 0 ? `${daysNum} ${daysNum === 1 ? "day" : "days"}` : "0 days",
    `${trip.stop_count} ${trip.stop_count === 1 ? "stop" : "stops"}`,
    peopleLabel(trip.member_count),
  ];

  return (
    <Link href={`/trips/${trip.id}`} className="group block h-full">
      <Card className="flex h-full flex-col overflow-hidden border-border bg-surface p-0 transition-colors group-hover:border-text-muted/60 group-hover:bg-bg/70">
        <TripCover destination={trip.destination_name} title={trip.title} />

        <div className="flex flex-1 flex-col justify-between gap-3 p-4">
          <div className="space-y-2">
            <div className="flex flex-wrap items-start justify-between gap-2">
              <h2 className="font-heading text-base font-extrabold leading-snug text-text">
                {trip.title}
              </h2>
              <TripStatusPill trip={trip} className="shrink-0" />
            </div>

            <p className="text-sm text-text-muted">{dateText}</p>
          </div>

          <div className="flex flex-wrap items-center justify-between gap-2 border-t border-border/70 pt-2.5 text-xs text-text-muted">
            <div className="min-w-0 space-y-0.5">
              <p className="truncate">{metaParts.join(" · ")}</p>
              {isNotOwner && trip.owner_name && (
                <p className="truncate">Shared by {trip.owner_name}</p>
              )}
            </div>
            {isNotOwner && <Badge tone="info">{formatRole(trip.my_role)}</Badge>}
          </div>
        </div>
      </Card>
    </Link>
  );
}
