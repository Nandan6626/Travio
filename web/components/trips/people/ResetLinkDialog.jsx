"use client";

import { useEffect, useRef } from "react";
import Button from "@/components/ui/Button";

function ResetLinkDialogInner({ busy, onConfirm, onClose }) {
  const dialogRef = useRef(null);

  useEffect(() => {
    const el = dialogRef.current;
    if (el && !el.open && typeof el.showModal === "function") {
      el.showModal();
    }
  }, []);

  return (
    <dialog
      ref={dialogRef}
      onCancel={(e) => {
        e.preventDefault();
        if (!busy) onClose?.();
      }}
      onClick={(e) => {
        if (e.target === dialogRef.current && !busy) onClose?.();
      }}
      aria-labelledby="reset-share-link-title"
      className="m-auto w-full max-w-sm rounded-card border border-border bg-surface p-0 text-text shadow-lg backdrop:bg-black/45"
    >
      <div className="space-y-4 p-5">
        <h3
          id="reset-share-link-title"
          className="font-heading text-base font-extrabold text-text"
        >
          Generate a new public link?
        </h3>
        <p className="text-sm text-text-muted">
          The current public link will stop working straight away. Anyone with
          the old link will see a not-found page.
        </p>
        <div className="flex justify-end gap-2">
          <Button
            type="button"
            variant="secondary"
            size="sm"
            disabled={busy}
            onClick={onClose}
          >
            Cancel
          </Button>
          <Button
            type="button"
            variant="danger"
            size="sm"
            loading={busy}
            onClick={onConfirm}
          >
            Reset link
          </Button>
        </div>
      </div>
    </dialog>
  );
}

export default function ResetLinkDialog({ open, busy, onConfirm, onClose }) {
  if (!open) return null;
  return (
    <ResetLinkDialogInner busy={busy} onConfirm={onConfirm} onClose={onClose} />
  );
}
