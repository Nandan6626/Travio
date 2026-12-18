"use client";

import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import Link from "next/link";
import { useRouter, useSearchParams } from "next/navigation";
import useSWR from "swr";
import PlaceDrawer from "@/components/explore/PlaceDrawer";
import ErrorState from "@/components/feedback/ErrorState";
import { useToast } from "@/components/feedback/ToastProvider";
import { MoreHorizontal, Trash } from "@/components/icons/Icons";
import ItineraryPanel from "@/components/itinerary/ItineraryPanel";
import PlanMapPane from "@/components/plan/PlanMapPane";
import usePlanLinking from "@/components/plan/usePlanLinking";
import BudgetTab from "@/components/budget/BudgetTab";
import DeleteTripDialog from "@/components/trips/DeleteTripDialog";
import FlightsAndStaysTab from "@/components/travel/FlightsAndStaysTab";
import EditablePlan from "@/components/trips/EditablePlan";
import PeopleTab from "@/components/trips/people/PeopleTab";
import DayCommentsDialog from "@/components/trips/social/DayCommentsDialog";
import { useTripSocial } from "@/components/trips/social/useTripSocial";
import StaleBanner from "@/components/trips/StaleBanner";
import TripDetailTabs, {
  TRIP_DETAIL_TABS,
} from "@/components/trips/TripDetailTabs";
import TripDetailsForm from "@/components/trips/TripDetailsForm";
import ViewOnlyBanner from "@/components/trips/ViewOnlyBanner";
import Badge from "@/components/ui/Badge";
import Button from "@/components/ui/Button";
import Spinner from "@/components/ui/Spinner";
import { toFriendlyMessage } from "@/lib/api/errors";
import { cn } from "@/lib/cn";
import {
  canEdit,
  formatRole,
  tripSummaryLine,
  tripToSnapshot,
} from "@/lib/trips";

const VALID_TABS = new Set(TRIP_DETAIL_TABS.map((t) => t.id));

export default function TripClient({ tripId }) {
  const router = useRouter();
  const searchParams = useSearchParams();
  const { showToast } = useToast();
  const rawTab = (searchParams.get("tab") || "plan").toLowerCase();
  const activeTab = VALID_TABS.has(rawTab) ? rawTab : "plan";

  const { data, error, isLoading, mutate } = useSWR(`/trips/${tripId}`);
  const {
    summary: socialSummary,
    error: socialError,
    mutateSocial,
    toggleVote,
  } = useTripSocial(tripId);
  const [commentsDay, setCommentsDay] = useState(null);

  const dayStopSignature = useMemo(() => {
    const days = Array.isArray(data?.days) ? data.days : [];
    const totalStops = days.reduce(
      (sum, d) => sum + (Array.isArray(d?.items) ? d.items.length : 0),
      0
    );
    return `${days.length}:${totalStops}`;
  }, [data]);

  const [fitVersion, setFitVersion] = useState(1);
  const lastSigRef = useRef("");
  useEffect(() => {
    if (!dayStopSignature) return;
    if (lastSigRef.current && lastSigRef.current !== dayStopSignature) {
      const t = setTimeout(() => setFitVersion((v) => v + 1), 0);
      lastSigRef.current = dayStopSignature;
      return () => clearTimeout(t);
    }
    lastSigRef.current = dayStopSignature;
  }, [dayStopSignature]);

  const {
    selectedDay,
    highlightedStopId,
    fitBump,
    openStop,
    handleSelectDay,
    handleHighlightStop,
    handleOpenStop,
    handleCloseDrawer,
  } = usePlanLinking(fitVersion);

  const [saving, setSaving] = useState(false);
  const [hasSavedOnce, setHasSavedOnce] = useState(false);
  const [staleError, setStaleError] = useState(false);
  const [menuOpen, setMenuOpen] = useState(false);
  const [deleteOpen, setDeleteOpen] = useState(false);
  const menuRef = useRef(null);
  const menuButtonRef = useRef(null);
  const detailsDeleteBtnRef = useRef(null);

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

  const selectTab = useCallback(
    (tabId) => {
      const nextTab = VALID_TABS.has(tabId) ? tabId : "plan";
      const url =
        nextTab === "plan" ? `/trips/${tripId}` : `/trips/${tripId}?tab=${nextTab}`;
      router.replace(url, { scroll: false });
    },
    [router, tripId]
  );

  const handleMapStopClick = useCallback(
    (stop) => {
      if (!stop?.id) return;
      handleHighlightStop(stop.id);
      if (activeTab === "map") {
        selectTab("plan");
      }
    },
    [activeTab, handleHighlightStop, selectTab]
  );

  const handleSavingChange = useCallback((nextSaving) => {
    setSaving(nextSaving);
    if (!nextSaving) {
      setHasSavedOnce(true);
    }
  }, []);

  const handleStale = useCallback(async () => {
    setStaleError(true);
    await mutate();
    showToast({
      type: "error",
      message: "Someone else changed this trip. We loaded the latest version.",
    });
  }, [mutate, showToast]);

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

  const effectiveError = socialError?.status === 404 ? socialError : error;

  if (effectiveError?.status === 404 || (!data && effectiveError)) {
    const isNotFound = effectiveError?.status === 404;
    return (
      <div className="mx-auto max-w-lg py-10">
        <div className="space-y-4">
          <ErrorState
            title={isNotFound ? "Trip not available" : "Couldn't load trip"}
            message={
              isNotFound
                ? "You no longer have access to this trip."
                : toFriendlyMessage(effectiveError)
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

  const editable = canEdit(data.my_role);
  const isOwner = data.my_role === "OWNER";
  const summaryLine = tripSummaryLine(data);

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
            {editable && saving && (
              <span className="text-xs font-medium text-text-muted">
                Saving…
              </span>
            )}
            {editable && !saving && hasSavedOnce && (
              <span className="text-xs font-medium text-[var(--success-text)]">
                All changes saved
              </span>
            )}
            {!editable && (
              <span className="text-xs text-text-muted">
                You can view this trip
              </span>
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

      <TripDetailTabs activeTab={activeTab} onSelectTab={selectTab} />

      {!editable && <ViewOnlyBanner ownerName={data.owner_name} />}

      {activeTab === "travel" ? (
        <div className="min-h-0 flex-1">
          <FlightsAndStaysTab
            trip={data}
            onTripMutated={() => mutate()}
          />
        </div>
      ) : activeTab === "budget" ? (
        <div className="min-h-0 flex-1">
          <BudgetTab
            trip={data}
            onTripMutated={() => mutate()}
          />
        </div>
      ) : activeTab === "people" ? (
        <div className="min-h-0 flex-1 overflow-y-auto">
          <PeopleTab
            trip={data}
            socialSummary={socialSummary}
            onTripMutated={() => mutate()}
            onSocialChanged={() => mutateSocial()}
          />
        </div>
      ) : activeTab === "details" ? (
        <div className="min-h-0 flex-1 overflow-y-auto">
          {staleError && (
            <div className="mx-auto max-w-xl px-4 pt-4 md:px-6">
              <StaleBanner
                onReload={() => {
                  setStaleError(false);
                  mutate();
                }}
                onDismiss={() => setStaleError(false)}
              />
            </div>
          )}
          <TripDetailsForm
            trip={data}
            onUpdated={async (fresh) => {
              setHasSavedOnce(true);
              await mutate(fresh, { revalidate: false });
            }}
            onStale={handleStale}
            onRequestDelete={() => setDeleteOpen(true)}
            deleteButtonRef={detailsDeleteBtnRef}
          />
        </div>
      ) : (
        <div
          data-print="plan"
          className={cn(
            "grid min-h-0 flex-1 grid-cols-1",
            activeTab === "plan" && "lg:grid-cols-[minmax(0,1fr)_45%]"
          )}
        >
          {activeTab === "plan" && (
            <section data-print="plan" aria-label="Trip itinerary" className="min-h-0">
              {editable ? (
                <EditablePlan
                  trip={data}
                  mutateTrip={mutate}
                  selectedDay={selectedDay}
                  onSelectDay={handleSelectDay}
                  highlightedStopId={highlightedStopId}
                  onHighlightStop={handleHighlightStop}
                  onOpenStopDetails={handleOpenStop}
                  onSavingChange={handleSavingChange}
                  staleError={staleError}
                  onStale={handleStale}
                  onClearStale={() => setStaleError(false)}
                  socialSummary={socialSummary}
                  onToggleVote={toggleVote}
                  onOpenDayComments={(d) => setCommentsDay(d)}
                />
              ) : (
                <ItineraryPanel
                  status="READY"
                  snapshot={snapshot}
                  snapshotVersion={fitVersion}
                  selectedDay={selectedDay}
                  onSelectDay={handleSelectDay}
                  highlightedStopId={highlightedStopId}
                  onHighlightStop={handleHighlightStop}
                  onOpenStop={handleOpenStop}
                  tripId={tripId}
                  socialSummary={socialSummary}
                  onToggleVote={toggleVote}
                  onOpenDayComments={(d) => setCommentsDay(d)}
                />
              )}
            </section>
          )}

          <section
            data-print="hide"
            aria-label="Trip map"
            className={cn(
              "min-h-0 border-l border-border",
              activeTab === "map"
                ? "block h-[calc(100dvh-212px)] md:h-auto"
                : "hidden lg:block"
            )}
          >
            <PlanMapPane
              snapshot={snapshot}
              snapshotVersion={fitVersion}
              selectedDay={selectedDay}
              onSelectDay={handleSelectDay}
              fitBump={fitBump}
              highlightedStopId={highlightedStopId}
              onStopClick={handleMapStopClick}
              onStopHover={handleHighlightStop}
            />
          </section>
        </div>
      )}

      <DeleteTripDialog
        open={deleteOpen}
        tripId={tripId}
        onClose={() => setDeleteOpen(false)}
        returnFocusRef={
          activeTab === "details" ? detailsDeleteBtnRef : menuButtonRef
        }
      />

      <PlaceDrawer place={openStop} onClose={handleCloseDrawer} />

      <DayCommentsDialog
        open={Boolean(commentsDay)}
        tripId={tripId}
        day={commentsDay}
        onAfterChange={() => mutateSocial()}
        onClose={() => setCommentsDay(null)}
      />
    </div>
  );
}
