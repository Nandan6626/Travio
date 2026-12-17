"use client";

import { useEffect, useId, useRef, useState } from "react";
import { Close } from "@/components/icons/Icons";
import Button from "@/components/ui/Button";
import Input from "@/components/ui/Input";
import Spinner from "@/components/ui/Spinner";
import { toFriendlyMessage } from "@/lib/api/errors";
import { searchPlaces } from "@/lib/api/places";
import { cn } from "@/lib/cn";
import { defaultFlightDates } from "@/lib/travel";

export default function StayDialog({
  open,
  trip,
  editingStay = null,
  saving = false,
  onSubmit,
  onClose,
}) {
  const dialogRef = useRef(null);
  const titleId = useId();
  const isEditing = Boolean(editingStay);

  const [mode, setMode] = useState("manual");
  const [searchCity, setSearchCity] = useState("");
  const [submittedCity, setSubmittedCity] = useState("");
  const [searching, setSearching] = useState(false);
  const [searchError, setSearchError] = useState("");
  const [places, setPlaces] = useState([]);

  const [name, setName] = useState("");
  const [address, setAddress] = useState("");
  const [placeId, setPlaceId] = useState("");
  const [coords, setCoords] = useState(null);
  const [checkIn, setCheckIn] = useState("");
  const [checkOut, setCheckOut] = useState("");
  const [priceTotal, setPriceTotal] = useState("");
  const [currency, setCurrency] = useState("INR");
  const [notes, setNotes] = useState("");
  const [error, setError] = useState("");

  useEffect(() => {
    const dialog = dialogRef.current;
    if (!dialog) return;

    if (open) {
      const defaults = defaultFlightDates(trip);
      const t = setTimeout(() => {
        if (editingStay) {
          setMode("manual");
          setName(editingStay.name || "");
          setAddress(editingStay.address || "");
          setPlaceId(editingStay.place_id || "");
          setCoords(
            typeof editingStay.lat === "number" &&
              typeof editingStay.lon === "number"
              ? { lat: editingStay.lat, lon: editingStay.lon }
              : null
          );
          setCheckIn(editingStay.check_in || defaults.departureDate || "");
          setCheckOut(editingStay.check_out || defaults.returnDate || "");
          setPriceTotal(
            editingStay.price_total !== null &&
              editingStay.price_total !== undefined
              ? String(editingStay.price_total)
              : ""
          );
          setCurrency(editingStay.currency || trip?.currency || "INR");
          setNotes(editingStay.notes || "");
        } else {
          const city = trip?.destination_name || "";
          setMode("search");
          setSearchCity(city);
          setSubmittedCity(city);
          setPlaces([]);
          setSearchError("");
          setName("");
          setAddress("");
          setPlaceId("");
          setCoords(null);
          setCheckIn(defaults.departureDate || "");
          setCheckOut(defaults.returnDate || "");
          setPriceTotal("");
          setCurrency(trip?.currency || "INR");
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
  }, [open, editingStay, trip]);

  useEffect(() => {
    if (!open || isEditing || mode !== "search" || !submittedCity.trim()) {
      return;
    }
    const controller = new AbortController();
    const startTimer = setTimeout(() => {
      setSearching(true);
      setSearchError("");
    }, 0);

    searchPlaces({
      city: submittedCity.trim(),
      category: "stays",
      limit: 10,
      offset: 0,
      signal: controller.signal,
    })
      .then((res) => {
        setPlaces(Array.isArray(res?.results) ? res.results : []);
      })
      .catch((err) => {
        if (err?.name === "AbortError") return;
        setSearchError(toFriendlyMessage(err));
      })
      .finally(() => {
        setSearching(false);
      });

    return () => {
      clearTimeout(startTimer);
      controller.abort();
    };
  }, [open, isEditing, mode, submittedCity]);

  function pickPlace(place) {
    setName(place.name || "");
    setAddress(place.address || "");
    setPlaceId(place.place_id || "");
    setCoords(
      typeof place.lat === "number" && typeof place.lon === "number"
        ? { lat: place.lat, lon: place.lon }
        : null
    );
    setMode("manual");
  }

  function handleFormSubmit(e) {
    e.preventDefault();
    setError("");
    if (!name.trim()) {
      setError("Enter a hotel or stay name.");
      return;
    }
    if (!checkIn || !checkOut) {
      setError("Choose check-in and check-out dates.");
      return;
    }
    if (checkOut <= checkIn) {
      setError("Check-out date must be after check-in date.");
      return;
    }

    let parsedPrice = null;
    if (String(priceTotal).trim() !== "") {
      const n = Number(priceTotal);
      if (!Number.isFinite(n) || n < 0) {
        setError("Enter a valid non-negative price or leave it blank.");
        return;
      }
      parsedPrice = n;
    }

    onSubmit?.(
      {
        name: name.trim(),
        address: address.trim() || null,
        place_id: placeId.trim() || null,
        lat: coords?.lat ?? null,
        lon: coords?.lon ?? null,
        check_in: checkIn,
        check_out: checkOut,
        price_total: parsedPrice,
        currency: (currency || "INR").trim().toUpperCase(),
        notes: notes.trim() || null,
      },
      editingStay?.id || null
    );
  }

  return (
    <dialog
      ref={dialogRef}
      aria-labelledby={titleId}
      onClose={() => onClose?.()}
      className="m-auto w-full max-w-xl rounded-card border border-border bg-surface p-0 text-text shadow-xl backdrop:bg-black/50"
    >
      <div className="flex items-center justify-between border-b border-border px-5 py-4">
        <h2 id={titleId} className="font-heading text-base font-bold text-text">
          {isEditing ? "Edit stay" : "Add a stay"}
        </h2>
        <button
          type="button"
          aria-label="Close stay dialog"
          onClick={() => onClose?.()}
          className="inline-flex h-9 w-9 cursor-pointer items-center justify-center rounded-card text-text-muted hover:bg-bg hover:text-text"
        >
          <Close className="h-4 w-4" />
        </button>
      </div>

      <div className="max-h-[75dvh] overflow-y-auto p-5">
        {!isEditing && (
          <div
            role="tablist"
            aria-label="Stay entry method"
            className="mb-4 inline-flex rounded-input border border-border bg-bg p-0.5"
          >
            {[
              { id: "search", label: "Search stays" },
              { id: "manual", label: "Type it in" },
            ].map((tab) => (
              <button
                key={tab.id}
                type="button"
                role="tab"
                aria-selected={mode === tab.id}
                onClick={() => setMode(tab.id)}
                className={cn(
                  "cursor-pointer rounded-input px-3 py-1.5 font-heading text-xs font-semibold transition-colors",
                  mode === tab.id
                    ? "bg-surface text-text shadow-xs"
                    : "text-text-muted hover:text-text"
                )}
              >
                {tab.label}
              </button>
            ))}
          </div>
        )}

        {mode === "search" && !isEditing ? (
          <div className="space-y-4">
            <form
              onSubmit={(e) => {
                e.preventDefault();
                setSubmittedCity(searchCity.trim());
              }}
              className="flex flex-wrap items-end gap-2"
            >
              <div className="min-w-0 flex-1">
                <Input
                  label="Search hotels & stays in city"
                  value={searchCity}
                  placeholder="e.g. Goa, Mysuru, Jaipur"
                  onChange={(e) => setSearchCity(e.target.value)}
                />
              </div>
              <Button type="submit" variant="secondary" disabled={searching}>
                Search
              </Button>
            </form>

            {searching && (
              <div className="flex items-center gap-2 py-4 text-xs text-text-muted">
                <Spinner size="sm" label="Searching stays" />
                <span>Finding stays in {submittedCity}…</span>
              </div>
            )}

            {searchError && (
              <p className="text-xs text-[var(--danger-text)]">{searchError}</p>
            )}

            {!searching && places.length > 0 && (
              <ul className="space-y-2">
                {places.map((place) => (
                  <li
                    key={place.place_id}
                    className="flex items-center justify-between gap-3 rounded-card border border-border bg-bg px-3 py-2.5"
                  >
                    <div className="min-w-0">
                      <p className="truncate font-heading text-sm font-semibold text-text">
                        {place.name}
                      </p>
                      {place.address && (
                        <p className="truncate text-xs text-text-muted">
                          {place.address}
                        </p>
                      )}
                    </div>
                    <Button
                      size="sm"
                      variant="secondary"
                      onClick={() => pickPlace(place)}
                    >
                      Select
                    </Button>
                  </li>
                ))}
              </ul>
            )}

            {!searching && !searchError && submittedCity && places.length === 0 && (
              <p className="text-xs text-text-muted">
                No stays returned for that query. Switch to &ldquo;Type it in&rdquo; to enter
                any accommodation manually.
              </p>
            )}
          </div>
        ) : (
          <form onSubmit={handleFormSubmit} className="space-y-3">
            <Input
              label="Stay name"
              required
              value={name}
              placeholder="e.g. Taj Fort Aguada Resort"
              onChange={(e) => setName(e.target.value)}
            />

            <Input
              label="Address (optional)"
              value={address}
              placeholder="e.g. Sinquerim, Candolim, Goa"
              onChange={(e) => setAddress(e.target.value)}
            />

            <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
              <Input
                label="Check-in date"
                type="date"
                required
                value={checkIn}
                onChange={(e) => setCheckIn(e.target.value)}
              />
              <Input
                label="Check-out date"
                type="date"
                required
                min={checkIn || undefined}
                value={checkOut}
                onChange={(e) => setCheckOut(e.target.value)}
              />
            </div>

            <div className="grid grid-cols-1 gap-3 sm:grid-cols-[1fr_110px]">
              <Input
                label="Total price (optional)"
                type="number"
                min="0"
                step="0.01"
                value={priceTotal}
                placeholder="e.g. 18000"
                onChange={(e) => setPriceTotal(e.target.value)}
              />
              <Input
                label="Currency"
                maxLength={8}
                value={currency}
                onChange={(e) => setCurrency(e.target.value)}
              />
            </div>

            <div className="flex flex-col gap-1.5">
              <label
                htmlFor={`${titleId}-notes`}
                className="font-heading text-xs font-semibold text-text"
              >
                Notes (optional)
              </label>
              <textarea
                id={`${titleId}-notes`}
                rows={3}
                value={notes}
                placeholder="Check-in time, room details, booking reference note…"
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
                {isEditing ? "Save changes" : "Add stay"}
              </Button>
            </div>
          </form>
        )}
      </div>
    </dialog>
  );
}
