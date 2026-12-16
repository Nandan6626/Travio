"use client";

import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import Link from "next/link";
import useSWR from "swr";
import PlaceDrawer from "@/components/explore/PlaceDrawer";
import ErrorState from "@/components/feedback/ErrorState";
import { MoreHorizontal, Trash } from "@/components/icons/Icons";
import ItineraryPanel from "@/components/itinerary/ItineraryPanel";
import PlanMapPane from "@/components/plan/PlanMapPane";
import usePlanLinking from "@/components/plan/usePlanLinking";
import DeleteTripDialog from "@/components/trips/DeleteTripDialog";
import Badge from "@/components/ui/Badge";
import Button from "@/components/ui/Button";
import Spinner from "@/components/ui/Spinner";
import { toFriendlyMessage } from "@/lib/api/errors";
import { cn } from "@/lib/cn";
import { formatRole, tripSummaryLine, tripToSnapshot } from "@/lib/trips";

const TABS = [
  { id: "plan", label: "Plan" },
  { id: "map", label: "Map" },
];

export default function TripClient({ tripId }) {
  const { data, error, isLoading, mutate } = useSWR(`/trips/${tripId}`);
  const {
    selectedDay,
    highlightedStopId,
    fitBump,
    openStop,
    handleSelectDay,
    handleHighlightStop,
    handleOpenStop,
    handleCloseDrawer,
  } = usePlanLinking(0);

  const [mobileTab, setMobileTab] = useState("plan");
  const [menuOpen, setMenuOpen] = useState(false);
  const [deleteOpen, setDeleteOpen] = useState(false);
  const menuRef = useRef(null);
  const menuButtonRef = useRef(null);

  useEffect(() => {
    if (!menuOpen) return;
    function handleOutside(event) {
      if (menuRef.current && !menuRef.current.contains(event.target)) {
        setMenuOpen(false);
      }
    }
    function handleEscape(event) {
      if (event.key === "Escape") {
        setMenuOpen(false);
        menuButtonRef.current?.focus();
      }
    }
    document.addEventListener("mousedown", handleOutside);
    document.addEventListener("keydown", handleEscape);
    return () => {
      document.removeEventListener("mousedown", handleOutside);
      document.removeEventListener("keydown", handleEscape);
    };
  }, [menuOpen]);

  const snapshot = useMemo(() => tripToSnapshot(data), [data]);

  const handleMapStopClick = useCallback(
    (stop) => {
      if (!stop?.id) return;
      handleHighlightStop(stop.id);
      setMobileTab("plan");
    },
    [handleHighlightStop]
  );

  if (isLoading && !data) {
    return (
      <div
        aria-busy="true"
        className="flex min-h-[50vh] items-center justify-center"
      >
        <Spinner size="md" />
      </div>
    );
  }

  if (error?.status === 404 || (!data && error)) {
    const isNotFound = error?.status === 404;
    return (
      <div className="mx-auto max-w-lg py-10">
        <div className="space-y-4">
          <ErrorState
            title={isNotFound ? "Trip not found" : "Couldn't load trip"}
            message={
              isNotFound
                ? "We couldn't find this trip."
                : toFriendlyMessage(error)
            }
            onRetry={isNotFound ? undefined : () => mutate()}
          />
          <Button href="/trips" variant="secondary" size="md">
            Back to trips
          </Button>
        </div>
      </div>
    );
  }

  if (!data || !snapshot) {
    return null;
  }

  const isOwner = data.my_role === "OWNER";
  const summaryLine = tripSummaryLine(data);

  function handleTabKeyDown(event, index) {
    if (event.key === "ArrowRight") {
      event.preventDefault();
      setMobileTab(TABS[(index + 1) % TABS.length].id);
    } else if (event.key === "ArrowLeft") {
      event.preventDefault();
      setMobileTab(TABS[(index - 1 + TABS.length) % TABS.length].id);
    }
  }

  return (
    <div
      data-full-bleed="true"
      data-print="plan"
      className="flex min-h-[calc(100dvh-64px-60px)] flex-col bg-bg pb-[calc(60px+env(safe-area-inset-bottom))] md:h-[calc(100dvh-64px)] md:pb-0"
    >
      <header
        data-print="hide"
        className="flex min-h-14 shrink-0 flex-wrap items-center justify-between gap-3 border-b border-border bg-surface px-4 py-2 md:px-6"
      >
        <div className="min-w-0 space-y-0.5">
          <div className="flex flex-wrap items-center gap-2">
            <h1 className="truncate font-heading text-base font-extrabold text-text md:text-lg">
              {data.title}
            </h1>
            {data.my_role && (
              <Badge tone="neutral">{formatRole(data.my_role)}</Badge>
            )}
          </div>
          {summaryLine && (
            <p className="truncate text-xs text-text-muted">{summaryLine}</p>
          )}
        </div>

        <div className="flex shrink-0 items-center gap-2">
          {data.source_session_id && (
            <Link
              href={`/plan/${data.source_session_id}`}
              className="inline-flex min-h-[38px] items-center rounded-card px-2.5 font-heading text-xs font-semibold text-[var(--success-text)] transition-colors hover:bg-bg"
            >
              From plan
            </Link>
          )}

          <Link
            href="/trips"
            className="inline-flex min-h-[38px] items-center rounded-card px-2.5 font-heading text-xs font-semibold text-text-muted transition-colors hover:bg-bg hover:text-text"
          >
            Trips
          </Link>

          {isOwner && (
            <div ref={menuRef} className="relative">
              <button
                ref={menuButtonRef}
                type="button"
                aria-label="Trip options"
                aria-haspopup="menu"
                aria-expanded={menuOpen}
                onClick={() => setMenuOpen((prev) => !prev)}
                className="inline-flex h-10 w-10 cursor-pointer items-center justify-center rounded-card border border-border bg-bg text-text transition-colors hover:border-text-muted"
              >
                <MoreHorizontal className="h-4 w-4" />
              </button>

              {menuOpen && (
                <div
                  role="menu"
                  aria-label="Trip actions"
                  className="absolute right-0 z-30 mt-1.5 w-44 rounded-card border border-border bg-surface p-1 shadow-lg"
                >
                  <button
                    type="button"
                    role="menuitem"
                    onClick={() => {
                      setMenuOpen(false);
                      setDeleteOpen(true);
                    }}
                    className="flex min-h-[40px] w-full cursor-pointer items-center gap-2 rounded-card px-3 py-2 text-left text-sm font-medium text-[var(--danger-text)] transition-colors hover:bg-danger/10"
                  >
                    <Trash className="h-4 w-4" />
                    <span>Delete trip</span>
                  </button>
                </div>
              )}
            </div>
          )}
        </div>
      </header>

      {/* Mobile tabs (< lg) */}
      <div
        data-print="hide"
        role="tablist"
        aria-label="Trip views"
        className="grid grid-cols-2 border-b border-border bg-surface lg:hidden"
      >
        {TABS.map((tab, index) => {
          const selected = mobileTab === tab.id;
          return (
            <button
              key={tab.id}
              type="button"
              role="tab"
              aria-selected={selected}
              onClick={() => setMobileTab(tab.id)}
              onKeyDown={(e) => handleTabKeyDown(e, index)}
              className={cn(
                "flex min-h-[44px] cursor-pointer items-center justify-center font-heading text-sm font-semibold transition-colors",
                selected
                  ? "border-b-2 border-accent text-text"
                  : "text-text-muted hover:text-text"
              )}
            >
              {tab.label}
            </button>
          );
        })}
      </div>

      {/* Body: 2 columns on lg (Itinerary | Map 45%), tabs on smaller screens */}
      <div
        data-print="plan"
        className="grid min-h-0 flex-1 grid-cols-1 lg:grid-cols-[minmax(0,1fr)_45%]"
      >
        <section
          data-print="plan"
          aria-label="Trip itinerary"
          className={cn(
            "min-h-0 lg:block",
            mobileTab === "plan" ? "block" : "hidden"
          )}
        >
          <ItineraryPanel
            status="READY"
            snapshot={snapshot}
            snapshotVersion={1}
            selectedDay={selectedDay}
            onSelectDay={handleSelectDay}
            highlightedStopId={highlightedStopId}
            onHighlightStop={handleHighlightStop}
            onOpenStop={handleOpenStop}
          />
        </section>

        <section
          data-print="hide"
          aria-label="Trip map"
          className={cn(
            "min-h-0 border-l border-border lg:block",
            mobileTab === "map" ? "block h-[calc(100dvh-168px)] lg:h-auto" : "hidden"
          )}
        >
          <PlanMapPane
            snapshot={snapshot}
            snapshotVersion={1}
            selectedDay={selectedDay}
            onSelectDay={handleSelectDay}
            fitBump={fitBump}
            highlightedStopId={highlightedStopId}
            onStopClick={handleMapStopClick}
            onStopHover={handleHighlightStop}
          />
        </section>
      </div>

      <DeleteTripDialog
        open={deleteOpen}
        tripId={tripId}
        onClose={() => setDeleteOpen(false)}
        returnFocusRef={menuButtonRef}
      />

      <PlaceDrawer place={openStop} onClose={handleCloseDrawer} />
    </div>
  );
}
