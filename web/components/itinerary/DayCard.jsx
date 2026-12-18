"use client";

import StopCard from "@/components/itinerary/StopCard";
import TravelConnector from "@/components/itinerary/TravelConnector";
import WeatherChip from "@/components/itinerary/WeatherChip";
import DayCommentsButton from "@/components/trips/social/DayCommentsButton";
import Button from "@/components/ui/Button";
import Card from "@/components/ui/Card";
import {
  dayTotals,
  formatDayDate,
  formatDistance,
  formatDuration,
  formatMoney,
  parseTimeMinutes,
} from "@/lib/itinerary";
import { dayColor } from "@/lib/map/colors";

function hasTightTiming(prevStop, nextStop) {
  const prevStart = parseTimeMinutes(prevStop?.start_time);
  const nextStart = parseTimeMinutes(nextStop?.start_time);
  if (prevStart === null || nextStart === null) return false;
  const dur =
    typeof prevStop?.duration_min === "number" ? prevStop.duration_min : 0;
  const travel =
    typeof nextStop?.travel_from_prev_min === "number"
      ? nextStop.travel_from_prev_min
      : 0;
  return nextStart < prevStart + dur + travel;
}

export default function DayCard({
  day,
  currency = "INR",
  city = "",
  savedLookup = null,
  tripId = null,
  socialSummary = null,
  onToggleVote = null,
  onOpenDayComments = null,
  variant = "default",
  collapsed = false,
  onExpandDay,
  highlightedStopId,
  stopChanges = null,
  onHighlightStop,
  onOpenStop,
  cardRef,
}) {
  const borderColor = dayColor(day.day);
  const dateText = formatDayDate(day.date);
  const totals = dayTotals(day);
  const route = day.route;
  let routeSummary = null;
  if (route?.source === "osrm") {
    const dist = formatDistance(route.distance_km);
    const dur = formatDuration(route.duration_min);
    routeSummary = [
      dist ? `${dist} by road` : null,
      dur ? `${dur} drive` : null,
    ]
      .filter(Boolean)
      .join(" · ");
  } else if (route?.source === "estimate") {
    const dist = formatDistance(route.distance_km);
    routeSummary = dist
      ? `about ${dist} · straight-line estimate`
      : "straight-line estimate";
  } else if (totals.travelMin > 0) {
    routeSummary = `${formatDuration(totals.travelMin)} travel`;
  }

  const spendText =
    totals.spend > 0 ? formatMoney(totals.spend, currency) : null;

  const summaryBits = [
    `${totals.stops} ${totals.stops === 1 ? "stop" : "stops"}`,
    routeSummary || null,
    spendText ? `about ${spendText} per person` : null,
  ].filter(Boolean);

  const stops = Array.isArray(day.stops) ? day.stops : [];

  return (
    <Card
      ref={cardRef}
      tabIndex={-1}
      className="scroll-mt-16 space-y-4 border-l-4 border-border bg-surface p-5 focus:outline-none"
      style={{ borderLeftColor: borderColor }}
    >
      <div className="flex flex-wrap items-start justify-between gap-2">
        <div className="space-y-1">
          <p className="font-heading text-xs font-bold uppercase tracking-wide text-text-muted">
            Day {day.day}
            {dateText ? ` · ${dateText}` : ""}
          </p>
          <h3 className="font-heading text-lg font-extrabold tracking-tight text-text">
            {day.title}
          </h3>
        </div>

        <WeatherChip weather={day.weather} />
      </div>

      {!collapsed && day.summary && (
        <p className="text-sm leading-relaxed text-text-muted">
          {day.summary}
        </p>
      )}

      <div className="flex flex-wrap items-center justify-between gap-2 border-t border-border/70 pt-3">
        <p className="text-xs font-medium text-text-muted">
          {summaryBits.join(" · ")}
        </p>

        <div className="flex items-center gap-2">
          {variant !== "public" && onOpenDayComments && tripId && day?.id && (
            <DayCommentsButton
              tripId={tripId}
              dayId={day.id}
              dayNumber={day.day}
              count={socialSummary?.comment_counts?.[day.id] || 0}
              latestActivityAt={socialSummary?.latest_activity_at || null}
              onClick={() =>
                onOpenDayComments({
                  id: day.id,
                  day_number: day.day,
                  title: day.title,
                })
              }
            />
          )}

          {collapsed && (
            <Button
              type="button"
              variant="secondary"
              size="sm"
              data-print="hide"
              onClick={() => onExpandDay?.()}
            >
              Show day
            </Button>
          )}
        </div>
      </div>

      {!collapsed && stops.length > 0 && (
        <ol className="space-y-1">
          {stops.map((stop, index) => (
            <li key={stop.id}>
              {index > 0 && (
                <TravelConnector
                  travelMin={stop.travel_from_prev_min}
                  tightTiming={hasTightTiming(stops[index - 1], stop)}
                />
              )}
              <StopCard
                day={day.day}
                stop={stop}
                currency={currency}
                city={city}
                savedLookup={savedLookup}
                voteInfo={socialSummary?.votes?.[stop.id] || null}
                onToggleVote={onToggleVote}
                variant={variant}
                isHighlighted={highlightedStopId === stop.id}
                changeType={stopChanges ? stopChanges.get(stop.id) || null : null}
                onHighlight={onHighlightStop}
                onOpenStop={onOpenStop}
              />
            </li>
          ))}
        </ol>
      )}
    </Card>
  );
}
