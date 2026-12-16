"use client";

import { useEffect, useRef, useState } from "react";
import { useRouter } from "next/navigation";
import { useSWRConfig } from "swr";
import { useToast } from "@/components/feedback/ToastProvider";
import Button from "@/components/ui/Button";
import { deletePlan } from "@/lib/api/plan";
import { planErrorMessage } from "@/lib/plan";

export default function DeletePlanDialog({
  open,
  sessionId,
  redirectTo = "/plan",
  onDeleted,
  onClose,
  returnFocusRef,
}) {
  const router = useRouter();
  const { mutate } = useSWRConfig();
  const { showToast } = useToast();
  const dialogRef = useRef(null);
  const [deleting, setDeleting] = useState(false);

  useEffect(() => {
    const dialog = dialogRef.current;
    if (!dialog) return;

    if (open) {
      if (!dialog.open) {
        dialog.showModal();
      }
    } else if (dialog.open) {
      dialog.close();
    }
  }, [open]);

  function handleClose() {
    if (deleting) return;
    onClose?.();
    requestAnimationFrame(() => {
      returnFocusRef?.current?.focus();
    });
  }

  async function handleConfirmDelete() {
    if (deleting) return;
    setDeleting(true);
    try {
      await deletePlan(sessionId);
      showToast({ type: "success", message: "Plan deleted" });
      await Promise.all([
        mutate((key) => typeof key === "string" && key.startsWith("/plan/sessions")),
        mutate((key) => typeof key === "string" && key.startsWith("/trips")),
      ]);
      onDeleted?.();
      if (redirectTo) {
        router.replace(redirectTo);
      } else {
        setDeleting(false);
        onClose?.();
      }
    } catch (err) {
      showToast({ type: "error", message: planErrorMessage(err) });
      setDeleting(false);
    }
  }

  return (
    <dialog
      ref={dialogRef}
      aria-labelledby="delete-plan-title"
      onCancel={(e) => {
        e.preventDefault();
        handleClose();
      }}
      onClick={(e) => {
        if (e.target === dialogRef.current) {
          handleClose();
        }
      }}
      className="m-auto w-[calc(100%-2rem)] max-w-sm rounded-card border border-border bg-surface p-6 text-text shadow-xl backdrop:bg-black/50"
    >
      <div className="space-y-4">
        <div className="space-y-1.5">
          <h2 id="delete-plan-title" className="font-heading text-lg font-bold text-text">
            Delete plan
          </h2>
          <p className="text-sm text-text-muted">
            Delete this plan? This can&apos;t be undone.
          </p>
        </div>

        <div className="flex justify-end gap-2">
          <Button
            type="button"
            variant="secondary"
            size="md"
            disabled={deleting}
            onClick={handleClose}
          >
            Cancel
          </Button>
          <Button
            type="button"
            variant="danger"
            size="md"
            loading={deleting}
            onClick={handleConfirmDelete}
          >
            Delete
          </Button>
        </div>
      </div>
    </dialog>
  );
}
