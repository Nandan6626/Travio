"use client";

import { useMemo, useRef, useState } from "react";
import MapPanelLazy from "@/components/map/MapPanelLazy";
import Badge from "@/components/ui/Badge";
import Button from "@/components/ui/Button";
import Card from "@/components/ui/Card";
import { cn } from "@/lib/cn";
import { dayColor } from "@/lib/map/colors";
import { filterByDay } from "@/lib/map/geo";
import {
  SAMPLE_MYSURU_ROUTES,
  SAMPLE_MYSURU_STOPS,
} from "@/lib/map/sampleTrip";

const DAY_FILTERS = [
  { key: "all", label: "All days", day: null },
  { key: 1, label: "Day 1", day: 1 },
  { key: 2, label: "Day 2", day: 2 },
];

export default function MapDemo() {
  const [selectedDay, setSelectedDay] = useState(null);
  const [highlightedStopId, setHighlightedStopId] = useState(null);
  const [selectedStopId, setSelectedStopId] = useState(null);
  const [fitRequest, setFitRequest] = useState(0);

  const itemRefs = useRef(new Map());

  const visibleStops = useMemo(
    () => filterByDay(SAMPLE_MYSURU_STOPS, selectedDay),
    [selectedDay]
  );

  const selectedStop = useMemo(
    () => SAMPLE_MYSURU_STOPS.find((s) => s.id === selectedStopId) || null,
    [selectedStopId]
  );

  function handlePinClick(stop) {
    setSelectedStopId(stop.id);
    setHighlightedStopId(stop.id);

    const el = itemRefs.current.get(stop.id);
    if (el) {
      const reducedMotion = window.matchMedia(
        "(prefers-reduced-motion: reduce)"
      ).matches;
      el.scrollIntoView({
        block: "nearest",
        behavior: reducedMotion ? "auto" : "smooth",
      });
    }
  }

  function handleDayChange(day) {
    setSelectedDay(day);
    setHighlightedStopId(null);
  }

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div
          role="group"
          aria-label="Filter stops by day"
          className="flex flex-wrap items-center gap-2"
        >
          {DAY_FILTERS.map((filter) => {
            const active = selectedDay === filter.day;
            return (
              <Button
                key={String(filter.key)}
                variant={active ? "primary" : "secondary"}
                size="md"
                aria-pressed={active}
                onClick={() => handleDayChange(filter.day)}
                className="[&>span]:inline-flex [&>span]:items-center [&>span]:gap-2"
              >
                {filter.day !== null && (
                  <span
                    aria-hidden="true"
                    className="h-2.5 w-2.5 rounded-full"
                    style={{ backgroundColor: dayColor(filter.day) }}
                  />
                )}
                <span>{filter.label}</span>
              </Button>
            );
          })}
        </div>

        <Button
          variant="secondary"
          size="md"
          onClick={() => setFitRequest((n) => n + 1)}
        >
          Fit all
        </Button>
      </div>

      <div className="grid grid-cols-1 gap-6 lg:grid-cols-[340px_minmax(0,1fr)]">
        <div className="order-1 space-y-4 lg:order-2">
          <div className="h-[360px] lg:h-[560px]">
            <MapPanelLazy
              stops={SAMPLE_MYSURU_STOPS}
              routes={SAMPLE_MYSURU_ROUTES}
              selectedDay={selectedDay}
              highlightedStopId={highlightedStopId}
              onStopClick={handlePinClick}
              onStopHover={setHighlightedStopId}
              fitRequest={fitRequest}
              height="100%"
              ariaLabel="Mysuru sample trip map"
            />
          </div>

          <Card className="flex flex-wrap items-center justify-between gap-2 py-4 sm:py-4">
            {selectedStop ? (
              <>
                <div className="space-y-0.5">
                  <p className="text-xs text-text-muted">Selected stop</p>
                  <p className="font-heading text-base font-bold text-text">
                    {selectedStop.name}
                  </p>
                </div>
                <Badge tone="info">
                  Day {selectedStop.day} · Stop {selectedStop.order}
                </Badge>
              </>
            ) : (
              <p className="text-sm text-text-muted">
                Click any pin or stop to inspect it.
              </p>
            )}
          </Card>
        </div>

        <div className="order-2 space-y-3 lg:order-1">
          <h2 className="text-lg font-bold text-text">
            Stops ({visibleStops.length})
          </h2>
          <ol className="space-y-2.5">
            {visibleStops.map((stop) => {
              const isHighlighted = highlightedStopId === stop.id;
              const isSelected = selectedStopId === stop.id;
              return (
                <li
                  key={stop.id}
                  ref={(node) => {
                    if (node) {
                      itemRefs.current.set(stop.id, node);
                    } else {
                      itemRefs.current.delete(stop.id);
                    }
                  }}
                >
                  <button
                    type="button"
                    onClick={() => {
                      setSelectedStopId(stop.id);
                      setHighlightedStopId(stop.id);
                    }}
                    onMouseEnter={() => setHighlightedStopId(stop.id)}
                    onMouseLeave={() => setHighlightedStopId(null)}
                    onFocus={() => setHighlightedStopId(stop.id)}
                    onBlur={() => setHighlightedStopId(null)}
                    className={cn(
                      "flex min-h-[56px] w-full cursor-pointer items-center gap-3 rounded-card border bg-surface px-4 py-3 text-left transition-colors",
                      isHighlighted || isSelected
                        ? "border-accent bg-bg"
                        : "border-border hover:border-text-muted"
                    )}
                  >
                    <span
                      aria-hidden="true"
                      className="flex h-7 w-7 shrink-0 items-center justify-center rounded-full font-heading text-xs font-bold text-white"
                      style={{ backgroundColor: dayColor(stop.day) }}
                    >
                      {stop.order}
                    </span>
                    <div className="min-w-0 flex-1">
                      <p className="truncate font-heading text-sm font-bold text-text">
                        {stop.name}
                      </p>
                      <p className="text-xs text-text-muted">
                        Day {stop.day} · Stop {stop.order}
                      </p>
                    </div>
                  </button>
                </li>
              );
            })}
          </ol>
        </div>
      </div>
    </div>
  );
}
