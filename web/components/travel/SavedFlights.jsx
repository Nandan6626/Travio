"use client";

import SavedFlightCard from "@/components/travel/SavedFlightCard";
import Card from "@/components/ui/Card";

export default function SavedFlights({
  flights = [],
  canEdit = false,
  refreshingId = "",
  removingId = "",
  nowMs = null,
  onRefresh,
  onRemove,
}) {
  return (
    <section aria-label="Saved flights" className="space-y-3">
      <div className="flex items-center justify-between gap-2">
        <h2 className="font-heading text-base font-bold text-text">
          Saved flights ({flights.length})
        </h2>
      </div>

      {flights.length === 0 ? (
        <Card className="p-4 text-sm text-text-muted">
          No flights saved to this trip yet. Search above to compare and save
          test-mode offers.
        </Card>
      ) : (
        <div className="space-y-3">
          {flights.map((flight) => (
            <SavedFlightCard
              key={flight.id}
              flight={flight}
              canEdit={canEdit}
              refreshing={refreshingId === flight.id}
              removing={removingId === flight.id}
              nowMs={nowMs}
              onRefresh={onRefresh}
              onRemove={onRemove}
            />
          ))}
        </div>
      )}
    </section>
  );
}
