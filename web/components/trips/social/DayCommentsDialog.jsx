"use client";

import { useEffect, useRef } from "react";
import CommentThread from "@/components/trips/social/CommentThread";

function DayCommentsDialogInner({ tripId, day, onAfterChange, onClose }) {
  const dialogRef = useRef(null);

  useEffect(() => {
    const el = dialogRef.current;
    if (el && !el.open && typeof el.showModal === "function") {
      el.showModal();
    }
  }, []);

  const title = day?.title
    ? `Day ${day.day_number}: ${day.title}`
    : `Day ${day.day_number} comments`;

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
      aria-labelledby="day-comments-title"
      className="m-0 h-[100dvh] max-h-[100dvh] w-full max-w-none border-border bg-surface p-0 text-text shadow-xl backdrop:bg-black/45 md:ml-auto md:max-w-lg md:border-l"
    >
      <div className="flex h-full flex-col p-4 sm:p-5">
        <div className="flex items-start justify-between gap-3 border-b border-border pb-3">
          <div>
            <p className="font-heading text-xs font-bold uppercase tracking-wide text-text-muted">
              Day discussion
            </p>
            <h2
              id="day-comments-title"
              className="font-heading text-lg font-extrabold text-text"
            >
              {title}
            </h2>
          </div>
          <button
            type="button"
            onClick={onClose}
            className="min-h-[38px] cursor-pointer rounded-card px-3 py-1.5 text-xs font-semibold text-text-muted hover:bg-border/30 hover:text-text"
          >
            Close
          </button>
        </div>

        <div className="mt-3 flex min-h-0 flex-1 flex-col">
          <CommentThread
            tripId={tripId}
            dayId={day.id}
            pollEnabled={true}
            maxHeightClass="h-full"
            onAfterChange={onAfterChange}
          />
        </div>
      </div>
    </dialog>
  );
}

export default function DayCommentsDialog({
  open,
  tripId,
  day,
  onAfterChange,
  onClose,
}) {
  if (!open || !day) return null;
  return (
    <DayCommentsDialogInner
      key={day.id}
      tripId={tripId}
      day={day}
      onAfterChange={onAfterChange}
      onClose={onClose}
    />
  );
}
