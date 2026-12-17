"use client";

import { useEffect, useId, useMemo, useRef, useState } from "react";
import { Close } from "@/components/icons/Icons";
import Button from "@/components/ui/Button";
import Input from "@/components/ui/Input";
import {
  BUDGET_CATEGORIES,
  COMMON_CURRENCIES,
  expenseDefaults,
} from "@/lib/budget";

export default function ExpenseDialog({
  open,
  trip,
  members = [],
  editingExpense = null,
  saving = false,
  onSubmit,
  onClose,
}) {
  const dialogRef = useRef(null);
  const titleId = useId();
  const catId = useId();
  const curId = useId();
  const daySelectId = useId();
  const stopSelectId = useId();
  const paidById = useId();
  const notesId = useId();

  const [title, setTitle] = useState("");
  const [category, setCategory] = useState("food");
  const [amount, setAmount] = useState("");
  const [currency, setCurrency] = useState("INR");
  const [spentOn, setSpentOn] = useState("");
  const [dayId, setDayId] = useState("");
  const [itemId, setItemId] = useState("");
  const [paidBy, setPaidBy] = useState("");
  const [notes, setNotes] = useState("");
  const [error, setError] = useState("");

  const days = useMemo(
    () => (Array.isArray(trip?.days) ? trip.days : []),
    [trip]
  );

  const selectedDayStops = useMemo(() => {
    if (!dayId) return [];
    const found = days.find((d) => d.id === dayId);
    return Array.isArray(found?.items) ? found.items : [];
  }, [days, dayId]);

  const currencyOptions = useMemo(() => {
    const tripCur = (trip?.currency || "INR").toUpperCase();
    return COMMON_CURRENCIES.includes(tripCur)
      ? COMMON_CURRENCIES
      : [tripCur, ...COMMON_CURRENCIES];
  }, [trip]);

  useEffect(() => {
    const dialog = dialogRef.current;
    if (!dialog) return;

    if (open) {
      const t = setTimeout(() => {
        if (editingExpense) {
          setTitle(editingExpense.title || "");
          setCategory(editingExpense.category || "food");
          setAmount(
            editingExpense.amount !== null && editingExpense.amount !== undefined
              ? String(editingExpense.amount)
              : ""
          );
          setCurrency(editingExpense.currency || trip?.currency || "INR");
          setSpentOn(editingExpense.spent_on || "");
          setDayId(editingExpense.day_id || "");
          setItemId(editingExpense.item_id || "");
          setPaidBy(editingExpense.paid_by || "");
          setNotes(editingExpense.notes || "");
        } else {
          const defs = expenseDefaults(trip);
          setTitle("");
          setCategory(defs.category);
          setAmount("");
          setCurrency(defs.currency);
          setSpentOn(defs.spentOn);
          setDayId("");
          setItemId("");
          setPaidBy("");
          setNotes("");
        }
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
  }, [open, editingExpense, trip]);

  function handleDayChange(nextDayId) {
    setDayId(nextDayId);
    setItemId("");
    if (nextDayId && !spentOn) {
      const found = days.find((d) => d.id === nextDayId);
      if (found?.date) setSpentOn(found.date);
    }
  }

  function handleSubmit(e) {
    e.preventDefault();
    setError("");

    const cleanTitle = title.trim();
    if (!cleanTitle) {
      setError("Enter a short title for this expense.");
      return;
    }
    const parsedAmount = Number(amount);
    if (!Number.isFinite(parsedAmount) || parsedAmount <= 0) {
      setError("Enter an amount greater than 0.");
      return;
    }
    if (parsedAmount > 10000000) {
      setError("Amount cannot exceed 10,000,000.");
      return;
    }
    const cleanCurrency = currency.trim().toUpperCase();
    if (!/^[A-Z]{3}$/.test(cleanCurrency)) {
      setError("Choose a valid 3-letter currency code.");
      return;
    }

    onSubmit?.(
      {
        title: cleanTitle,
        category,
        amount: Math.round(parsedAmount * 100) / 100,
        currency: cleanCurrency,
        spent_on: spentOn || null,
        day_id: dayId || null,
        item_id: itemId || null,
        paid_by: paidBy || null,
        notes: notes.trim() || null,
      },
      editingExpense?.id || null
    );
  }

  return (
    <dialog
      ref={dialogRef}
      aria-labelledby={titleId}
      onClose={() => onClose?.()}
      className="m-auto w-full max-w-lg rounded-card border border-border bg-surface p-0 text-text shadow-xl backdrop:bg-black/50"
    >
      <div className="flex items-center justify-between border-b border-border px-5 py-4">
        <h2 id={titleId} className="font-heading text-base font-bold text-text">
          {editingExpense ? "Edit expense" : "Add expense"}
        </h2>
        <button
          type="button"
          aria-label="Close expense dialog"
          onClick={() => onClose?.()}
          className="inline-flex h-9 w-9 cursor-pointer items-center justify-center rounded-card text-text-muted hover:bg-bg hover:text-text"
        >
          <Close className="h-4 w-4" />
        </button>
      </div>

      <form onSubmit={handleSubmit} className="max-h-[75dvh] space-y-3 overflow-y-auto p-5">
        <Input
          label="What did you pay for?"
          required
          maxLength={120}
          value={title}
          placeholder="e.g. Seafood lunch at Baga, airport taxi"
          onChange={(e) => setTitle(e.target.value)}
        />

        <div className="grid grid-cols-1 gap-3 sm:grid-cols-3">
          <div className="flex flex-col gap-1.5">
            <label htmlFor={catId} className="font-heading text-xs font-semibold text-text">
              Category
            </label>
            <select
              id={catId}
              value={category}
              onChange={(e) => setCategory(e.target.value)}
              className="min-h-[42px] rounded-input border border-border bg-bg px-3 py-2 text-sm text-text focus:border-primary focus:outline-none"
            >
              {BUDGET_CATEGORIES.map((c) => (
                <option key={c.key} value={c.key}>
                  {c.label}
                </option>
              ))}
            </select>
          </div>

          <Input
            label="Amount"
            type="number"
            inputMode="decimal"
            min="0.01"
            step="0.01"
            required
            value={amount}
            placeholder="450"
            onChange={(e) => setAmount(e.target.value)}
          />

          <div className="flex flex-col gap-1.5">
            <label htmlFor={curId} className="font-heading text-xs font-semibold text-text">
              Currency
            </label>
            <select
              id={curId}
              value={currency}
              onChange={(e) => setCurrency(e.target.value)}
              className="min-h-[42px] rounded-input border border-border bg-bg px-3 py-2 text-sm text-text focus:border-primary focus:outline-none"
            >
              {currencyOptions.map((code) => (
                <option key={code} value={code}>
                  {code}
                </option>
              ))}
            </select>
          </div>
        </div>

        <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
          <Input
            label="Date (optional)"
            type="date"
            value={spentOn}
            onChange={(e) => setSpentOn(e.target.value)}
          />

          <div className="flex flex-col gap-1.5">
            <label htmlFor={paidById} className="font-heading text-xs font-semibold text-text">
              Paid by (optional)
            </label>
            <select
              id={paidById}
              value={paidBy}
              onChange={(e) => setPaidBy(e.target.value)}
              className="min-h-[42px] rounded-input border border-border bg-bg px-3 py-2 text-sm text-text focus:border-primary focus:outline-none"
            >
              <option value="">Someone</option>
              {members.map((m) => (
                <option key={m.user_id} value={m.user_id}>
                  {m.display_name}
                </option>
              ))}
            </select>
          </div>
        </div>

        {days.length > 0 && (
          <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
            <div className="flex flex-col gap-1.5">
              <label htmlFor={daySelectId} className="font-heading text-xs font-semibold text-text">
                Trip day (optional)
              </label>
              <select
                id={daySelectId}
                value={dayId}
                onChange={(e) => handleDayChange(e.target.value)}
                className="min-h-[42px] rounded-input border border-border bg-bg px-3 py-2 text-sm text-text focus:border-primary focus:outline-none"
              >
                <option value="">Whole trip (no day)</option>
                {days.map((d) => (
                  <option key={d.id} value={d.id}>
                    Day {d.day_number}{d.title ? ` — ${d.title}` : ""}
                  </option>
                ))}
              </select>
            </div>

            {selectedDayStops.length > 0 && (
              <div className="flex flex-col gap-1.5">
                <label htmlFor={stopSelectId} className="font-heading text-xs font-semibold text-text">
                  Stop (optional)
                </label>
                <select
                  id={stopSelectId}
                  value={itemId}
                  onChange={(e) => setItemId(e.target.value)}
                  className="min-h-[42px] rounded-input border border-border bg-bg px-3 py-2 text-sm text-text focus:border-primary focus:outline-none"
                >
                  <option value="">No specific stop</option>
                  {selectedDayStops.map((stop) => (
                    <option key={stop.id} value={stop.id}>
                      {stop.name}
                    </option>
                  ))}
                </select>
              </div>
            )}
          </div>
        )}

        <div className="flex flex-col gap-1.5">
          <label htmlFor={notesId} className="font-heading text-xs font-semibold text-text">
            Notes (optional)
          </label>
          <textarea
            id={notesId}
            rows={2}
            maxLength={500}
            value={notes}
            placeholder="Receipt note, tip, or details…"
            onChange={(e) => setNotes(e.target.value)}
            className="w-full rounded-input border border-border bg-bg px-3 py-2 text-sm text-text placeholder:text-text-muted/70 focus:border-primary focus:outline-none"
          />
        </div>

        {error && (
          <p role="alert" className="text-xs font-medium text-[var(--danger-text)]">
            {error}
          </p>
        )}

        <div className="flex justify-end gap-2 pt-2">
          <Button type="button" variant="ghost" onClick={() => onClose?.()}>
            Cancel
          </Button>
          <Button type="submit" loading={saving}>
            {editingExpense ? "Save changes" : "Add expense"}
          </Button>
        </div>
      </form>
    </dialog>
  );
}
