"use client";

import { useMemo, useState } from "react";
import SaveToCollectionPopover from "@/components/saved/SaveToCollectionPopover";
import { useSavedPlaces } from "@/components/saved/useSavedPlaces";
import { cn } from "@/lib/cn";

const EMPTY_ITEMS = [];

export default function HeartButton({
  item,
  source = "explore",
  city = null,
  savedLookup = null,
  variant = "icon",
  className = "",
}) {
  const lookupList = useMemo(() => {
    if (savedLookup || !item) return EMPTY_ITEMS;
    const normalized =
      source === "explore" && !item.place_id && item.id
        ? { ...item, place_id: item.id }
        : item;
    return [normalized];
  }, [savedLookup, item, source]);

  const fallbackLookup = useSavedPlaces(lookupList);
  const activeLookup = savedLookup || fallbackLookup;

  const keyItem = useMemo(() => {
    if (!item) return null;
    if (source === "explore" && !item.place_id && item.id) {
      return { ...item, place_id: item.id };
    }
    return item;
  }, [item, source]);

  const saved = activeLookup.isSaved(keyItem);

  const [busy, setBusy] = useState(false);
  const [popping, setPopping] = useState(false);
  const [savedRecord, setSavedRecord] = useState(null);
  const [collectionOpen, setCollectionOpen] = useState(false);

  if (!item || typeof item.lat !== "number" || typeof item.lon !== "number") {
    return null;
  }

  async function handleClick(e) {
    e.preventDefault();
    e.stopPropagation();
    if (busy) return;
    setBusy(true);
    if (!saved) {
      setPopping(true);
      setTimeout(() => setPopping(false), 260);
    }
    try {
      await activeLookup.toggleSave({
        item,
        source,
        city,
        onSavedAction: (record) => {
          setSavedRecord(record);
          setCollectionOpen(true);
        },
      });
    } finally {
      setBusy(false);
    }
  }

  const label = saved
    ? `Remove ${item.name} from saved`
    : `Save ${item.name}`;

  const heartSvg = (
    <svg
      aria-hidden="true"
      viewBox="0 0 24 24"
      className={cn(
        "h-5 w-5 transition-transform duration-200",
        popping && "motion-safe:scale-125",
        saved ? "text-accent" : "text-current"
      )}
      fill={saved ? "currentColor" : "none"}
      stroke="currentColor"
      strokeWidth="2"
      strokeLinecap="round"
      strokeLinejoin="round"
    >
      <path d="M12 21s-7-4.35-9.33-8.54C.76 9.03 2.52 4.8 6.5 4.2A5.2 5.2 0 0 1 12 7.09 5.2 5.2 0 0 1 17.5 4.2c3.98.6 5.74 4.83 3.83 8.26C19 16.65 12 21 12 21z" />
    </svg>
  );

  return (
    <>
      {variant === "button" ? (
        <button
          type="button"
          onClick={handleClick}
          disabled={busy}
          aria-label={label}
          aria-pressed={saved}
          className={cn(
            "inline-flex min-h-[44px] w-full items-center justify-center gap-2 rounded-card border px-4 py-2 text-sm font-semibold transition-colors focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-accent disabled:opacity-60",
            saved
              ? "border-accent/50 bg-accent/10 text-accent"
              : "border-border bg-surface text-text hover:border-accent",
            className
          )}
        >
          {heartSvg}
          <span>{saved ? "Saved" : "Save"}</span>
        </button>
      ) : (
        <button
          type="button"
          onClick={handleClick}
          disabled={busy}
          aria-label={label}
          aria-pressed={saved}
          title={saved ? "Saved — click to remove" : "Save place"}
          className={cn(
            "inline-flex h-11 w-11 shrink-0 items-center justify-center rounded-card transition-colors focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-accent disabled:opacity-60",
            saved
              ? "text-accent hover:bg-accent/10"
              : "text-text-muted hover:bg-border/30 hover:text-accent",
            className
          )}
        >
          {heartSvg}
        </button>
      )}

      {savedRecord && (
        <SaveToCollectionPopover
          open={collectionOpen}
          placeName={savedRecord.name}
          currentCollection={savedRecord.collection}
          onClose={() => setCollectionOpen(false)}
          onSelectCollection={async (name) => {
            await activeLookup.assignCollection(savedRecord.id, name);
          }}
        />
      )}
    </>
  );
}
