"use client";

import Link from "next/link";
import { useEffect, useMemo, useRef, useState } from "react";
import useSWR, { useSWRConfig } from "swr";
import { useToast } from "@/components/feedback/ToastProvider";
import Button from "@/components/ui/Button";
import Input from "@/components/ui/Input";
import Spinner from "@/components/ui/Spinner";
import { toFriendlyMessage } from "@/lib/api/errors";
import { addItem } from "@/lib/api/tripEdit";
import { getTrip, listTrips } from "@/lib/api/trips";
import { isStaleError } from "@/lib/tripEdit";

function AddToTripDialogInner({ item, onClose }) {
  const dialogRef = useRef(null);
  const { showToast } = useToast();
  const { mutate: globalMutate } = useSWRConfig();

  const [manualTripId, setManualTripId] = useState("");
  const [manualDayId, setManualDayId] = useState("");
  const [startTime, setStartTime] = useState("10:00");
  const [submitting, setSubmitting] = useState(false);
  const [submitError, setSubmitError] = useState("");

  useEffect(() => {
    const el = dialogRef.current;
    if (el && !el.open && typeof el.showModal === "function") {
      el.showModal();
    }
  }, []);

  const {
    data: tripsData,
    error: tripsError,
    isLoading: loadingTrips,
  } = useSWR("trips-all-for-saved", () => listTrips({ when: "all", limit: 50 }), {
    revalidateOnFocus: false,
  });

  const trips = useMemo(
    () =>
      (tripsData?.items || []).filter(
        (t) => t.role === "OWNER" || t.role === "EDITOR"
      ),
    [tripsData]
  );

  const defaultTripId = useMemo(() => {
    if (trips.length === 0) return "";
    const itemCity = (item.city || "").trim().toLowerCase();
    const match = trips.find(
      (t) => (t.destination_name || "").trim().toLowerCase() === itemCity
    );
    return (match || trips[0]).id;
  }, [trips, item.city]);

  const activeTripId = manualTripId || defaultTripId;

  const {
    data: tripDetail,
    error: detailError,
    isLoading: loadingDetail,
    mutate: mutateTripDetail,
  } = useSWR(
    activeTripId ? `/trips/${activeTripId}` : null,
    () => getTrip(activeTripId),
    { revalidateOnFocus: false }
  );

  const days = useMemo(() => tripDetail?.days || [], [tripDetail]);
  const activeDayId = useMemo(() => {
    if (days.some((d) => d.id === manualDayId)) return manualDayId;
    return days.length > 0 ? days[0].id : "";
  }, [days, manualDayId]);

  const error =
    submitError ||
    (tripsError ? toFriendlyMessage(tripsError) : "") ||
    (detailError ? toFriendlyMessage(detailError) : "");

  const canSubmit =
    !loadingTrips &&
    !loadingDetail &&
    !submitting &&
    Boolean(tripDetail?.id) &&
    Boolean(activeDayId);

  async function handleSubmit(e) {
    e.preventDefault();
    if (!canSubmit) return;
    setSubmitting(true);
    setSubmitError("");

    const payload = {
      name: item.name,
      category: item.category || "sights",
      lat: item.lat,
      lon: item.lon,
      place_id: item.place_id || null,
      start_time: startTime.trim() || null,
      duration_min: 90,
      notes: item.note || null,
    };

    const chosenDayObj = days.find((d) => d.id === activeDayId);
    const chosenDayNum = chosenDayObj?.day_number ?? 1;

    try {
      let updatedTrip;
      try {
        updatedTrip = await addItem(
          tripDetail.id,
          activeDayId,
          tripDetail.updated_at,
          payload
        );
      } catch (err) {
        if (!isStaleError(err)) throw err;
        // One automatic reload + retry on 409 stale
        const fresh = await getTrip(tripDetail.id);
        mutateTripDetail(fresh, { revalidate: false });
        const freshDay =
          (fresh?.days || []).find((d) => d.id === activeDayId) ||
          (fresh?.days || []).find((d) => d.day_number === chosenDayNum);
        if (!freshDay) {
          throw err;
        }
        updatedTrip = await addItem(
          fresh.id,
          freshDay.id,
          fresh.updated_at,
          payload
        );
      }

      globalMutate(`/trips/${tripDetail.id}`, updatedTrip, { revalidate: false });
      globalMutate((k) => typeof k === "string" && k.startsWith("/trips"));

      onClose?.();
      showToast({
        type: "success",
        message: `Added ${item.name} to Day ${chosenDayNum} of ${tripDetail.title}.`,
        action: {
          label: "Open trip",
          href: `/trips/${tripDetail.id}`,
        },
      });
    } catch (err) {
      setSubmitError(toFriendlyMessage(err));
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <dialog
      ref={dialogRef}
      onCancel={(e) => {
        e.preventDefault();
        onClose?.();
      }}
      onClick={(e) => {
        if (e.target === dialogRef.current) onClose?.();
      }}
      aria-labelledby="add-to-trip-title"
      className="m-auto w-full max-w-md rounded-card border border-border bg-surface p-0 text-text shadow-lg backdrop:bg-black/45"
    >
      <form onSubmit={handleSubmit} className="space-y-4 p-5">
        <div className="flex items-start justify-between gap-3">
          <div>
            <h2
              id="add-to-trip-title"
              className="font-heading text-lg font-extrabold text-text"
            >
              Add to trip
            </h2>
            <p className="mt-0.5 text-xs text-text-muted">{item.name}</p>
          </div>
          <button
            type="button"
            onClick={() => onClose?.()}
            className="rounded-card px-2 py-1 text-xs font-medium text-text-muted hover:bg-border/30"
          >
            Close
          </button>
        </div>

        {error && (
          <div
            role="alert"
            className="rounded-card border border-danger/40 bg-danger/10 px-3 py-2 text-xs text-[var(--danger-text)]"
          >
            {error}
          </div>
        )}

        {loadingTrips ? (
          <div className="flex items-center gap-2 py-4 text-sm text-text-muted">
            <Spinner size="sm" label="Loading your trips" />
            <span>Loading your trips…</span>
          </div>
        ) : trips.length === 0 ? (
          <div className="space-y-3 rounded-card border border-border bg-bg p-4 text-sm text-text-muted">
            <p>
              You do not have an editable trip yet. Generate a plan and save it
              to a trip first.
            </p>
            <Link
              href="/plan"
              onClick={() => onClose?.()}
              className="inline-flex font-heading text-xs font-semibold text-accent underline underline-offset-4"
            >
              Create a trip plan
            </Link>
          </div>
        ) : (
          <div className="space-y-3.5">
            <div className="space-y-1.5">
              <label
                htmlFor="add-trip-select"
                className="block font-heading text-xs font-semibold text-text"
              >
                Choose trip
              </label>
              <select
                id="add-trip-select"
                value={activeTripId}
                onChange={(e) => {
                  setManualTripId(e.target.value);
                  setManualDayId("");
                  setSubmitError("");
                }}
                className="min-h-[42px] w-full rounded-card border border-border bg-surface px-3 py-2 text-sm text-text focus:border-accent focus:outline-none"
              >
                {trips.map((trip) => (
                  <option key={trip.id} value={trip.id}>
                    {trip.title} ({trip.destination_name})
                  </option>
                ))}
              </select>
            </div>

            {loadingDetail ? (
              <div className="flex items-center gap-2 text-xs text-text-muted">
                <Spinner size="sm" label="Loading trip days" />
                <span>Loading days…</span>
              </div>
            ) : days.length === 0 ? (
              <p className="text-xs text-[var(--danger-text)]">
                This trip has no days yet. Open the trip and add a day first.
              </p>
            ) : (
              <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
                <div className="space-y-1.5">
                  <label
                    htmlFor="add-trip-day"
                    className="block font-heading text-xs font-semibold text-text"
                  >
                    Day
                  </label>
                  <select
                    id="add-trip-day"
                    value={activeDayId}
                    onChange={(e) => setManualDayId(e.target.value)}
                    className="min-h-[42px] w-full rounded-card border border-border bg-surface px-3 py-2 text-sm text-text focus:border-accent focus:outline-none"
                  >
                    {days.map((d) => (
                      <option key={d.id} value={d.id}>
                        Day {d.day_number}
                        {d.title ? ` — ${d.title}` : ""}
                      </option>
                    ))}
                  </select>
                </div>

                <Input
                  id="add-trip-time"
                  label="Start time"
                  type="time"
                  value={startTime}
                  onChange={(e) => setStartTime(e.target.value)}
                />
              </div>
            )}
          </div>
        )}

        <div className="flex justify-end gap-2 pt-1">
          <Button
            type="button"
            variant="secondary"
            size="md"
            onClick={() => onClose?.()}
          >
            Cancel
          </Button>
          <Button
            type="submit"
            variant="primary"
            size="md"
            loading={submitting}
            disabled={!canSubmit}
          >
            Add to trip
          </Button>
        </div>
      </form>
    </dialog>
  );
}

export default function AddToTripDialog({ open, item, onClose }) {
  if (!open || !item) return null;
  return <AddToTripDialogInner key={item.id} item={item} onClose={onClose} />;
}
