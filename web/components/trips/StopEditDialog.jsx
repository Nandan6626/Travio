"use client";

import { useEffect, useId, useRef, useState } from "react";
import Button from "@/components/ui/Button";
import Input from "@/components/ui/Input";
import { parseDuration } from "@/lib/tripEdit";

export default function StopEditDialog({
  open,
  stop,
  saving = false,
  onSave,
  onClose,
}) {
  const dialogRef = useRef(null);
  const titleId = useId();
  const notesId = useId();

  const [name, setName] = useState(stop?.name || "");
  const [durationInput, setDurationInput] = useState(
    stop?.duration_min !== null && stop?.duration_min !== undefined
      ? String(stop.duration_min)
      : "60"
  );
  const [costInput, setCostInput] = useState(
    stop?.cost_estimate !== null && stop?.cost_estimate !== undefined
      ? String(stop.cost_estimate)
      : ""
  );
  const [notes, setNotes] = useState(stop?.notes || "");
  const [errorMsg, setErrorMsg] = useState("");

  useEffect(() => {
    const dialog = dialogRef.current;
    if (!dialog) return;

    if (open && stop) {
      const syncTimer = setTimeout(() => {
        setName(stop.name || "");
        setDurationInput(
          stop.duration_min !== null && stop.duration_min !== undefined
            ? String(stop.duration_min)
            : ""
        );
        setCostInput(
          stop.cost_estimate !== null && stop.cost_estimate !== undefined
            ? String(stop.cost_estimate)
            : ""
        );
        setNotes(stop.notes || "");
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
  }, [open, stop]);

  function handleClose() {
    if (saving) return;
    onClose?.();
  }

  function handleSubmit(event) {
    event.preventDefault();
    if (saving || !stop) return;

    const cleanName = name.trim();
    if (!cleanName) {
      setErrorMsg("Enter a stop name.");
      return;
    }

    let durationMin = null;
    if (durationInput.trim()) {
      durationMin = parseDuration(durationInput);
      if (durationMin === null) {
        setErrorMsg("Enter duration as minutes (e.g. 90) or hours (e.g. 1h 30m).");
        return;
      }
    }

    let costEstimate = null;
    if (costInput.trim()) {
      const parsedCost = Number(costInput);
      if (!Number.isFinite(parsedCost) || parsedCost < 0) {
        setErrorMsg("Cost estimate must be 0 or higher.");
        return;
      }
      costEstimate = parsedCost;
    }

    setErrorMsg("");
    onSave?.(stop.id, {
      name: cleanName,
      duration_min: durationMin,
      cost_estimate: costEstimate,
      notes: notes.trim() || null,
    });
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
      className="m-auto w-[calc(100%-2rem)] max-w-md rounded-card border border-border bg-surface p-6 text-text shadow-xl backdrop:bg-black/50"
    >
      <form onSubmit={handleSubmit} className="space-y-4">
        <h2 id={titleId} className="font-heading text-lg font-bold text-text">
          Edit stop
        </h2>

        {errorMsg && (
          <p
            role="alert"
            className="rounded-card border border-danger/40 bg-danger/10 px-3 py-2 text-sm text-[var(--danger-text)]"
          >
            {errorMsg}
          </p>
        )}

        <Input
          label="Stop name"
          maxLength={200}
          value={name}
          disabled={saving}
          onChange={(e) => setName(e.target.value)}
        />

        <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
          <Input
            label="Duration (e.g. 90 or 1h 30m)"
            value={durationInput}
            disabled={saving}
            onChange={(e) => setDurationInput(e.target.value)}
            placeholder="60"
          />
          <Input
            label="Cost per person (INR)"
            type="number"
            min={0}
            step="any"
            value={costInput}
            disabled={saving}
            onChange={(e) => setCostInput(e.target.value)}
            placeholder="0"
          />
        </div>

        <div className="space-y-1.5">
          <label
            htmlFor={notesId}
            className="block font-heading text-sm font-medium text-text"
          >
            Notes
          </label>
          <textarea
            id={notesId}
            rows={3}
            maxLength={500}
            value={notes}
            disabled={saving}
            onChange={(e) => setNotes(e.target.value)}
            placeholder="Tips, booking reference, what to order…"
            className="w-full rounded-card border border-border bg-surface px-3.5 py-2 text-sm text-text placeholder:text-text-muted/80 focus:border-accent focus:outline-none disabled:opacity-60"
          />
        </div>

        <div className="flex justify-end gap-2 pt-1">
          <Button
            type="button"
            variant="secondary"
            size="md"
            disabled={saving}
            onClick={handleClose}
          >
            Cancel
          </Button>
          <Button type="submit" variant="primary" size="md" loading={saving}>
            Save
          </Button>
        </div>
      </form>
    </dialog>
  );
}
