"use client";

import { useEffect, useRef, useState } from "react";
import { useRouter } from "next/navigation";
import { useToast } from "@/components/feedback/ToastProvider";
import Button from "@/components/ui/Button";
import { removeOrLeaveMember } from "@/lib/api/members";
import { inviteErrorMessage } from "@/lib/invite";

function LeaveTripDialogInner({ tripId, userId, tripTitle, onClose }) {
  const dialogRef = useRef(null);
  const router = useRouter();
  const { showToast } = useToast();
  const [leaving, setLeaving] = useState(false);
  const [error, setError] = useState("");

  useEffect(() => {
    const el = dialogRef.current;
    if (el && !el.open && typeof el.showModal === "function") {
      el.showModal();
    }
  }, []);

  async function handleConfirm() {
    if (leaving) return;
    setLeaving(true);
    setError("");
    try {
      await removeOrLeaveMember(tripId, userId);
      onClose?.();
      showToast({ type: "info", message: "You left the trip" });
      router.replace("/trips");
    } catch (err) {
      setError(inviteErrorMessage(err));
      setLeaving(false);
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
      aria-labelledby="leave-trip-title"
      className="m-auto w-full max-w-sm rounded-card border border-border bg-surface p-0 text-text shadow-lg backdrop:bg-black/45"
    >
      <div className="space-y-4 p-5">
        <h3
          id="leave-trip-title"
          className="font-heading text-base font-extrabold text-text"
        >
          Leave &ldquo;{tripTitle}&rdquo;?
        </h3>
        <p className="text-sm text-text-muted">
          You will lose access straight away unless the owner sends you a new
          invite link.
        </p>

        {error && (
          <div
            role="alert"
            className="rounded-card border border-danger/40 bg-danger/10 px-3 py-2 text-xs text-[var(--danger-text)]"
          >
            {error}
          </div>
        )}

        <div className="flex justify-end gap-2">
          <Button
            type="button"
            variant="secondary"
            size="sm"
            disabled={leaving}
            onClick={onClose}
          >
            Cancel
          </Button>
          <Button
            type="button"
            variant="danger"
            size="sm"
            loading={leaving}
            onClick={handleConfirm}
          >
            Leave trip
          </Button>
        </div>
      </div>
    </dialog>
  );
}

export default function LeaveTripDialog({ open, tripId, userId, tripTitle, onClose }) {
  if (!open || !userId) return null;
  return (
    <LeaveTripDialogInner
      tripId={tripId}
      userId={userId}
      tripTitle={tripTitle}
      onClose={onClose}
    />
  );
}
