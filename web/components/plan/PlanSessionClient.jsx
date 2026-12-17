"use client";

import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import Link from "next/link";
import useSWR from "swr";
import PlaceDrawer from "@/components/explore/PlaceDrawer";
import ErrorState from "@/components/feedback/ErrorState";
import { useToast } from "@/components/feedback/ToastProvider";
import { MoreHorizontal, Trash } from "@/components/icons/Icons";
import ItineraryPanel from "@/components/itinerary/ItineraryPanel";
import ChangesBanner from "@/components/plan/ChangesBanner";
import ChatPanel from "@/components/plan/ChatPanel";
import DeletePlanDialog from "@/components/plan/DeletePlanDialog";
import PlanMapPane from "@/components/plan/PlanMapPane";
import PlanSkeleton from "@/components/plan/PlanSkeleton";
import PlanStatusBadge from "@/components/plan/PlanStatusBadge";
import usePlanLinking from "@/components/plan/usePlanLinking";
import ApplyDialog from "@/components/trips/ApplyDialog";
import Badge from "@/components/ui/Badge";
import Button from "@/components/ui/Button";
import { answerPlan, getVersion, undoPlan } from "@/lib/api/plan";
import { cn } from "@/lib/cn";
import {
  isActiveStatus,
  PLAN_STEPS,
  planErrorMessage,
  pollInterval,
  shouldPoll,
} from "@/lib/plan";
import { diffItineraries } from "@/lib/planDiff";

const TABS = [
  { id: "chat", label: "Chat" },
  { id: "plan", label: "Plan" },
  { id: "map", label: "Map" },
];

const MAX_POLL_MS = 180000;

export default function PlanSessionClient({ sessionId }) {
  const { showToast } = useToast();

  const [pollStartedAt, setPollStartedAt] = useState(null);
  const [pollTimedOut, setPollTimedOut] = useState(false);
  const [sendingAnswer, setSendingAnswer] = useState(false);
  const [undoing, setUndoing] = useState(false);
  const [diffState, setDiffState] = useState(null);
  const [dismissedVersion, setDismissedVersion] = useState(null);
  const [applyOpen, setApplyOpen] = useState(false);
  const [mobileTab, setMobileTab] = useState(null);
  const [planBadgeDot, setPlanBadgeDot] = useState(false);
  const [menuOpen, setMenuOpen] = useState(false);
  const [deleteOpen, setDeleteOpen] = useState(false);
  const [announcement, setAnnouncement] = useState("");

  const menuRef = useRef(null);
  const menuButtonRef = useRef(null);
  const saveButtonRef = useRef(null);
  const lastAnnounceKeyRef = useRef("");
  const prevStatusRef = useRef(null);
  const prevVersionRef = useRef(null);
  const prevReadyVersionRef = useRef(null);

  const { data, error, isLoading, mutate } = useSWR(
    `/plan/sessions/${sessionId}`,
    {
      refreshInterval: (latestData) => {
        if (!latestData || !isActiveStatus(latestData.status)) return 0;
        if (pollStartedAt === null) return pollInterval(latestData);
        return shouldPoll(latestData, pollStartedAt, Date.now(), MAX_POLL_MS)
          ? pollInterval(latestData)
          : 0;
      },
      dedupingInterval: 1000,
      keepPreviousData: true,
    }
  );

  // Initialize poll timer on client mount and stop cleanly after 3 minutes
  useEffect(() => {
    if (pollStartedAt === null) {
      const initTimer = setTimeout(() => setPollStartedAt(Date.now()), 0);
      return () => clearTimeout(initTimer);
    }
  }, [pollStartedAt]);

  const active = isActiveStatus(data?.status);
  useEffect(() => {
    if (!active || pollStartedAt === null) {
      const clearTimer = setTimeout(() => setPollTimedOut(false), 0);
      return () => clearTimeout(clearTimer);
    }

    const remaining = MAX_POLL_MS - (Date.now() - pollStartedAt);
    if (remaining <= 0) {
      const nowTimer = setTimeout(() => setPollTimedOut(true), 0);
      return () => clearTimeout(nowTimer);
    }

    const timeout = setTimeout(() => setPollTimedOut(true), remaining);
    return () => clearTimeout(timeout);
  }, [active, pollStartedAt]);

  // Announce status/step/snapshot updates politely
  useEffect(() => {
    if (!data) return;

    const status = data.status;
    const step = data.step || "";
    const version = data.snapshot_version || 0;
    const key = `${status}:${step}:${version}`;

    const prevVer = prevVersionRef.current;
    prevVersionRef.current = version;

    if (key !== lastAnnounceKeyRef.current) {
      lastAnnounceKeyRef.current = key;
      let text = "";
      if (prevVer !== null && version > prevVer && status === "READY") {
        text = "Plan updated";
      } else if (status === "PENDING") {
        text = "Planning started";
      } else if (status === "RUNNING") {
        const label =
          PLAN_STEPS.find((s) => s.key === step)?.label || "Building your plan";
        text = `Planning: ${label}`;
      } else if (status === "NEEDS_INPUT") {
        text = "Travio has a question";
      } else if (status === "READY") {
        text = "Your plan is ready";
      } else if (status === "FAILED") {
        text = "Planning failed";
      }
      if (text) {
        const announceTimer = setTimeout(() => setAnnouncement(text), 0);
        return () => clearTimeout(announceTimer);
      }
    }
  }, [data]);

  useEffect(() => {
    if (!data) return;
    const prev = prevStatusRef.current;
    prevStatusRef.current = data.status;

    if (
      prev !== null &&
      prev !== "READY" &&
      data.status === "READY" &&
      mobileTab &&
      mobileTab !== "plan"
    ) {
      const dotTimer = setTimeout(() => setPlanBadgeDot(true), 0);
      return () => clearTimeout(dotTimer);
    }
  }, [data, mobileTab]);

  // Close "..." menu on outside click or Escape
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

  const currentVersion = data?.current_version ?? data?.snapshot_version ?? 0;

  // Fetch previous version snapshot whenever currentVersion increases in READY state
  useEffect(() => {
    if (!data) return;
    if (prevReadyVersionRef.current === null) {
      if (currentVersion > 0) {
        prevReadyVersionRef.current = currentVersion;
      }
      return;
    }

    if (
      data.status === "READY" &&
      currentVersion > 1 &&
      currentVersion > prevReadyVersionRef.current
    ) {
      prevReadyVersionRef.current = currentVersion;
      if (diffState?.version === currentVersion) {
        return;
      }
      let cancelled = false;
      const targetVersion = currentVersion;
      getVersion(sessionId, targetVersion - 1)
        .then((res) => {
          if (cancelled || !res?.snapshot) return;
          setDiffState({ version: targetVersion, before: res.snapshot });
          setDismissedVersion(null);
        })
        .catch(() => {
          // Non-fatal: banner degrades cleanly if history lookup fails
        });
      return () => {
        cancelled = true;
      };
    }

    if (currentVersion > prevReadyVersionRef.current) {
      prevReadyVersionRef.current = currentVersion;
    }
  }, [currentVersion, data, diffState?.version, sessionId]);

  const activeDiff = useMemo(() => {
    if (
      !data ||
      data.status !== "READY" ||
      !data.snapshot ||
      !diffState ||
      diffState.version !== currentVersion ||
      dismissedVersion === currentVersion
    ) {
      return null;
    }
    return diffItineraries(diffState.before, data.snapshot);
  }, [currentVersion, data, diffState, dismissedVersion]);

  const {
    selectedDay,
    highlightedStopId,
    fitBump,
    openStop,
    handleSelectDay,
    handleHighlightStop,
    handleOpenStop,
    handleCloseDrawer,
  } = usePlanLinking(currentVersion);

  const handleMapStopClick = useCallback(
    (stop) => {
      if (!stop?.id) return;
      handleHighlightStop(stop.id);
      setMobileTab("plan");
      setPlanBadgeDot(false);
    },
    [handleHighlightStop]
  );

  const handleCheckAgain = useCallback(() => {
    setPollStartedAt(Date.now());
    setPollTimedOut(false);
    mutate();
  }, [mutate]);

  const handleSendAnswer = useCallback(
    async (answerText) => {
      if (!data || sendingAnswer) return false;
      setSendingAnswer(true);

      const isEditRequest = data.status === "READY";
      const optimisticMsg = {
        id: `optimistic-${Date.now()}`,
        role: "user",
        kind: isEditRequest ? "edit" : "answer",
        content: answerText,
        created_at: new Date().toISOString(),
      };

      try {
        await mutate(
          {
            ...data,
            status: "PENDING",
            step: "understanding",
            messages: [...(data.messages || []), optimisticMsg],
          },
          { revalidate: false }
        );
        await answerPlan(sessionId, answerText);
        setPollStartedAt(Date.now());
        setPollTimedOut(false);
        await mutate();
        return true;
      } catch (err) {
        showToast({ type: "error", message: planErrorMessage(err) });
        await mutate();
        return false;
      } finally {
        setSendingAnswer(false);
      }
    },
    [data, mutate, sendingAnswer, sessionId, showToast]
  );

  const handleUndo = useCallback(async () => {
    if (!data || undoing || !data.can_undo) return;
    setUndoing(true);
    const previousSnapshot = data.snapshot;
    try {
      const updated = await undoPlan(sessionId);
      const nextVersion = updated?.current_version ?? updated?.snapshot_version ?? 0;
      if (previousSnapshot && nextVersion > 0) {
        prevReadyVersionRef.current = nextVersion;
        setDiffState({ version: nextVersion, before: previousSnapshot });
        setDismissedVersion(null);
      }
      await mutate(updated, { revalidate: false });
      showToast({ type: "success", message: "Change undone" });
    } catch (err) {
      showToast({ type: "error", message: planErrorMessage(err) });
      await mutate();
    } finally {
      setUndoing(false);
    }
  }, [data, mutate, sessionId, showToast, undoing]);

  if (isLoading && !data) {
    return <PlanSkeleton />;
  }

  if (error?.status === 404 || (!data && error)) {
    const isNotFound = error?.status === 404;
    return (
      <div className="mx-auto max-w-lg py-10">
        <div className="space-y-4">
          <ErrorState
            title={isNotFound ? "Plan not found" : "Couldn't load plan"}
            message={planErrorMessage(error)}
            onRetry={isNotFound ? undefined : () => mutate()}
          />
          {isNotFound && (
            <Button href="/plan" variant="primary" size="md">
              Start a new plan
            </Button>
          )}
        </div>
      </div>
    );
  }

  if (!data) {
    return <PlanSkeleton />;
  }

  const effectiveTab =
    mobileTab || (data.status === "READY" ? "plan" : "chat");

  function selectTab(tabId) {
    setMobileTab(tabId);
    if (tabId === "plan") {
      setPlanBadgeDot(false);
    }
  }

  function handleTabKeyDown(event, index) {
    if (event.key === "ArrowRight") {
      event.preventDefault();
      selectTab(TABS[(index + 1) % TABS.length].id);
    } else if (event.key === "ArrowLeft") {
      event.preventDefault();
      selectTab(TABS[(index - 1 + TABS.length) % TABS.length].id);
    }
  }

  return (
    <div
      data-full-bleed="true"
      data-print="plan"
      className="flex min-h-[calc(100dvh-64px-60px)] flex-col bg-bg pb-[calc(60px+env(safe-area-inset-bottom))] md:h-[calc(100dvh-64px)] md:pb-0"
    >
      <div aria-live="polite" className="sr-only">
        {announcement}
      </div>

      {/* Header bar */}
      <header
        data-print="hide"
        className="flex h-14 shrink-0 items-center justify-between gap-3 border-b border-border bg-surface px-4 md:px-6"
      >
        <div className="flex min-w-0 items-center gap-2.5">
          <h1 className="truncate font-heading text-base font-extrabold text-text md:text-lg">
            {data.title || "New plan"}
          </h1>
          <PlanStatusBadge status={data.status} className="shrink-0" />
        </div>

        <div className="flex shrink-0 items-center gap-2">
          {data.status === "READY" &&
            (data.applied_trip_id &&
            data.applied_snapshot_version === currentVersion ? (
              <div className="flex items-center gap-2">
                <Badge tone="verified">Saved</Badge>
                <Button
                  href={`/trips/${data.applied_trip_id}`}
                  variant="secondary"
                  size="sm"
                >
                  Open trip
                </Button>
              </div>
            ) : data.applied_trip_id ? (
              <div className="flex items-center gap-2">
                <Button
                  ref={saveButtonRef}
                  type="button"
                  variant="secondary"
                  size="sm"
                  onClick={() => setApplyOpen(true)}
                >
                  Update trip
                </Button>
                <Button
                  href={`/trips/${data.applied_trip_id}`}
                  variant="secondary"
                  size="sm"
                >
                  Open trip
                </Button>
              </div>
            ) : (
              <Button
                ref={saveButtonRef}
                type="button"
                variant="primary"
                size="sm"
                onClick={() => setApplyOpen(true)}
              >
                Save to trip
              </Button>
            ))}

          <Link
            href="/plan"
            className="inline-flex min-h-[38px] items-center rounded-card px-2.5 font-heading text-xs font-semibold text-text-muted transition-colors hover:bg-bg hover:text-text"
          >
            Plans
          </Link>

          <div ref={menuRef} className="relative">
            <button
              ref={menuButtonRef}
              type="button"
              aria-label="Plan options"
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
                aria-label="Plan actions"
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
                  <span>Delete plan</span>
                </button>
              </div>
            )}
          </div>
        </div>
      </header>

      {error && (
        <div
          data-print="hide"
          role="status"
          className="border-b border-accent/40 bg-accent/15 px-4 py-1.5 text-center text-xs font-medium text-text"
        >
          Connection problem — retrying…
        </div>
      )}

      {/* Mobile tabs (< md) */}
      <div
        data-print="hide"
        role="tablist"
        aria-label="Planner views"
        className="grid grid-cols-3 border-b border-border bg-surface md:hidden"
      >
        {TABS.map((tab, index) => {
          const selected = effectiveTab === tab.id;
          return (
            <button
              key={tab.id}
              type="button"
              role="tab"
              aria-selected={selected}
              onClick={() => selectTab(tab.id)}
              onKeyDown={(e) => handleTabKeyDown(e, index)}
              className={cn(
                "relative flex min-h-[44px] cursor-pointer items-center justify-center gap-1.5 font-heading text-sm font-semibold transition-colors",
                selected
                  ? "border-b-2 border-accent text-text"
                  : "text-text-muted hover:text-text"
              )}
            >
              <span>{tab.label}</span>
              {tab.id === "plan" && planBadgeDot && (
                <span
                  aria-label="New plan ready"
                  className="h-2 w-2 rounded-full bg-success"
                />
              )}
            </button>
          );
        })}
      </div>

      {/* Main 3-pane workspace */}
      <div
        data-print="plan"
        className="grid min-h-0 flex-1 grid-cols-1 md:grid-cols-[340px_minmax(0,1fr)] md:grid-rows-[320px_minmax(0,1fr)] lg:grid-cols-[360px_minmax(0,1fr)_40%] lg:grid-rows-1"
      >
        {/* Chat pane */}
        <section
          data-print="hide"
          aria-label="Chat"
          className={cn(
            "min-h-0 flex-col border-border md:row-span-2 md:flex md:border-r lg:row-span-1",
            effectiveTab === "chat" ? "flex h-[calc(100dvh-168px)] md:h-auto" : "hidden"
          )}
        >
          <ChatPanel
            session={data}
            pollTimedOut={pollTimedOut}
            sendingAnswer={sendingAnswer}
            onSendAnswer={handleSendAnswer}
            onCheckAgain={handleCheckAgain}
          />
        </section>

        {/* Map pane (top-right on tablet, right column on desktop, Map tab on phone) */}
        <section
          data-print="hide"
          aria-label="Map"
          className={cn(
            "min-h-0 border-border transition-opacity md:block md:border-b lg:col-start-3 lg:row-start-1 lg:border-b-0 lg:border-l",
            active && data.snapshot && "pointer-events-none opacity-60",
            effectiveTab === "map" ? "block h-[calc(100dvh-168px)] md:h-auto" : "hidden"
          )}
        >
          <PlanMapPane
            snapshot={data.snapshot}
            snapshotVersion={currentVersion}
            selectedDay={selectedDay}
            onSelectDay={handleSelectDay}
            fitBump={fitBump}
            highlightedStopId={highlightedStopId}
            onStopClick={handleMapStopClick}
            onStopHover={handleHighlightStop}
          />
        </section>

        {/* Itinerary pane */}
        <section
          data-print="plan"
          aria-label="Itinerary"
          className={cn(
            "min-h-0 md:block lg:col-start-2 lg:row-start-1",
            effectiveTab === "plan" ? "block" : "hidden"
          )}
        >
          <ItineraryPanel
            status={data.status}
            snapshot={data.snapshot}
            snapshotVersion={currentVersion}
            plannedFor={data.planned_for}
            changeStyleHref={`/onboarding?next=${encodeURIComponent(
              `/plan/${sessionId}`
            )}`}
            isUpdating={active && Boolean(data.snapshot)}
            stopChanges={activeDiff?.stopChanges || null}
            banner={
              activeDiff ? (
                <ChangesBanner
                  summary={data.last_change_summary}
                  diff={activeDiff}
                  canUndo={Boolean(data.can_undo)}
                  undoing={undoing}
                  onUndo={handleUndo}
                  onDismiss={() => setDismissedVersion(currentVersion)}
                />
              ) : null
            }
            selectedDay={selectedDay}
            onSelectDay={handleSelectDay}
            highlightedStopId={highlightedStopId}
            onHighlightStop={handleHighlightStop}
            onOpenStop={handleOpenStop}
          />
        </section>
      </div>

      <DeletePlanDialog
        open={deleteOpen}
        sessionId={sessionId}
        onClose={() => setDeleteOpen(false)}
        returnFocusRef={menuButtonRef}
      />

      <ApplyDialog
        open={applyOpen}
        mode={
          data.applied_trip_id &&
          data.applied_snapshot_version !== currentVersion
            ? "update"
            : "save"
        }
        existingTripId={data.applied_trip_id || null}
        sessionId={sessionId}
        snapshot={data.snapshot}
        onClose={() => setApplyOpen(false)}
        returnFocusRef={saveButtonRef}
      />

      <PlaceDrawer place={openStop} onClose={handleCloseDrawer} />
    </div>
  );
}
