"use client";

import { useState } from "react";
import Badge from "@/components/ui/Badge";
import Button from "@/components/ui/Button";
import Card from "@/components/ui/Card";
import {
  flightConditionLabels,
  formatExpiryCountdown,
  formatFlightDuration,
  formatFlightPrice,
  formatFlightShortDate,
  formatFlightTime,
  isOfferExpired,
  stopsLabel,
} from "@/lib/travel";

export default function SavedFlightCard({
  flight,
  canEdit = false,
  refreshing = false,
  removing = false,
  nowMs = null,
  onRefresh,
  onRemove,
}) {
  const [detailsOpen, setDetailsOpen] = useState(false);
  const expired =
    nowMs !== null ? isOfferExpired(flight, nowMs) : Boolean(flight?.expired);
  const expiryText =
    nowMs !== null
      ? formatExpiryCountdown(flight?.expires_at, nowMs)
      : expired
        ? "Expired"
        : "Saved";
  const slices = Array.isArray(flight?.slices) ? flight.slices : [];
  const conditions = flightConditionLabels(flight?.conditions);

  return (
    <Card className="p-4">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div className="space-y-2">
          <div className="flex flex-wrap items-center gap-2">
            <span className="font-heading text-sm font-bold text-text">
              {flight.owner_name}
            </span>
            {flight.owner_iata && (
              <Badge tone="neutral">{flight.owner_iata}</Badge>
            )}
            <Badge tone="estimated">TEST MODE</Badge>
            {expired ? (
              <Badge tone="warning">
                {flight.available === false ? "No longer available" : "Expired"}
              </Badge>
            ) : (
              expiryText && <Badge tone="verified">{expiryText}</Badge>
            )}
          </div>

          <div className="space-y-1.5">
            {slices.map((slice, idx) => {
              const depTime = formatFlightTime(slice.departure_at);
              const arrTime = formatFlightTime(slice.arrival_at);
              const depDate = formatFlightShortDate(slice.departure_at);
              const duration = formatFlightDuration(slice);
              const flights = Array.isArray(slice.flight_numbers)
                ? slice.flight_numbers.join(", ")
                : "";
              return (
                <div
                  key={`${flight.id}-slice-${idx}`}
                  className="flex flex-wrap items-center gap-x-2 gap-y-0.5 text-sm text-text"
                >
                  <span className="font-heading font-semibold">
                    {slice.origin_iata} {depTime}
                  </span>
                  <span className="text-text-muted">→</span>
                  <span className="font-heading font-semibold">
                    {slice.destination_iata} {arrTime}
                  </span>
                  {depDate && (
                    <span className="text-xs text-text-muted">· {depDate}</span>
                  )}
                  {duration && (
                    <span className="text-xs text-text-muted">· {duration}</span>
                  )}
                  <span className="text-xs text-text-muted">
                    · {stopsLabel(slice.stops)}
                  </span>
                  {flights && (
                    <span className="text-xs text-text-muted">· {flights}</span>
                  )}
                </div>
              );
            })}
          </div>

          {expired && (
            <p className="text-xs font-medium text-[var(--accent-text)]">
              This offer expired. Refresh to re-check current availability or search again.
            </p>
          )}
        </div>

        <div className="flex flex-col items-end gap-2">
          <div className="text-right">
            <p className="font-heading text-lg font-extrabold text-text">
              {formatFlightPrice(flight.total_amount, flight.total_currency)}
            </p>
            <p className="text-[11px] text-text-muted">Saved offer total</p>
          </div>

          <div className="flex flex-wrap items-center justify-end gap-2">
            <button
              type="button"
              aria-expanded={detailsOpen}
              onClick={() => setDetailsOpen((prev) => !prev)}
              className="cursor-pointer rounded-input px-2.5 py-1.5 font-heading text-xs font-semibold text-primary hover:bg-primary/10"
            >
              {detailsOpen ? "Hide offer details" : "View offer details"}
            </button>

            {canEdit && (
              <>
                <Button
                  size="sm"
                  variant="secondary"
                  loading={refreshing}
                  onClick={() => onRefresh?.(flight.id)}
                >
                  Refresh
                </Button>
                <Button
                  size="sm"
                  variant="ghost"
                  loading={removing}
                  onClick={() => onRemove?.(flight.id)}
                >
                  Remove
                </Button>
              </>
            )}
          </div>
        </div>
      </div>

      {detailsOpen && (
        <div className="mt-3 space-y-2 border-t border-border pt-3 text-xs text-text-muted">
          <div className="flex flex-wrap gap-2">
            {conditions.map((label) => (
              <span
                key={label}
                className="rounded-pill border border-border bg-bg px-2.5 py-0.5 text-text"
              >
                {label}
              </span>
            ))}
          </div>
          <p>
            Last checked: {formatFlightShortDate(flight.last_checked_at)}{" "}
            {formatFlightTime(flight.last_checked_at)} IST · Offer ID:{" "}
            <code className="text-text">{flight.offer_id}</code> · Test mode
            only (booking disabled).
          </p>
        </div>
      )}
    </Card>
  );
}
