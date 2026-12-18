"use client";

import { useMemo, useState } from "react";
import ItineraryPanel from "@/components/itinerary/ItineraryPanel";
import PlanMapPane from "@/components/plan/PlanMapPane";
import usePlanLinking from "@/components/plan/usePlanLinking";
import SharedTripHeader from "@/components/share/SharedTripHeader";
import SharePageFooter from "@/components/share/SharePageFooter";
import { cn } from "@/lib/cn";
import { publicToSnapshot, sharePlanHref } from "@/lib/share";

export default function SharedTripView({ publicTrip }) {
  const [mobileTab, setMobileTab] = useState("plan");
  const snapshot = useMemo(() => publicToSnapshot(publicTrip), [publicTrip]);
  const planHref = useMemo(() => sharePlanHref(publicTrip), [publicTrip]);

  const {
    selectedDay,
    highlightedStopId,
    fitBump,
    handleSelectDay,
    handleHighlightStop,
  } = usePlanLinking(1);

  return (
    <div className="flex min-h-screen flex-col bg-bg text-text lg:h-screen lg:overflow-hidden">
      <SharedTripHeader planHref={planHref} />

      <div
        data-print="hide"
        role="tablist"
        aria-label="Shared trip views"
        className="flex border-b border-border bg-surface px-4 lg:hidden"
      >
        {[
          { id: "plan", label: "Itinerary" },
          { id: "map", label: "Map" },
        ].map((tab) => {
          const active = mobileTab === tab.id;
          return (
            <button
              key={tab.id}
              type="button"
              role="tab"
              aria-selected={active}
              onClick={() => setMobileTab(tab.id)}
              className={cn(
                "min-h-[44px] flex-1 border-b-2 font-heading text-sm font-semibold transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent",
                active
                  ? "border-primary text-primary"
                  : "border-transparent text-text-muted hover:text-text"
              )}
            >
              {tab.label}
            </button>
          );
        })}
      </div>

      <main className="flex min-h-0 flex-1 flex-col lg:flex-row">
        <section
          aria-label="Shared itinerary"
          className={cn(
            "min-h-0 flex-1 lg:w-[55%] lg:flex-none lg:border-r lg:border-border",
            mobileTab === "plan" ? "block" : "hidden lg:block"
          )}
        >
          <ItineraryPanel
            status="READY"
            snapshot={snapshot}
            variant="public"
            selectedDay={selectedDay}
            onSelectDay={handleSelectDay}
            highlightedStopId={highlightedStopId}
            onHighlightStop={handleHighlightStop}
            footer={<SharePageFooter planHref={planHref} />}
          />
        </section>

        <section
          data-print="hide"
          aria-label="Shared trip map"
          className={cn(
            "h-[60vh] min-h-[340px] lg:h-full lg:w-[45%] lg:flex-none",
            mobileTab === "map" ? "block" : "hidden lg:block"
          )}
        >
          <PlanMapPane
            snapshot={snapshot}
            selectedDay={selectedDay}
            onSelectDay={handleSelectDay}
            fitBump={fitBump}
            highlightedStopId={highlightedStopId}
            onStopClick={(stopId) => handleHighlightStop(stopId)}
            onStopHover={(stopId) => handleHighlightStop(stopId)}
          />
        </section>
      </main>
    </div>
  );
}
