"use client";

import { useEffect, useRef, useState } from "react";
import Button from "@/components/ui/Button";
import Input from "@/components/ui/Input";
import { useSavedCollections } from "@/components/saved/useSavedPlaces";

function SaveToCollectionDialogInner({
  placeName = "",
  currentCollection = null,
  onSelectCollection,
  onClose,
}) {
  const dialogRef = useRef(null);
  const { data } = useSavedCollections();
  const existingCollections = data?.collections ?? [];

  const [newName, setNewName] = useState("");
  const [saving, setSaving] = useState(false);

  useEffect(() => {
    const el = dialogRef.current;
    if (el && !el.open && typeof el.showModal === "function") {
      el.showModal();
    }
  }, []);

  async function handleChoose(name) {
    if (saving) return;
    setSaving(true);
    try {
      await onSelectCollection?.(name);
      onClose?.();
    } finally {
      setSaving(false);
    }
  }

  async function handleCreateSubmit(e) {
    e.preventDefault();
    const cleaned = newName.trim();
    if (!cleaned) return;
    await handleChoose(cleaned);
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
      aria-labelledby="save-collection-title"
      className="m-auto w-full max-w-sm rounded-card border border-border bg-surface p-0 text-text shadow-lg backdrop:bg-black/45"
    >
      <div className="space-y-4 p-5">
        <div className="flex items-start justify-between gap-3">
          <div>
            <h2
              id="save-collection-title"
              className="font-heading text-base font-extrabold text-text"
            >
              Add to collection
            </h2>
            {placeName && (
              <p className="mt-0.5 text-xs text-text-muted">{placeName}</p>
            )}
          </div>
          <button
            type="button"
            onClick={() => onClose?.()}
            className="rounded-card px-2 py-1 text-xs font-medium text-text-muted hover:bg-border/30"
          >
            Close
          </button>
        </div>

        {existingCollections.length > 0 && (
          <div className="space-y-1.5">
            <p className="text-xs font-semibold uppercase tracking-wide text-text-muted">
              Your collections
            </p>
            <div className="flex flex-wrap gap-1.5">
              {existingCollections.map((col) => {
                const isSelected = currentCollection === col.name;
                return (
                  <button
                    key={col.name}
                    type="button"
                    disabled={saving}
                    onClick={() => handleChoose(col.name)}
                    className={`rounded-pill border px-3 py-1.5 text-xs font-medium transition-colors ${
                      isSelected
                        ? "border-accent bg-accent/15 text-accent"
                        : "border-border bg-bg text-text hover:border-accent"
                    }`}
                  >
                    {col.name} ({col.count})
                  </button>
                );
              })}
            </div>
          </div>
        )}

        <form onSubmit={handleCreateSubmit} className="space-y-2.5">
          <Input
            id="new-collection-name"
            label="New or custom collection"
            placeholder="e.g. Goa cafes, Sunset spots"
            value={newName}
            maxLength={60}
            onChange={(e) => setNewName(e.target.value)}
          />
          <div className="flex justify-end gap-2">
            <Button
              type="button"
              variant="secondary"
              size="sm"
              onClick={() => onClose?.()}
            >
              Cancel
            </Button>
            <Button
              type="submit"
              variant="primary"
              size="sm"
              loading={saving}
              disabled={!newName.trim()}
            >
              Save to collection
            </Button>
          </div>
        </form>
      </div>
    </dialog>
  );
}

export default function SaveToCollectionPopover({
  open,
  placeName = "",
  currentCollection = null,
  onSelectCollection,
  onClose,
}) {
  if (!open) return null;
  return (
    <SaveToCollectionDialogInner
      key={placeName}
      placeName={placeName}
      currentCollection={currentCollection}
      onSelectCollection={onSelectCollection}
      onClose={onClose}
    />
  );
}
