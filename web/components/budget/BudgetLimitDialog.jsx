"use client";

import { useEffect, useId, useRef, useState } from "react";
import { Close } from "@/components/icons/Icons";
import Button from "@/components/ui/Button";
import Input from "@/components/ui/Input";

export default function BudgetLimitDialog({
  open,
  currentLimit = null,
  currency = "INR",
  saving = false,
  onSave,
  onClose,
}) {
  const dialogRef = useRef(null);
  const titleId = useId();
  const [value, setValue] = useState("");
  const [error, setError] = useState("");

  useEffect(() => {
    const dialog = dialogRef.current;
    if (!dialog) return;

    if (open) {
      const t = setTimeout(() => {
        setValue(
          currentLimit !== null && currentLimit !== undefined
            ? String(currentLimit)
            : ""
        );
        setError("");
      }, 0);
      if (!dialog.open) {
        dialog.showModal();
      }
      return () => clearTimeout(t);
    }

    if (dialog.open) {
      dialog.close();
    }
  }, [open, currentLimit]);

  function handleSubmit(e) {
    e.preventDefault();
    setError("");
    const trimmed = value.trim();
    if (!trimmed) {
      onSave?.(null);
      return;
    }
    const num = Number(trimmed);
    if (!Number.isFinite(num) || num < 0) {
      setError("Enter a valid non-negative budget target.");
      return;
    }
    onSave?.(Math.round(num * 100) / 100);
  }

  return (
    <dialog
      ref={dialogRef}
      aria-labelledby={titleId}
      onClose={() => onClose?.()}
      className="m-auto w-full max-w-sm rounded-card border border-border bg-surface p-0 text-text shadow-xl backdrop:bg-black/50"
    >
      <div className="flex items-center justify-between border-b border-border px-5 py-4">
        <h2 id={titleId} className="font-heading text-base font-bold text-text">
          Set budget target ({currency})
        </h2>
        <button
          type="button"
          aria-label="Close budget target dialog"
          onClick={() => onClose?.()}
          className="inline-flex h-9 w-9 cursor-pointer items-center justify-center rounded-card text-text-muted hover:bg-bg hover:text-text"
        >
          <Close className="h-4 w-4" />
        </button>
      </div>

      <form onSubmit={handleSubmit} className="space-y-4 p-5">
        <Input
          label={`Target budget (${currency})`}
          type="number"
          inputMode="decimal"
          min="0"
          step="1"
          value={value}
          placeholder="e.g. 20000"
          hint="Compare planned estimates, saved bookings, and expenses against this target."
          onChange={(e) => setValue(e.target.value)}
        />

        {error && (
          <p role="alert" className="text-xs font-medium text-[var(--danger-text)]">
            {error}
          </p>
        )}

        <div className="flex flex-wrap items-center justify-between gap-2 pt-1">
          {currentLimit !== null && currentLimit !== undefined ? (
            <Button
              type="button"
              variant="ghost"
              size="sm"
              disabled={saving}
              onClick={() => onSave?.(null)}
            >
              Remove target
            </Button>
          ) : (
            <span />
          )}

          <div className="flex items-center gap-2">
            <Button type="button" variant="ghost" onClick={() => onClose?.()}>
              Cancel
            </Button>
            <Button type="submit" loading={saving}>
              Save
            </Button>
          </div>
        </div>
      </form>
    </dialog>
  );
}
