"use client";

import { useMemo } from "react";
import PlaceCard from "@/components/explore/PlaceCard";
import { useSavedPlaces } from "@/components/saved/useSavedPlaces";
import Button from "@/components/ui/Button";
import Card from "@/components/ui/Card";
import { CATEGORIES } from "@/lib/explore";
import { normalizeExplorePlaceForKey } from "@/lib/saved";

const CATEGORY_LABELS = Object.fromEntries(CATEGORIES.map((c) => [c.id, c.label]));

export default function ResultsList({
  results = [],
  cityName = "",
  category = "food",
  loading = false,
  loadingMore = false,
  hasMore = false,
  highlightedStopId = null,
  itemRefs,
  onSelectPlace,
  onHoverPlace,
  onLoadMore,
}) {
  const normalizedForLookup = useMemo(
    () => (results || []).map(normalizeExplorePlaceForKey),
    [results]
  );
  const savedLookup = useSavedPlaces(normalizedForLookup);

  if (loading && results.length === 0) {
    return (
      <div aria-busy="true" className="space-y-2.5">
        {Array.from({ length: 6 }).map((_, idx) => (
          <div
            key={idx}
            className="h-[68px] rounded-card border border-border bg-surface motion-safe:animate-pulse"
          />
        ))}
      </div>
    );
  }

  if (results.length === 0) {
    const label = (CATEGORY_LABELS[category] || category).toLowerCase();
    return (
      <Card className="space-y-2">
        <p className="font-heading text-base font-bold text-text">
          No {label} places found in {cityName} yet. Try another category.
        </p>
        <p className="text-sm text-text-muted">
          Place data comes from OpenStreetMap, so small towns may have fewer
          listed spots.
        </p>
      </Card>
    );
  }

  return (
    <div className="space-y-4">
      <ol className="space-y-2.5">
        {results.map((place, index) => (
          <li
            key={place.id}
            ref={(node) => {
              if (!itemRefs?.current) return;
              if (node) {
                itemRefs.current.set(place.id, node);
              } else {
                itemRefs.current.delete(place.id);
              }
            }}
          >
            <PlaceCard
              place={place}
              number={index + 1}
              city={cityName}
              savedLookup={savedLookup}
              highlighted={highlightedStopId === place.id}
              onSelect={onSelectPlace}
              onHover={onHoverPlace}
            />
          </li>
        ))}
      </ol>

      {hasMore && (
        <Button
          variant="secondary"
          size="md"
          loading={loadingMore}
          onClick={onLoadMore}
          className="w-full"
        >
          Load more
        </Button>
      )}
    </div>
  );
}
