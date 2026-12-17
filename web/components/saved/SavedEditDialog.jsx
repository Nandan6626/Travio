"use client";

import { useEffect, useRef, useState } from "react";
import Button from "@/components/ui/Button";
import Input from "@/components/ui/Input";

function SavedEditDialogInner({
  item,
  collections = [],
  saving = false,
  onSave,
  onClose,
}) {
  const dialogRef = useRef(null);
  const [collection, setCollection] = useState(item.collection || "");
  const [note, setNote] = useState(item.note || "");

  useEffect(() => {
    const el = dialogRef.current;
    if (el && !el.open && typeof el.showModal === "function") {
      el.showModal();
    }
  }, []);

  async function handleSubmit(e) {
    e.preventDefault();
    await onSave?.(item.id, {
      collection: collection.trim() || null,
      note: note.trim() || null,
    });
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
      aria-labelledby="saved-edit-title"
      className="m-auto w-full max-w-md rounded-card border border-border bg-surface p-0 text-text shadow-lg backdrop:bg-black/45"
    >
      <form onSubmit={handleSubmit} className="space-y-4 p-5">
        <div className="flex items-start justify-between gap-3">
          <div>
            <h2
              id="saved-edit-title"
              className="font-heading text-lg font-extrabold text-text"
            >
              Edit saved place
            </h2>
            <p className="mt-0.5 text-xs text-text-muted">{item.name}</p>
          </div>
          <button
            type="button"
            onClick={() => onClose?.()}
            className="rounded-card px-2 py-1 text-xs font-medium text-text-muted hover:bg-border/30"
          >
            Close
          </button>
        </div>

        <div className="space-y-2">
          <Input
            id="saved-edit-collection"
            label="Collection (optional)"
            placeholder="e.g. Goa cafes, Heritage"
            maxLength={60}
            value={collection}
            onChange={(e) => setCollection(e.target.value)}
          />
          {collections.length > 0 && (
            <div className="flex flex-wrap gap-1.5">
              {collections.map((col) => (
                <button
                  key={col.name}
                  type="button"
                  onClick={() => setCollection(col.name)}
                  className="rounded-pill border border-border bg-bg px-2.5 py-1 text-xs font-medium text-text-muted hover:border-accent hover:text-text"
                >
                  {col.name}
                </button>
              ))}
              {collection && (
                <button
                  type="button"
                  onClick={() => setCollection("")}
                  className="rounded-pill border border-border px-2.5 py-1 text-xs font-medium text-text-muted hover:text-text"
                >
                  Clear
                </button>
              )}
            </div>
          )}
        </div>

        <div className="space-y-1.5">
          <label
            htmlFor="saved-edit-note"
            className="block font-heading text-xs font-semibold text-text"
          >
            Note (optional)
          </label>
          <textarea
            id="saved-edit-note"
            rows={3}
            maxLength={500}
            value={note}
            onChange={(e) => setNote(e.target.value)}
            placeholder="Why you want to visit, dish to order, opening hours..."
            className="w-full rounded-card border border-border bg-surface px-3.5 py-2.5 text-sm text-text placeholder:text-text-muted/70 focus:border-accent focus:outline-none"
          />
        </div>

        <div className="flex justify-end gap-2 pt-1">
          <Button
            type="button"
            variant="secondary"
            size="md"
            onClick={() => onClose?.()}
          >
            Cancel
          </Button>
          <Button type="submit" variant="primary" size="md" loading={saving}>
            Save changes
          </Button>
        </div>
      </form>
    </dialog>
  );
}

export default function SavedEditDialog({
  open,
  item,
  collections = [],
  saving = false,
  onSave,
  onClose,
}) {
  if (!open || !item) return null;
  return (
    <SavedEditDialogInner
      key={item.id}
      item={item}
      collections={collections}
      saving={saving}
      onSave={onSave}
      onClose={onClose}
    />
  );
}
