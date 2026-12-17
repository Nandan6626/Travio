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

export default function FlightOfferCard({
  offer,
  canEdit = false,
  alreadySaved = false,
  saving = false,
  nowMs = null,
  onSave,
}) {
  const [detailsOpen, setDetailsOpen] = useState(false);
  const expired =
    nowMs !== null ? isOfferExpired(offer, nowMs) : Boolean(offer?.expired);
  const expiryText =
    nowMs !== null
      ? formatExpiryCountdown(offer?.expires_at, nowMs)
      : expired
        ? "Expired"
        : "Test fare";
  const slices = Array.isArray(offer?.slices) ? offer.slices : [];
  const conditions = flightConditionLabels(offer?.conditions);

  return (
    <Card className="p-4">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div className="space-y-2">
          <div className="flex flex-wrap items-center gap-2">
            <span className="font-heading text-sm font-bold text-text">
              {offer.owner_name}
            </span>
            {offer.owner_iata && (
              <Badge tone="neutral">{offer.owner_iata}</Badge>
            )}
            <Badge tone="estimated">TEST MODE</Badge>
            {expired ? (
              <Badge tone="warning">Expired</Badge>
            ) : (
              expiryText && <Badge tone="info">{expiryText}</Badge>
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
                  key={`${offer.offer_id}-slice-${idx}`}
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
        </div>

        <div className="flex flex-col items-end gap-2">
          <div className="text-right">
            <p className="font-heading text-lg font-extrabold text-text">
              {formatFlightPrice(offer.total_amount, offer.total_currency)}
            </p>
            <p className="text-[11px] text-text-muted">Total test price</p>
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
              <Button
                size="sm"
                variant={alreadySaved ? "secondary" : "primary"}
                disabled={alreadySaved || expired}
                loading={saving}
                onClick={() => onSave?.(offer.offer_id)}
              >
                {alreadySaved ? "Saved" : "Save to trip"}
              </Button>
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
          {slices.map((slice, idx) => {
            const ops = Array.isArray(slice.operating_carrier_names)
              ? slice.operating_carrier_names.filter(
                  (name) => name && name !== offer.owner_name
                )
              : [];
            return (
              <p key={`${offer.offer_id}-det-${idx}`}>
                Leg {idx + 1}: {slice.origin_iata} → {slice.destination_iata}
                {slice.flight_numbers?.length
                  ? ` (${slice.flight_numbers.join(" / ")})`
                  : ""}
                {ops.length > 0 ? ` · Operated by ${ops.join(", ")}` : ""}
              </p>
            );
          })}
          <p>
            Offer ID: <code className="text-text">{offer.offer_id}</code> ·
            Booking and payment are disabled (test mode only).
          </p>
        </div>
      )}
    </Card>
  );
}
