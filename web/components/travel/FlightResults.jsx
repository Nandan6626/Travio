"use client";

import ErrorState from "@/components/feedback/ErrorState";
import FlightOfferCard from "@/components/travel/FlightOfferCard";
import Card from "@/components/ui/Card";
import Spinner from "@/components/ui/Spinner";

export default function FlightResults({
  offers = [],
  hasSearched = false,
  searching = false,
  searchError = "",
  canEdit = false,
  savedOfferIds,
  savingOfferId = "",
  nowMs = null,
  onSaveOffer,
}) {
  if (searching) {
    return (
      <Card className="flex items-center gap-3 p-5">
        <Spinner size="sm" label="Searching flight offers" />
        <p className="text-sm text-text-muted">
          Searching test-mode flight offers…
        </p>
      </Card>
    );
  }

  if (searchError) {
    return <ErrorState title="Could not search flights" message={searchError} />;
  }

  if (!hasSearched) {
    return null;
  }

  if (offers.length === 0) {
    return (
      <Card className="p-5 text-center">
        <p className="font-heading text-sm font-bold text-text">
          No flight offers matched that route and date
        </p>
        <p className="mt-1 text-xs text-text-muted">
          Try a nearby hub airport (such as DEL, BOM, BLR, HYD, MAA, or CCU) or another date.
        </p>
      </Card>
    );
  }

  return (
    <div className="space-y-3">
      <div className="flex items-center justify-between gap-2">
        <h3 className="font-heading text-sm font-bold text-text">
          Flight results ({offers.length})
        </h3>
        <span className="text-xs text-text-muted">Cheapest first</span>
      </div>
      <div className="space-y-3">
        {offers.map((offer) => (
          <FlightOfferCard
            key={offer.offer_id}
            offer={offer}
            canEdit={canEdit}
            alreadySaved={Boolean(savedOfferIds?.has(offer.offer_id))}
            saving={savingOfferId === offer.offer_id}
            nowMs={nowMs}
            onSave={onSaveOffer}
          />
        ))}
      </div>
    </div>
  );
}
