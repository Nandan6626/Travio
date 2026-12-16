"use client";

import { useMemo } from "react";
import MapLegend from "@/components/map/MapLegend";
import MapPanelLazy from "@/components/map/MapPanelLazy";
import { snapshotToRoutes, snapshotToStops } from "@/lib/plan";

export default function PlanMapPane({
  snapshot,
  snapshotVersion = 0,
  selectedDay = null,
  onSelectDay,
  fitBump = 0,
  highlightedStopId,
  onStopClick,
  onStopHover,
}) {
  const stops = useMemo(() => snapshotToStops(snapshot), [snapshot]);
  const routes = useMemo(() => snapshotToRoutes(snapshot), [snapshot]);

  return (
    <div className="h-full min-h-[320px] w-full bg-bg">
      <MapPanelLazy
        height="100%"
        stops={stops}
        routes={routes}
        selectedDay={selectedDay}
        dimOtherDays
        highlightedStopId={highlightedStopId}
        onStopClick={onStopClick}
        onStopHover={onStopHover}
        fitRequest={snapshotVersion * 1000 + fitBump}
        ariaLabel="Planned trip stops map"
        className="h-full"
      >
        <MapLegend
          days={snapshot?.days}
          selectedDay={selectedDay}
          onSelectDay={onSelectDay}
        />
      </MapPanelLazy>
    </div>
  );
}
