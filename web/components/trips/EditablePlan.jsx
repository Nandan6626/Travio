"use client";

import { useEffect, useMemo, useRef, useState } from "react";
import {
  DndContext,
  DragOverlay,
  KeyboardSensor,
  PointerSensor,
  TouchSensor,
  closestCorners,
  useSensor,
  useSensors,
} from "@dnd-kit/core";
import { sortableKeyboardCoordinates } from "@dnd-kit/sortable";
import { useToast } from "@/components/feedback/ToastProvider";
import DayChips from "@/components/itinerary/DayChips";
import { useSavedPlaces } from "@/components/saved/useSavedPlaces";
import AddStopDialog from "@/components/trips/AddStopDialog";
import EditableDay from "@/components/trips/EditableDay";
import StaleBanner from "@/components/trips/StaleBanner";
import StopEditDialog from "@/components/trips/StopEditDialog";
import Button from "@/components/ui/Button";
import { toFriendlyMessage } from "@/lib/api/errors";
import {
  addDay,
  addItem,
  deleteDay,
  deleteItem,
  setDayOrder,
  updateDay,
  updateItem,
} from "@/lib/api/tripEdit";
import {
  applyOrderLocally,
  isStaleError,
  moveItem,
  reorderWithin,
} from "@/lib/tripEdit";

function findDayContainingItem(days, itemId) {
  for (const day of days || []) {
    const idx = (day.items || []).findIndex((i) => i.id === itemId);
    if (idx !== -1) return { day, index: idx, item: day.items[idx] };
  }
  return null;
}

export default function EditablePlan({
  trip,
  mutateTrip,
  selectedDay,
  onSelectDay,
  highlightedStopId,
  onHighlightStop,
  onOpenStopDetails,
  onSavingChange,
  staleError,
  onStale,
  onClearStale,
  socialSummary = null,
  onToggleVote = null,
  onOpenDayComments = null,
}) {
  const { showToast } = useToast();
  const [saving, setSaving] = useState(false);
  const [activeId, setActiveId] = useState(null);
  const [dragDays, setDragDays] = useState(null);
  const [editingStop, setEditingStop] = useState(null);
  const [addingDay, setAddingDay] = useState(null);
  const [confirmDeleteDay, setConfirmDeleteDay] = useState(null);

  const dayCardRefs = useRef(new Map());
  const writeBusyRef = useRef(false);

  const sensors = useSensors(
    useSensor(PointerSensor, { activationConstraint: { distance: 6 } }),
    useSensor(TouchSensor, {
      activationConstraint: { delay: 200, tolerance: 5 },
    }),
    useSensor(KeyboardSensor, {
      coordinateGetter: sortableKeyboardCoordinates,
    })
  );

  useEffect(() => {
    onSavingChange?.(saving);
  }, [onSavingChange, saving]);

  const currentDays = useMemo(
    () => dragDays || trip.days || [],
    [dragDays, trip.days]
  );
  const allItems = useMemo(
    () => currentDays.flatMap((d) => (Array.isArray(d?.items) ? d.items : [])),
    [currentDays]
  );
  const savedLookup = useSavedPlaces(allItems);
  const destinationCity = trip.destination_name || "";

  const activeItem = useMemo(() => {
    if (!activeId) return null;
    return findDayContainingItem(currentDays, activeId)?.item || null;
  }, [activeId, currentDays]);

  async function runWrite(fn, optimisticTrip = null) {
    if (writeBusyRef.current) return;
    writeBusyRef.current = true;
    setSaving(true);
    onClearStale?.();

    const rollbackSnapshot = trip;
    if (optimisticTrip) {
      await mutateTrip(optimisticTrip, { revalidate: false });
    }

    try {
      const freshTrip = await fn();
      await mutateTrip(freshTrip, { revalidate: false });
      return freshTrip;
    } catch (err) {
      await mutateTrip(rollbackSnapshot, { revalidate: false });
      if (isStaleError(err)) {
        onStale?.();
      } else {
        showToast({ type: "error", message: toFriendlyMessage(err) });
      }
      return null;
    } finally {
      writeBusyRef.current = false;
      setSaving(false);
    }
  }

  function handleChipSelect(dayNum) {
    onSelectDay?.(dayNum);
    if (dayNum !== null) {
      requestAnimationFrame(() => {
        const el = dayCardRefs.current.get(dayNum);
        el?.scrollIntoView({ block: "start", behavior: "smooth" });
      });
    }
  }

  function handleDragStart(event) {
    setActiveId(event.active.id);
    setDragDays(trip.days || []);
  }

  function handleDragOver(event) {
    const { active, over } = event;
    if (!over || !dragDays) return;

    const activeLoc = findDayContainingItem(dragDays, active.id);
    if (!activeLoc) return;

    const overIdStr = String(over.id);
    let targetDayId = null;
    let targetIndex = 0;

    if (overIdStr.startsWith("day:")) {
      targetDayId = overIdStr.slice(4);
      const targetDay = dragDays.find((d) => d.id === targetDayId);
      targetIndex = targetDay ? (targetDay.items || []).length : 0;
    } else {
      const overLoc = findDayContainingItem(dragDays, over.id);
      if (!overLoc) return;
      targetDayId = overLoc.day.id;
      targetIndex = overLoc.index;
    }

    if (activeLoc.day.id !== targetDayId) {
      setDragDays((prev) => moveItem(prev, active.id, targetDayId, targetIndex));
    }
  }

  async function handleDragEnd(event) {
    const { active, over } = event;
    const workingDays = dragDays || trip.days || [];
    setActiveId(null);
    setDragDays(null);

    if (!over) return;

    const activeLoc = findDayContainingItem(workingDays, active.id);
    if (!activeLoc) return;

    const overIdStr = String(over.id);
    let targetDay = activeLoc.day;
    let finalItems = activeLoc.day.items || [];

    if (!overIdStr.startsWith("day:")) {
      const overLoc = findDayContainingItem(workingDays, over.id);
      if (overLoc && overLoc.day.id === activeLoc.day.id) {
        if (overLoc.index !== activeLoc.index) {
          finalItems = reorderWithin(
            activeLoc.day.items || [],
            activeLoc.index,
            overLoc.index
          );
        }
      }
    }

    const origLoc = findDayContainingItem(trip.days || [], active.id);
    const sameDay = origLoc && origLoc.day.id === targetDay.id;
    const origIds = sameDay ? (origLoc.day.items || []).map((i) => i.id) : [];
    const nextIds = finalItems.map((i) => i.id);
    if (
      sameDay &&
      origIds.length === nextIds.length &&
      origIds.every((id, i) => id === nextIds[i])
    ) {
      return;
    }

    const optimistic = applyOrderLocally(trip, targetDay.id, nextIds);
    await runWrite(
      () => setDayOrder(trip.id, targetDay.id, trip.updated_at, nextIds),
      optimistic
    );
  }

  function handleDragCancel() {
    setActiveId(null);
    setDragDays(null);
  }

  async function handleMoveStep(dayId, fromIdx, toIdx) {
    const day = (trip.days || []).find((d) => d.id === dayId);
    if (!day) return;
    const nextItems = reorderWithin(day.items || [], fromIdx, toIdx);
    const nextIds = nextItems.map((i) => i.id);
    const optimistic = applyOrderLocally(trip, dayId, nextIds);
    await runWrite(
      () => setDayOrder(trip.id, dayId, trip.updated_at, nextIds),
      optimistic
    );
  }

  async function handleMoveToDay(itemId, targetDayId) {
    const targetDay = (trip.days || []).find((d) => d.id === targetDayId);
    if (!targetDay) return;
    const nextIds = [...(targetDay.items || []).map((i) => i.id), itemId];
    const optimistic = applyOrderLocally(trip, targetDayId, nextIds);
    await runWrite(
      () => setDayOrder(trip.id, targetDayId, trip.updated_at, nextIds),
      optimistic
    );
  }

  const announcements = {
    onDragStart({ active }) {
      const found = findDayContainingItem(trip.days || [], active.id);
      return found ? `Picked up ${found.item.name}.` : "Picked up stop.";
    },
    onDragOver({ active, over }) {
      if (!over) return "";
      const found = findDayContainingItem(currentDays, active.id);
      if (!found) return "";
      return `${found.item.name} moved to position ${found.index + 1} in Day ${found.day.day_number}.`;
    },
    onDragEnd({ active }) {
      const found = findDayContainingItem(currentDays, active.id);
      return found ? `Dropped ${found.item.name}.` : "Dropped stop.";
    },
    onDragCancel() {
      return "Cancelled.";
    },
  };

  const dayChipsInput = currentDays.map((d) => ({ day: d.day_number }));

  return (
    <div className="h-full overflow-y-auto p-4 md:p-6">
      <div className="mx-auto max-w-2xl space-y-5">
        {staleError && (
          <StaleBanner
            onReload={() => {
              onClearStale?.();
              mutateTrip();
            }}
            onDismiss={() => onClearStale?.()}
          />
        )}

        <DayChips
          days={dayChipsInput}
          selectedDay={selectedDay}
          onSelectDay={handleChipSelect}
        />

        <DndContext
          sensors={sensors}
          collisionDetection={closestCorners}
          accessibility={{ announcements }}
          onDragStart={handleDragStart}
          onDragOver={handleDragOver}
          onDragEnd={handleDragEnd}
          onDragCancel={handleDragCancel}
        >
          <div className="space-y-4">
            {currentDays.map((dayItem) => {
              const isCollapsed =
                selectedDay !== null && selectedDay !== dayItem.day_number;
              return (
                <EditableDay
                  key={dayItem.id}
                  day={dayItem}
                  days={currentDays}
                  currency={trip.currency || "INR"}
                  city={destinationCity}
                  savedLookup={savedLookup}
                  tripId={trip.id}
                  socialSummary={socialSummary}
                  onToggleVote={onToggleVote}
                  onOpenDayComments={onOpenDayComments}
                  collapsed={isCollapsed}
                  disabled={saving}
                  isSaving={saving}
                  highlightedStopId={highlightedStopId}
                  onExpandDay={() => handleChipSelect(null)}
                  onHighlightStop={onHighlightStop}
                  onRenameDay={(dayId, title) =>
                    runWrite(() =>
                      updateDay(trip.id, dayId, trip.updated_at, { title })
                    )
                  }
                  onRequestDeleteDay={(d) => setConfirmDeleteDay(d)}
                  onOpenAddStop={(d) => setAddingDay(d)}
                  onInlineUpdateStop={(itemId, patch) =>
                    runWrite(() =>
                      updateItem(trip.id, itemId, trip.updated_at, patch)
                    )
                  }
                  onOpenEditStop={(stop) => setEditingStop(stop)}
                  onMoveUp={(dayId, idx) => handleMoveStep(dayId, idx, idx - 1)}
                  onMoveDown={(dayId, idx) => handleMoveStep(dayId, idx, idx + 1)}
                  onMoveToDay={handleMoveToDay}
                  onDeleteStop={(itemId) =>
                    runWrite(() =>
                      deleteItem(trip.id, itemId, trip.updated_at)
                    )
                  }
                  onOpenDetails={onOpenStopDetails}
                  cardRef={(el) => {
                    if (el) dayCardRefs.current.set(dayItem.day_number, el);
                    else dayCardRefs.current.delete(dayItem.day_number);
                  }}
                />
              );
            })}
          </div>

          <DragOverlay>
            {activeItem ? (
              <div className="rounded-card border border-accent bg-surface px-4 py-2.5 font-heading text-sm font-bold text-text shadow-xl">
                {activeItem.name}
              </div>
            ) : null}
          </DragOverlay>
        </DndContext>

        <div className="pt-1">
          <Button
            type="button"
            variant="secondary"
            size="md"
            disabled={saving || currentDays.length >= 30}
            onClick={() =>
              runWrite(() => addDay(trip.id, trip.updated_at))
            }
          >
            + Add day
          </Button>
        </div>
      </div>

      <StopEditDialog
        open={Boolean(editingStop)}
        stop={editingStop}
        saving={saving}
        onSave={async (itemId, patch) => {
          const updated = await runWrite(() =>
            updateItem(trip.id, itemId, trip.updated_at, patch)
          );
          if (updated) {
            setEditingStop(null);
            showToast({ type: "success", message: "Stop updated" });
          }
        }}
        onClose={() => setEditingStop(null)}
      />

      <AddStopDialog
        open={Boolean(addingDay)}
        day={addingDay}
        defaultCity={trip.destination_name || ""}
        adding={saving}
        onAdd={async (dayId, itemPayload) => {
          const dayNum = addingDay?.day_number;
          const prevIds = new Set(
            (addingDay?.items || []).map((i) => i.id)
          );
          const updated = await runWrite(() =>
            addItem(trip.id, dayId, trip.updated_at, itemPayload)
          );
          if (updated) {
            setAddingDay(null);
            showToast({
              type: "success",
              message: `Added ${itemPayload.name} to Day ${dayNum}`,
            });
            const updatedDay = (updated.days || []).find((d) => d.id === dayId);
            const createdStop = (updatedDay?.items || []).find(
              (i) => !prevIds.has(i.id)
            );
            if (createdStop?.id) {
              requestAnimationFrame(() => {
                document
                  .querySelector(`[data-stop-id="${createdStop.id}"]`)
                  ?.scrollIntoView({ block: "nearest", behavior: "smooth" });
              });
            }
          }
        }}
        onClose={() => setAddingDay(null)}
      />

      {confirmDeleteDay && (
        <dialog
          open
          aria-labelledby="delete-day-title"
          className="fixed inset-0 z-40 m-auto w-[calc(100%-2rem)] max-w-sm rounded-card border border-border bg-surface p-6 text-text shadow-xl"
        >
          <div className="space-y-4">
            <h3 id="delete-day-title" className="font-heading text-lg font-bold">
              Delete Day {confirmDeleteDay.day_number}?
            </h3>
            <p className="text-sm text-text-muted">
              {(confirmDeleteDay.items || []).length > 0
                ? `Delete Day ${confirmDeleteDay.day_number} and its ${
                    confirmDeleteDay.items.length
                  } ${
                    confirmDeleteDay.items.length === 1 ? "stop" : "stops"
                  }? Later days move up.`
                : `Delete Day ${confirmDeleteDay.day_number}? Later days move up.`}
            </p>
            <div className="flex justify-end gap-2">
              <Button
                type="button"
                variant="secondary"
                size="sm"
                disabled={saving}
                onClick={() => setConfirmDeleteDay(null)}
              >
                Cancel
              </Button>
              <Button
                type="button"
                variant="danger"
                size="sm"
                loading={saving}
                onClick={async () => {
                  const target = confirmDeleteDay;
                  setConfirmDeleteDay(null);
                  await runWrite(() =>
                    deleteDay(trip.id, target.id, trip.updated_at)
                  );
                }}
              >
                Delete day
              </Button>
            </div>
          </div>
        </dialog>
      )}
    </div>
  );
}
