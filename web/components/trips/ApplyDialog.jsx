"use client";

import { useEffect, useId, useRef, useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import useSWR, { useSWRConfig } from "swr";
import { useToast } from "@/components/feedback/ToastProvider";
import Button from "@/components/ui/Button";
import Input from "@/components/ui/Input";
import { ApiError } from "@/lib/api/errors";
import { applyPlan } from "@/lib/api/trips";
import { cn } from "@/lib/cn";
import { planErrorMessage } from "@/lib/plan";
import { canEdit, conflictText, tripSummaryLine } from "@/lib/trips";

export default function ApplyDialog({
  open,
  mode = "save",
  existingTripId = null,
  sessionId,
  snapshot,
  onClose,
  returnFocusRef,
}) {
  const router = useRouter();
  const { mutate } = useSWRConfig();
  const { showToast } = useToast();
  const dialogRef = useRef(null);
  const startDateId = useId();
  const existingSelectId = useId();

  const isUpdateMode = mode === "update" && Boolean(existingTripId);
  const [target, setTarget] = useState(isUpdateMode ? "existing" : "new");
  const [title, setTitle] = useState(snapshot?.title || "");
  const [startDate, setStartDate] = useState(snapshot?.start_date || "");
  const [minDate, setMinDate] = useState("");
  const [selectedTripId, setSelectedTripId] = useState(existingTripId || "");
  const [submitting, setSubmitting] = useState(false);
  const [errorMsg, setErrorMsg] = useState("");
  const [conflictDays, setConflictDays] = useState(null);
  const [alreadyAppliedTripId, setAlreadyAppliedTripId] = useState(null);

  const { data: tripsData, isLoading: loadingTrips } = useSWR(
    open ? "/trips?limit=50" : null
  );

  const editableTrips = Array.isArray(tripsData?.items)
    ? tripsData.items.filter((t) => canEdit(t.my_role))
    : [];

  useEffect(() => {
    const dialog = dialogRef.current;
    if (!dialog) return;

    if (open) {
      const todayTimer = setTimeout(() => {
        setMinDate(new Date().toISOString().slice(0, 10));
        setTitle(snapshot?.title || "");
        setStartDate(snapshot?.start_date || "");
        setTarget(isUpdateMode ? "existing" : "new");
        setSelectedTripId(existingTripId || "");
        setErrorMsg("");
        setConflictDays(null);
        setAlreadyAppliedTripId(null);
      }, 0);
      if (!dialog.open) {
        dialog.showModal();
      }
      return () => clearTimeout(todayTimer);
    }

    if (dialog.open) {
      dialog.close();
    }
  }, [existingTripId, isUpdateMode, open, snapshot?.start_date, snapshot?.title]);

  const activeTripId = isUpdateMode
    ? existingTripId
    : selectedTripId && editableTrips.some((t) => t.id === selectedTripId)
      ? selectedTripId
      : editableTrips[0]?.id || "";

  function handleClose() {
    if (submitting) return;
    onClose?.();
    requestAnimationFrame(() => {
      returnFocusRef?.current?.focus();
    });
  }

  async function submitApply(onConflict = "fail") {
    if (submitting) return;
    if (target === "new" && !title.trim()) {
      setErrorMsg("Enter a trip title.");
      return;
    }
    if (target === "existing" && !activeTripId) {
      setErrorMsg("Choose an existing trip first.");
      return;
    }

    setSubmitting(true);
    setErrorMsg("");
    if (onConflict === "fail") {
      setConflictDays(null);
    }
    setAlreadyAppliedTripId(null);

    const payload =
      target === "new"
        ? {
            target: "new",
            new_trip: {
              title: title.trim().slice(0, 120),
              start_date: startDate || null,
            },
            on_conflict: "fail",
          }
        : {
            target: "existing",
            trip_id: activeTripId,
            on_conflict: onConflict,
          };

    try {
      const res = await applyPlan(sessionId, payload);
      const chosenTrip = editableTrips.find((t) => t.id === res.trip_id);
      const savedTitle =
        target === "new"
          ? title.trim() || "your trip"
          : chosenTrip?.title || "trip";

      showToast({
        type: "success",
        message: isUpdateMode ? "Trip updated" : `Saved to ${savedTitle}`,
      });
      await Promise.all([
        mutate(`/plan/sessions/${sessionId}`),
        mutate((key) => typeof key === "string" && key.startsWith("/trips")),
      ]);
      onClose?.();
      if (!isUpdateMode) {
        router.push(`/trips/${res.trip_id}`);
      }
    } catch (err) {
      if (err instanceof ApiError && err.status === 409) {
        const body = err.body || err.details || {};
        const code = body.code || err.code;
        if (code === "day_conflict" && Array.isArray(body.conflicting_days)) {
          setConflictDays(body.conflicting_days);
          setSubmitting(false);
          return;
        }
        if (code === "already_applied") {
          const tripId = body.trip_id || null;
          setAlreadyAppliedTripId(tripId);
          showToast({ type: "error", message: err.message });
          mutate(`/plan/sessions/${sessionId}`);
          setSubmitting(false);
          return;
        }
      }
      setErrorMsg(planErrorMessage(err));
      setSubmitting(false);
    }
  }

  return (
    <dialog
      ref={dialogRef}
      aria-labelledby="apply-dialog-title"
      onCancel={(e) => {
        e.preventDefault();
        handleClose();
      }}
      onClick={(e) => {
        if (e.target === dialogRef.current) {
          handleClose();
        }
      }}
      className="m-auto w-[calc(100%-2rem)] max-w-md rounded-card border border-border bg-surface p-6 text-text shadow-xl backdrop:bg-black/50"
    >
      <form
        onSubmit={(e) => {
          e.preventDefault();
          submitApply(isUpdateMode ? "replace_days" : "fail");
        }}
        className="space-y-5"
      >
        <div className="space-y-1">
          <h2
            id="apply-dialog-title"
            className="font-heading text-xl font-extrabold text-text"
          >
            {isUpdateMode ? "Update trip" : "Save to trip"}
          </h2>
          <p className="text-sm text-text-muted">
            {isUpdateMode
              ? "Apply the latest changes from this plan to your saved trip."
              : "Create a new trip from this plan or add its days to one you already have."}
          </p>
        </div>

        {errorMsg && (
          <div
            role="alert"
            className="rounded-card border border-danger/40 bg-danger/10 px-3.5 py-2.5 text-sm text-[var(--danger-text)]"
          >
            {errorMsg}
          </div>
        )}

        {alreadyAppliedTripId && (
          <div className="flex items-center justify-between gap-3 rounded-card border border-accent/50 bg-accent/15 px-3.5 py-2.5 text-sm text-text">
            <span>This plan is already saved to a trip.</span>
            <Link
              href={`/trips/${alreadyAppliedTripId}`}
              className="shrink-0 font-heading text-xs font-bold text-[var(--accent-text)] underline underline-offset-4"
            >
              Open trip
            </Link>
          </div>
        )}

        {conflictDays && (
          <div
            role="alert"
            className="space-y-3 rounded-card border border-accent/60 bg-accent/15 p-3.5 text-sm text-text"
          >
            <p>
              This trip already has{" "}
              <strong className="font-semibold">{conflictText(conflictDays)}</strong>.
              Replace them with this plan&apos;s days?
            </p>
            <div className="flex justify-end gap-2">
              <Button
                type="button"
                variant="secondary"
                size="sm"
                disabled={submitting}
                onClick={() => setConflictDays(null)}
              >
                Cancel
              </Button>
              <Button
                type="button"
                variant="primary"
                size="sm"
                loading={submitting}
                onClick={() => submitApply("replace_days")}
              >
                Replace days
              </Button>
            </div>
          </div>
        )}

        {isUpdateMode ? (
          <div className="rounded-card border border-accent/50 bg-accent/15 p-3.5 text-sm text-text">
            {(() => {
              const lockedTrip = editableTrips.find((t) => t.id === existingTripId);
              const tripTitle = lockedTrip?.title || "your trip";
              const dayCount =
                typeof snapshot?.num_days === "number"
                  ? snapshot.num_days
                  : Array.isArray(snapshot?.days)
                    ? snapshot.days.length
                    : 1;
              const daysLabel =
                dayCount <= 1 ? "day 1" : `days 1–${dayCount}`;
              return (
                <p>
                  This will replace <strong className="font-semibold">{daysLabel}</strong> in{" "}
                  <strong className="font-semibold">{tripTitle}</strong> with the updated plan.
                </p>
              );
            })()}
          </div>
        ) : (
        <div className="space-y-3">
          {/* Option 1: New trip */}
          <label
            className={cn(
              "block cursor-pointer rounded-card border p-3.5 transition-colors",
              target === "new"
                ? "border-primary bg-bg"
                : "border-border bg-surface hover:border-text-muted/60"
            )}
          >
            <div className="flex items-center gap-2.5">
              <input
                type="radio"
                name="apply-target"
                value="new"
                checked={target === "new"}
                disabled={submitting}
                onChange={() => {
                  setTarget("new");
                  setConflictDays(null);
                  setErrorMsg("");
                }}
                className="h-4 w-4 accent-primary"
              />
              <span className="font-heading text-sm font-bold text-text">
                New trip
              </span>
            </div>

            {target === "new" && (
              <div className="mt-3 space-y-3 border-t border-border/70 pt-3">
                <Input
                  label="Trip title"
                  maxLength={120}
                  value={title}
                  disabled={submitting}
                  onChange={(e) => setTitle(e.target.value)}
                />

                <div className="space-y-1.5">
                  <label
                    htmlFor={startDateId}
                    className="block font-heading text-sm font-medium text-text"
                  >
                    Start date (optional)
                  </label>
                  <input
                    id={startDateId}
                    type="date"
                    min={minDate || undefined}
                    value={startDate}
                    disabled={submitting}
                    onChange={(e) => setStartDate(e.target.value)}
                    className="min-h-[44px] w-full rounded-card border border-border bg-surface px-3.5 py-2 text-base text-text focus:border-accent focus:outline-none disabled:opacity-60"
                  />
                </div>
              </div>
            )}
          </label>

          {/* Option 2: Existing trip */}
          <label
            className={cn(
              "block rounded-card border p-3.5 transition-colors",
              editableTrips.length === 0 && !loadingTrips
                ? "cursor-not-allowed border-border/70 bg-bg/50 opacity-75"
                : target === "existing"
                  ? "cursor-pointer border-primary bg-bg"
                  : "cursor-pointer border-border bg-surface hover:border-text-muted/60"
            )}
          >
            <div className="flex items-center gap-2.5">
              <input
                type="radio"
                name="apply-target"
                value="existing"
                checked={target === "existing"}
                disabled={submitting || (!loadingTrips && editableTrips.length === 0)}
                onChange={() => {
                  setTarget("existing");
                  setErrorMsg("");
                }}
                className="h-4 w-4 accent-primary"
              />
              <span className="font-heading text-sm font-bold text-text">
                Add to an existing trip
              </span>
            </div>

            {loadingTrips && (
              <p className="mt-2 text-xs text-text-muted">Loading your trips…</p>
            )}

            {!loadingTrips && editableTrips.length === 0 && (
              <p className="mt-2 text-xs text-text-muted">
                You don&apos;t have any trips yet.
              </p>
            )}

            {target === "existing" && editableTrips.length > 0 && (
              <div className="mt-3 space-y-1.5 border-t border-border/70 pt-3">
                <label
                  htmlFor={existingSelectId}
                  className="block font-heading text-sm font-medium text-text"
                >
                  Choose trip
                </label>
                <select
                  id={existingSelectId}
                  value={activeTripId}
                  disabled={submitting}
                  onChange={(e) => {
                    setSelectedTripId(e.target.value);
                    setConflictDays(null);
                  }}
                  className="min-h-[44px] w-full rounded-card border border-border bg-surface px-3 py-2 text-base text-text focus:border-accent focus:outline-none"
                >
                  {editableTrips.map((trip) => {
                    const summary = tripSummaryLine(trip);
                    return (
                      <option key={trip.id} value={trip.id}>
                        {trip.title}
                        {summary ? ` (${summary})` : ""}
                      </option>
                    );
                  })}
                </select>
              </div>
            )}
          </label>
        </div>
        )}

        <div className="flex justify-end gap-2 pt-1">
          <Button
            type="button"
            variant="secondary"
            size="md"
            disabled={submitting}
            onClick={handleClose}
          >
            Cancel
          </Button>
          {!conflictDays && (
            <Button
              type="submit"
              variant="primary"
              size="md"
              loading={submitting}
              disabled={target === "existing" && !activeTripId}
            >
              {isUpdateMode ? "Update trip" : "Save"}
            </Button>
          )}
        </div>
      </form>
    </dialog>
  );
}
