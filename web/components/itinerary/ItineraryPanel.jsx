"use client";

import { useEffect, useMemo, useRef } from "react";
import { useSavedPlaces } from "@/components/saved/useSavedPlaces";
import BudgetSection from "@/components/itinerary/BudgetSection";
import DayCard from "@/components/itinerary/DayCard";
import DayChips from "@/components/itinerary/DayChips";
import ItinerarySkeleton from "@/components/itinerary/ItinerarySkeleton";
import NoticeBox from "@/components/itinerary/NoticeBox";
import TripHeader from "@/components/itinerary/TripHeader";
import Card from "@/components/ui/Card";
import Spinner from "@/components/ui/Spinner";
import { cn } from "@/lib/cn";
import { isActiveStatus } from "@/lib/plan";

export default function ItineraryPanel({
  status,
  snapshot,
  snapshotVersion = 0,
  plannedFor = null,
  changeStyleHref = "",
  isUpdating = false,
  banner = null,
  stopChanges = null,
  selectedDay,
  onSelectDay,
  highlightedStopId,
  onHighlightStop,
  onOpenStop,
  tripId = null,
  socialSummary = null,
  onToggleVote = null,
  onOpenDayComments = null,
  variant = "default",
  header = null,
  footer = null,
}) {
  const isPublic = variant === "public";
  const scrollContainerRef = useRef(null);
  const dayCardRefs = useRef(new Map());
  const prevVersionRef = useRef(snapshotVersion);
  const allStops = useMemo(
    () =>
      (Array.isArray(snapshot?.days) ? snapshot.days : []).flatMap((d) =>
        Array.isArray(d?.stops) ? d.stops : []
      ),
    [snapshot]
  );
  const savedLookup = useSavedPlaces(isPublic ? [] : allStops);
  const destinationCity = snapshot?.destination?.name || "";

  useEffect(() => {
    if (
      snapshotVersion > 0 &&
      snapshotVersion !== prevVersionRef.current &&
      scrollContainerRef.current
    ) {
      scrollContainerRef.current.scrollTo({ top: 0 });
    }
    prevVersionRef.current = snapshotVersion;
  }, [snapshotVersion]);

  function handleChipSelect(dayNum) {
    onSelectDay?.(dayNum);
    if (dayNum !== null) {
      requestAnimationFrame(() => {
        const cardEl = dayCardRefs.current.get(dayNum);
        if (cardEl && typeof cardEl.scrollIntoView === "function") {
          const reducedMotion =
            typeof window !== "undefined" &&
            window.matchMedia("(prefers-reduced-motion: reduce)").matches;
          cardEl.scrollIntoView({
            block: "start",
            behavior: reducedMotion ? "auto" : "smooth",
          });
        }
      });
    }
  }

  const active = isActiveStatus(status);
  const hasSnapshot = Boolean(snapshot) && (status === "READY" || active);

  if (!hasSnapshot) {
    if (active) {
      return <ItinerarySkeleton />;
    }
    return (
      <div className="mx-auto max-w-2xl p-4 md:p-6">
        <Card className="space-y-1.5 border-border bg-surface p-5">
          <p className="font-heading text-base font-bold text-text">
            Your plan will appear here.
          </p>
          <p className="text-sm text-text-muted">
            Once Travio has the details it needs, your day-by-day schedule,
            weather, and budget estimate show up here.
          </p>
        </Card>
      </div>
    );
  }

  const currency = snapshot.currency || "INR";
  const days = Array.isArray(snapshot.days) ? snapshot.days : [];
  const warnings = Array.isArray(snapshot.warnings) ? snapshot.warnings : [];
  const assumptions = Array.isArray(snapshot.assumptions)
    ? snapshot.assumptions
    : [];

  return (
    <div
      ref={scrollContainerRef}
      data-print="plan"
      className="relative h-full overflow-y-auto p-4 md:p-6"
    >
      {isUpdating && (
        <div
          data-print="hide"
          role="status"
          aria-live="polite"
          className="sticky top-2 z-20 mx-auto mb-3 flex w-fit items-center gap-2 rounded-pill border border-accent/50 bg-surface px-3.5 py-1.5 text-xs font-semibold text-text shadow-md"
        >
          <Spinner size="sm" label="Updating your plan" />
          <span>Updating your plan…</span>
        </div>
      )}

      <div
        className={cn(
          "mx-auto max-w-2xl space-y-5 transition-opacity",
          isUpdating && "pointer-events-none opacity-60"
        )}
      >
        {banner}

        {header || (
          <TripHeader
            snapshot={snapshot}
            plannedFor={plannedFor}
            changeStyleHref={changeStyleHref}
            variant={variant}
          />
        )}

        <DayChips
          days={days}
          selectedDay={selectedDay}
          onSelectDay={handleChipSelect}
        />

        <NoticeBox title="Warnings" items={warnings} tone="warning" />

        <div className="space-y-4">
          {days.map((dayItem) => {
            const isCollapsed =
              selectedDay !== null && selectedDay !== dayItem.day;
            return (
              <DayCard
                key={dayItem.day}
                day={dayItem}
                currency={currency}
                city={destinationCity}
                savedLookup={savedLookup}
                tripId={tripId}
                socialSummary={socialSummary}
                onToggleVote={onToggleVote}
                onOpenDayComments={onOpenDayComments}
                variant={variant}
                collapsed={isCollapsed}
                onExpandDay={() => handleChipSelect(null)}
                highlightedStopId={highlightedStopId}
                stopChanges={stopChanges}
                onHighlightStop={onHighlightStop}
                onOpenStop={onOpenStop}
                cardRef={(node) => {
                  if (node) {
                    dayCardRefs.current.set(dayItem.day, node);
                  } else {
                    dayCardRefs.current.delete(dayItem.day);
                  }
                }}
              />
            );
          })}
        </div>

        <BudgetSection budget={snapshot.budget} currency={currency} />

        <NoticeBox
          title="What we assumed"
          items={assumptions}
          tone="info"
        />

        {footer}
      </div>
    </div>
  );
}
