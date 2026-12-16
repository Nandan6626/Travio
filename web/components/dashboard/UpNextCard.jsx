"use client";

import useSWR from "swr";
import TripCover from "@/components/trips/TripCover";
import TripStatusPill from "@/components/trips/TripStatusPill";
import Button from "@/components/ui/Button";
import Card from "@/components/ui/Card";
import { formatTripDates } from "@/lib/itinerary";

export default function UpNextCard() {
  const { data, error, isLoading } = useSWR("/trips?when=upcoming&limit=1");

  if (isLoading && !data) {
    return (
      <div
        aria-busy="true"
        className="h-44 rounded-card border border-border bg-surface motion-safe:animate-pulse"
      />
    );
  }

  if (error && !data) {
    return (
      <Card className="border-border bg-surface p-5">
        <p className="text-sm text-text-muted">
          Couldn&apos;t check upcoming trips right now.
        </p>
      </Card>
    );
  }

  const nextTrip = Array.isArray(data?.items) ? data.items[0] : null;

  if (!nextTrip) {
    return (
      <Card className="flex flex-wrap items-center justify-between gap-4 border-border bg-surface p-5">
        <div className="space-y-1">
          <p className="font-heading text-xs font-bold uppercase tracking-wide text-text-muted">
            Up next
          </p>
          <p className="font-heading text-base font-bold text-text">
            No trips coming up.
          </p>
          <p className="text-sm text-text-muted">
            Start an AI trip plan or add dates to an existing trip.
          </p>
        </div>
        <Button href="/plan" variant="primary" size="md">
          Plan a trip
        </Button>
      </Card>
    );
  }

  const daysNum = nextTrip.num_days ?? nextTrip.day_count ?? 0;
  const dateText = formatTripDates(nextTrip.start_date, daysNum);

  return (
    <Card className="overflow-hidden border-border bg-surface p-0">
      <div className="grid sm:grid-cols-[220px_minmax(0,1fr)]">
        <TripCover
          destination={nextTrip.destination_name}
          title={nextTrip.title}
          className="sm:aspect-auto sm:h-full sm:border-b-0 sm:border-r"
        />
        <div className="flex flex-col justify-between gap-4 p-5">
          <div className="space-y-2">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <p className="font-heading text-xs font-bold uppercase tracking-wide text-text-muted">
                Up next
              </p>
              <TripStatusPill trip={nextTrip} />
            </div>
            <h2 className="font-heading text-xl font-extrabold tracking-tight text-text">
              {nextTrip.title}
            </h2>
            <p className="text-sm text-text-muted">{dateText}</p>
          </div>

          <div>
            <Button href={`/trips/${nextTrip.id}`} variant="primary" size="sm">
              Open trip
            </Button>
          </div>
        </div>
      </div>
    </Card>
  );
}
