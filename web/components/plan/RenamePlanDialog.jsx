"use client";

import { useEffect, useId, useRef, useState } from "react";
import { useSWRConfig } from "swr";
import { useToast } from "@/components/feedback/ToastProvider";
import Button from "@/components/ui/Button";
import Input from "@/components/ui/Input";
import { renamePlan } from "@/lib/api/plan";
import { planErrorMessage } from "@/lib/plan";

export default function RenamePlanDialog({
  open,
  session,
  onClose,
  onRenamed,
  returnFocusRef,
}) {
  const { mutate } = useSWRConfig();
  const { showToast } = useToast();
  const dialogRef = useRef(null);
  const titleId = useId();
  const [title, setTitle] = useState(session?.title || "");
  const [saving, setSaving] = useState(false);
  const [errorMsg, setErrorMsg] = useState("");

  useEffect(() => {
    const dialog = dialogRef.current;
    if (!dialog) return;

    if (open) {
      const syncTimer = setTimeout(() => {
        setTitle(session?.title || "");
        setErrorMsg("");
      }, 0);
      if (!dialog.open) {
        dialog.showModal();
      }
      return () => clearTimeout(syncTimer);
    }

    if (dialog.open) {
      dialog.close();
    }
  }, [open, session?.title]);

  function handleClose() {
    if (saving) return;
    onClose?.();
    requestAnimationFrame(() => {
      returnFocusRef?.current?.focus();
    });
  }

  async function handleSubmit(event) {
    event.preventDefault();
    if (saving || !session?.id) return;
    const cleaned = title.trim();
    if (!cleaned) {
      setErrorMsg("Enter a title for this plan.");
      return;
    }

    setSaving(true);
    setErrorMsg("");
    try {
      await renamePlan(session.id, cleaned);
      await mutate((key) => typeof key === "string" && key.startsWith("/plan/sessions"));
      showToast({ type: "success", message: "Renamed" });
      onRenamed?.();
      onClose?.();
    } catch (err) {
      setErrorMsg(planErrorMessage(err));
    } finally {
      setSaving(false);
    }
  }

  return (
    <dialog
      ref={dialogRef}
      aria-labelledby={titleId}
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
      <form onSubmit={handleSubmit} className="space-y-4">
        <h2 id={titleId} className="font-heading text-lg font-bold text-text">
          Rename plan
        </h2>

        <Input
          label="Plan title"
          maxLength={120}
          value={title}
          disabled={saving}
          error={errorMsg || undefined}
          onChange={(e) => setTitle(e.target.value)}
        />

        <div className="flex justify-end gap-2">
          <Button
            type="button"
            variant="secondary"
            size="md"
            disabled={saving}
            onClick={handleClose}
          >
            Cancel
          </Button>
          <Button
            type="submit"
            variant="primary"
            size="md"
            loading={saving}
            disabled={!title.trim()}
          >
            Save
          </Button>
        </div>
      </form>
    </dialog>
  );
}
