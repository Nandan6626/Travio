"use client";

import { useEffect, useId, useState } from "react";
import { useToast } from "@/components/feedback/ToastProvider";
import Button from "@/components/ui/Button";
import Card from "@/components/ui/Card";
import Input from "@/components/ui/Input";
import { toFriendlyMessage } from "@/lib/api/errors";
import { updateTrip } from "@/lib/api/trips";
import { formatTripDates } from "@/lib/itinerary";
import { isStaleError } from "@/lib/tripEdit";
import { canEdit } from "@/lib/trips";

export default function TripDetailsForm({
  trip,
  onUpdated,
  onStale,
  onRequestDelete,
  deleteButtonRef,
}) {
  const { showToast } = useToast();
  const startDateId = useId();
  const editable = canEdit(trip?.my_role);
  const isOwner = trip?.my_role === "OWNER";

  const [title, setTitle] = useState(trip?.title || "");
  const [startDate, setStartDate] = useState(trip?.start_date || "");
  const [travelers, setTravelers] = useState(String(trip?.travelers ?? 2));
  const [saving, setSaving] = useState(false);
  const [errorMsg, setErrorMsg] = useState("");

  useEffect(() => {
    const syncTimer = setTimeout(() => {
      setTitle(trip?.title || "");
      setStartDate(trip?.start_date || "");
      setTravelers(String(trip?.travelers ?? 2));
      setErrorMsg("");
    }, 0);
    return () => clearTimeout(syncTimer);
  }, [trip?.id, trip?.start_date, trip?.title, trip?.travelers]);

  async function handleSubmit(event) {
    event.preventDefault();
    if (!editable || saving) return;

    const cleanTitle = title.trim();
    const parsedTravelers = Number(travelers);
    if (!cleanTitle) {
      setErrorMsg("Enter a trip title.");
      return;
    }
    if (
      !Number.isInteger(parsedTravelers) ||
      parsedTravelers < 1 ||
      parsedTravelers > 20
    ) {
      setErrorMsg("Travellers must be between 1 and 20.");
      return;
    }

    setSaving(true);
    setErrorMsg("");
    try {
      const updated = await updateTrip(trip.id, {
        base_updated_at: trip.updated_at,
        title: cleanTitle,
        start_date: startDate || null,
        travelers: parsedTravelers,
      });
      await onUpdated?.(updated);
      showToast({ type: "success", message: "Trip details saved" });
    } catch (err) {
      if (isStaleError(err)) {
        onStale?.();
      } else {
        setErrorMsg(toFriendlyMessage(err));
      }
    } finally {
      setSaving(false);
    }
  }

  return (
    <div className="mx-auto max-w-xl space-y-6 p-4 md:p-6">
      <Card className="space-y-5 border-border bg-surface p-6">
        <div className="space-y-1">
          <h2 className="font-heading text-xl font-extrabold text-text">
            Trip details
          </h2>
          <p className="text-sm text-text-muted">
            {editable
              ? "Update your trip name, start date, or group size."
              : "You have view-only access to this trip."}
          </p>
        </div>

        {!editable ? (
          <dl className="space-y-3 text-sm">
            <div>
              <dt className="font-heading text-xs font-semibold uppercase tracking-wide text-text-muted">
                Title
              </dt>
              <dd className="mt-0.5 font-medium text-text">{trip.title}</dd>
            </div>
            <div>
              <dt className="font-heading text-xs font-semibold uppercase tracking-wide text-text-muted">
                Destination
              </dt>
              <dd className="mt-0.5 text-text">
                {trip.destination_name || "Not set"}
              </dd>
            </div>
            <div>
              <dt className="font-heading text-xs font-semibold uppercase tracking-wide text-text-muted">
                Dates
              </dt>
              <dd className="mt-0.5 text-text">
                {formatTripDates(trip.start_date, trip.num_days)}
              </dd>
            </div>
            <div>
              <dt className="font-heading text-xs font-semibold uppercase tracking-wide text-text-muted">
                Travellers
              </dt>
              <dd className="mt-0.5 text-text">{trip.travelers}</dd>
            </div>
          </dl>
        ) : (
          <form onSubmit={handleSubmit} className="space-y-4">
            {errorMsg && (
              <p
                role="alert"
                className="rounded-card border border-danger/40 bg-danger/10 px-3.5 py-2.5 text-sm text-[var(--danger-text)]"
              >
                {errorMsg}
              </p>
            )}

            <Input
              label="Trip title"
              maxLength={120}
              value={title}
              disabled={saving}
              onChange={(e) => setTitle(e.target.value)}
            />

            <div className="space-y-1.5">
              <label
                htmlFor={startDateId}
                className="block font-heading text-sm font-medium text-text"
              >
                Start date (optional)
              </label>
              <div className="flex flex-wrap items-center gap-2">
                <input
                  id={startDateId}
                  type="date"
                  value={startDate}
                  disabled={saving}
                  onChange={(e) => setStartDate(e.target.value)}
                  className="min-h-[44px] flex-1 rounded-card border border-border bg-surface px-3.5 py-2 text-base text-text focus:border-accent focus:outline-none disabled:opacity-60"
                />
                {startDate && (
                  <Button
                    type="button"
                    variant="secondary"
                    size="sm"
                    disabled={saving}
                    onClick={() => setStartDate("")}
                  >
                    Clear date
                  </Button>
                )}
              </div>
              <p className="text-xs text-text-muted">
                Changing the start date automatically shifts every day&apos;s date.
              </p>
            </div>

            <Input
              label="Travellers"
              type="number"
              min={1}
              max={20}
              value={travelers}
              disabled={saving}
              onChange={(e) => setTravelers(e.target.value)}
            />

            <div className="flex justify-end pt-2">
              <Button
                type="submit"
                variant="primary"
                size="md"
                loading={saving}
                disabled={!title.trim()}
              >
                Save changes
              </Button>
            </div>
          </form>
        )}
      </Card>

      {isOwner && (
        <Card className="flex flex-wrap items-center justify-between gap-4 border-danger/35 bg-surface p-5">
          <div className="space-y-1">
            <h3 className="font-heading text-base font-bold text-text">
              Delete this trip
            </h3>
            <p className="text-sm text-text-muted">
              Permanently remove all days and stops from this trip.
            </p>
          </div>
          <Button
            ref={deleteButtonRef}
            type="button"
            variant="danger"
            size="md"
            onClick={onRequestDelete}
          >
            Delete trip
          </Button>
        </Card>
      )}
    </div>
  );
}
