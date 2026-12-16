"use client";

import { useEffect, useId, useRef, useState } from "react";
import CategoryTabs from "@/components/explore/CategoryTabs";
import PlaceCard from "@/components/explore/PlaceCard";
import { Close } from "@/components/icons/Icons";
import MapPanelLazy from "@/components/map/MapPanelLazy";
import Button from "@/components/ui/Button";
import Input from "@/components/ui/Input";
import Spinner from "@/components/ui/Spinner";
import { toFriendlyMessage } from "@/lib/api/errors";
import { searchPlaces } from "@/lib/api/places";
import { cn } from "@/lib/cn";
import { CATEGORIES } from "@/lib/explore";
import { nextStartTime, validateTime } from "@/lib/tripEdit";

const ALL_CATEGORIES = [
  ...CATEGORIES,
  { id: "transport", label: "Transport" },
  { id: "other", label: "Other" },
];

export default function AddStopDialog({
  open,
  day,
  defaultCity = "",
  adding = false,
  onAdd,
  onClose,
}) {
  const dialogRef = useRef(null);
  const titleId = useId();
  const categorySelectId = useId();

  const [mode, setMode] = useState("search");
  const [city, setCity] = useState(defaultCity || "");
  const [searchCity, setSearchCity] = useState(defaultCity || "");
  const [category, setCategory] = useState("food");
  const [places, setPlaces] = useState([]);
  const [searching, setSearching] = useState(false);
  const [searchError, setSearchError] = useState("");

  const [customName, setCustomName] = useState("");
  const [customCategory, setCustomCategory] = useState("sights");
  const [customCoords, setCustomCoords] = useState(null);
  const [customTime, setCustomTime] = useState("09:00");
  const [customNotes, setCustomNotes] = useState("");
  const [customError, setCustomError] = useState("");

  const lastStop =
    Array.isArray(day?.items) && day.items.length > 0
      ? day.items[day.items.length - 1]
      : null;

  useEffect(() => {
    const dialog = dialogRef.current;
    if (!dialog) return;

    if (open) {
      const suggested = nextStartTime(lastStop);
      const syncTimer = setTimeout(() => {
        setMode("search");
        setCity(defaultCity || "");
        setSearchCity(defaultCity || "");
        setCategory("food");
        setPlaces([]);
        setSearchError("");
        setCustomName("");
        setCustomCategory("sights");
        setCustomCoords(null);
        setCustomTime(suggested);
        setCustomNotes("");
        setCustomError("");
      }, 0);
      if (!dialog.open) {
        dialog.showModal();
      }
      return () => clearTimeout(syncTimer);
    }

    if (dialog.open) {
      dialog.close();
    }
  }, [defaultCity, lastStop, open]);

  useEffect(() => {
    if (!open || mode !== "search" || !searchCity.trim()) return;
    const controller = new AbortController();
    const startTimer = setTimeout(() => {
      setSearching(true);
      setSearchError("");
    }, 0);

    searchPlaces({
      city: searchCity.trim(),
      category,
      limit: 12,
      offset: 0,
      signal: controller.signal,
    })
      .then((res) => {
        setPlaces(Array.isArray(res?.places) ? res.places : []);
      })
      .catch((err) => {
        if (err?.name === "AbortError") return;
        setPlaces([]);
        setSearchError(toFriendlyMessage(err));
      })
      .finally(() => {
        if (!controller.signal.aborted) {
          setSearching(false);
        }
      });

    return () => {
      clearTimeout(startTimer);
      controller.abort();
    };
  }, [category, mode, open, searchCity]);

  function handleClose() {
    if (adding) return;
    onClose?.();
  }

  function handleCitySubmit(event) {
    event.preventDefault();
    const clean = city.trim();
    if (clean) {
      setSearchCity(clean);
    }
  }

  function handlePickPlace(place) {
    if (adding || !day) return;
    onAdd?.(day.id, {
      name: place.name,
      category: place.category || category,
      lat: place.lat,
      lon: place.lon,
      place_id: place.id,
      start_time: nextStartTime(lastStop),
      duration_min: 60,
    });
  }

  function handleCustomSubmit(event) {
    event.preventDefault();
    if (adding || !day) return;

    const cleanName = customName.trim();
    if (!cleanName) {
      setCustomError("Enter a stop name.");
      return;
    }
    if (!customCoords) {
      setCustomError("Click on the map to pick a location pin.");
      return;
    }
    if (customTime && !validateTime(customTime)) {
      setCustomError("Time must be in HH:MM format.");
      return;
    }

    setCustomError("");
    onAdd?.(day.id, {
      name: cleanName,
      category: customCategory,
      lat: Number(customCoords.lat.toFixed(6)),
      lon: Number(customCoords.lon.toFixed(6)),
      start_time: customTime || nextStartTime(lastStop),
      duration_min: 60,
      notes: customNotes.trim() || null,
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
      className="m-auto w-[calc(100%-1.5rem)] max-w-xl rounded-card border border-border bg-surface p-5 text-text shadow-xl backdrop:bg-black/50"
    >
      <div className="space-y-4">
        <div className="flex items-center justify-between gap-3">
          <h2 id={titleId} className="font-heading text-lg font-extrabold text-text">
            Add stop to Day {day?.day_number || ""}
          </h2>
          <button
            type="button"
            aria-label="Close add stop dialog"
            onClick={handleClose}
            className="inline-flex h-9 w-9 cursor-pointer items-center justify-center rounded-card border border-border bg-bg text-text-muted hover:text-text"
          >
            <Close className="h-4 w-4" />
          </button>
        </div>

        <div role="tablist" aria-label="Add stop method" className="flex gap-2 border-b border-border pb-2">
          {[
            { id: "search", label: "Search places" },
            { id: "custom", label: "Custom place" },
          ].map((tab) => (
            <button
              key={tab.id}
              type="button"
              role="tab"
              aria-selected={mode === tab.id}
              onClick={() => setMode(tab.id)}
              className={cn(
                "min-h-[38px] cursor-pointer rounded-pill border px-3.5 py-1 font-heading text-xs font-semibold transition-colors",
                mode === tab.id
                  ? "border-primary bg-primary text-primary-text"
                  : "border-border bg-bg text-text hover:border-text-muted"
              )}
            >
              {tab.label}
            </button>
          ))}
        </div>

        {mode === "search" ? (
          <div className="space-y-3">
            <form onSubmit={handleCitySubmit} className="flex items-end gap-2">
              <div className="min-w-0 flex-1">
                <Input
                  label="City"
                  value={city}
                  maxLength={80}
                  onChange={(e) => setCity(e.target.value)}
                  placeholder="Enter a city (e.g. Goa, Mysuru)…"
                />
              </div>
              <Button
                type="submit"
                variant="secondary"
                size="md"
                disabled={!city.trim() || searching}
              >
                Search
              </Button>
            </form>

            <CategoryTabs value={category} onChange={setCategory} />

            {!searchCity.trim() ? (
              <p className="py-4 text-center text-sm text-text-muted">
                Enter a city above to search real places.
              </p>
            ) : searching ? (
              <div className="flex justify-center py-6">
                <Spinner size="md" label="Searching places" />
              </div>
            ) : searchError ? (
              <p role="alert" className="text-sm text-[var(--danger-text)]">
                {searchError}
              </p>
            ) : places.length === 0 ? (
              <p className="py-4 text-center text-sm text-text-muted">
                No places found for {searchCity} in this category.
              </p>
            ) : (
              <div className="max-h-72 space-y-2 overflow-y-auto pr-1">
                {places.map((place, index) => (
                  <div key={place.id} className="flex items-center gap-2">
                    <div className="min-w-0 flex-1">
                      <PlaceCard
                        place={place}
                        number={index + 1}
                        onSelect={() => handlePickPlace(place)}
                      />
                    </div>
                    <Button
                      type="button"
                      variant="primary"
                      size="sm"
                      disabled={adding}
                      onClick={() => handlePickPlace(place)}
                      className="shrink-0"
                    >
                      Add
                    </Button>
                  </div>
                ))}
              </div>
            )}
          </div>
        ) : (
          <form onSubmit={handleCustomSubmit} className="space-y-3.5">
            {customError && (
              <p
                role="alert"
                className="rounded-card border border-danger/40 bg-danger/10 px-3 py-2 text-sm text-[var(--danger-text)]"
              >
                {customError}
              </p>
            )}

            <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
              <Input
                label="Place name"
                maxLength={200}
                value={customName}
                disabled={adding}
                onChange={(e) => setCustomName(e.target.value)}
                placeholder="e.g. Sunset Cafe"
              />

              <div className="flex flex-col gap-1.5">
                <label
                  htmlFor={categorySelectId}
                  className="font-heading text-sm font-medium text-text"
                >
                  Category
                </label>
                <select
                  id={categorySelectId}
                  value={customCategory}
                  disabled={adding}
                  onChange={(e) => setCustomCategory(e.target.value)}
                  className="min-h-[44px] rounded-card border border-border bg-surface px-3 py-2 text-base text-text focus:border-accent focus:outline-none"
                >
                  {ALL_CATEGORIES.map((cat) => (
                    <option key={cat.id} value={cat.id}>
                      {cat.label}
                    </option>
                  ))}
                </select>
              </div>
            </div>

            <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
              <Input
                label="Start time"
                type="time"
                step={900}
                value={customTime}
                disabled={adding}
                onChange={(e) => setCustomTime(e.target.value)}
              />
              <Input
                label="Notes (optional)"
                maxLength={500}
                value={customNotes}
                disabled={adding}
                onChange={(e) => setCustomNotes(e.target.value)}
                placeholder="Quick note…"
              />
            </div>

            <div className="space-y-1.5">
              <div className="flex items-center justify-between text-xs text-text-muted">
                <span className="font-heading font-semibold text-text">
                  Pick location on map
                </span>
                <span>
                  {customCoords
                    ? `${customCoords.lat.toFixed(4)}, ${customCoords.lon.toFixed(4)}`
                    : "Click anywhere on the map"}
                </span>
              </div>

              <MapPanelLazy
                height={210}
                stops={
                  Array.isArray(day?.items)
                    ? day.items.map((item) => ({
                        id: item.id,
                        name: item.name,
                        lat: item.lat,
                        lon: item.lon,
                        day: day.day_number,
                        order: item.position,
                      }))
                    : []
                }
                customMarker={customCoords}
                onMapClick={(coords) => setCustomCoords(coords)}
                ariaLabel="Pick custom stop location"
              />
            </div>

            <div className="flex justify-end gap-2 pt-1">
              <Button
                type="button"
                variant="secondary"
                size="md"
                disabled={adding}
                onClick={handleClose}
              >
                Cancel
              </Button>
              <Button
                type="submit"
                variant="primary"
                size="md"
                loading={adding}
                disabled={!customName.trim() || !customCoords}
              >
                Add stop
              </Button>
            </div>
          </form>
        )}
      </div>
    </dialog>
  );
}
