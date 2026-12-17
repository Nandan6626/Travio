"use client";

import { useEffect, useId, useState } from "react";
import AirportInput from "@/components/travel/AirportInput";
import Button from "@/components/ui/Button";
import Card from "@/components/ui/Card";
import { getNearestAirports, searchAirports } from "@/lib/api/travel";
import { cn } from "@/lib/cn";
import { CABIN_OPTIONS, defaultFlightDates } from "@/lib/travel";

export default function FlightSearchForm({
  trip,
  duffelConfigured = true,
  searching = false,
  onSearch,
}) {
  const initialDates = defaultFlightDates(trip);
  const [tripType, setTripType] = useState(
    initialDates.returnDate ? "round_trip" : "one_way"
  );
  const [origin, setOrigin] = useState("BLR");
  const [originAirport, setOriginAirport] = useState(null);
  const [destination, setDestination] = useState("");
  const [destinationAirport, setDestinationAirport] = useState(null);
  const [nearestHint, setNearestHint] = useState("");
  const [departureDate, setDepartureDate] = useState(initialDates.departureDate);
  const [returnDate, setReturnDate] = useState(initialDates.returnDate);
  const [adults, setAdults] = useState(
    Math.min(9, Math.max(1, Number(trip?.travelers) || 1))
  );
  const [cabinClass, setCabinClass] = useState("economy");
  const [formError, setFormError] = useState("");

  const depId = useId();
  const retId = useId();
  const adultsId = useId();
  const cabinId = useId();

  useEffect(() => {
    const controller = new AbortController();
    searchAirports({ q: "BLR", limit: 1, signal: controller.signal })
      .then((res) => {
        if (res?.items?.[0]) {
          setOriginAirport((prev) => prev || res.items[0]);
        }
      })
      .catch(() => {});

    if (
      typeof trip?.destination_lat === "number" &&
      typeof trip?.destination_lon === "number"
    ) {
      getNearestAirports({
        lat: trip.destination_lat,
        lon: trip.destination_lon,
        limit: 1,
        signal: controller.signal,
      })
        .then((res) => {
          const top = res?.items?.[0];
          if (top) {
            setDestination((prev) => prev || top.iata);
            setDestinationAirport((prev) => prev || top);
            setNearestHint(
              `Nearest airport to ${trip.destination_name || "destination"}: ${top.iata} (${top.city}, ${top.distance_km} km away)`
            );
          }
        })
        .catch(() => {});
    } else if (trip?.destination_name) {
      searchAirports({
        q: trip.destination_name,
        limit: 1,
        signal: controller.signal,
      })
        .then((res) => {
          const top = res?.items?.[0];
          if (top) {
            setDestination((prev) => prev || top.iata);
            setDestinationAirport((prev) => prev || top);
          }
        })
        .catch(() => {});
    }

    return () => controller.abort();
  }, [trip?.destination_lat, trip?.destination_lon, trip?.destination_name]);

  function handleSwap() {
    setOrigin(destination);
    setOriginAirport(destinationAirport);
    setDestination(origin);
    setDestinationAirport(originAirport);
  }

  function handleSubmit(e) {
    e.preventDefault();
    setFormError("");
    const cleanOrig = origin.trim().toUpperCase();
    const cleanDest = destination.trim().toUpperCase();
    if (!/^[A-Z]{3}$/.test(cleanOrig) || !/^[A-Z]{3}$/.test(cleanDest)) {
      setFormError("Choose valid 3-letter origin and destination airports.");
      return;
    }
    if (cleanOrig === cleanDest) {
      setFormError("Origin and destination airports must be different.");
      return;
    }
    if (!departureDate) {
      setFormError("Choose a departure date.");
      return;
    }
    if (tripType === "round_trip" && returnDate && returnDate < departureDate) {
      setFormError("Return date cannot be before the departure date.");
      return;
    }

    onSearch?.({
      origin: cleanOrig,
      destination: cleanDest,
      departure_date: departureDate,
      return_date: tripType === "round_trip" && returnDate ? returnDate : null,
      adults: Number(adults) || 1,
      cabin_class: cabinClass,
    });
  }

  return (
    <Card className="p-4 sm:p-5">
      <div className="mb-3 flex flex-wrap items-center justify-between gap-2">
        <div>
          <h2 className="font-heading text-base font-bold text-text">
            Search flights (test mode)
          </h2>
          {nearestHint && (
            <p className="text-xs text-text-muted">{nearestHint}</p>
          )}
        </div>

        <div
          role="group"
          aria-label="Trip direction"
          className="inline-flex rounded-input border border-border bg-bg p-0.5"
        >
          {[
            { id: "round_trip", label: "Round trip" },
            { id: "one_way", label: "One way" },
          ].map((opt) => (
            <button
              key={opt.id}
              type="button"
              onClick={() => setTripType(opt.id)}
              className={cn(
                "cursor-pointer rounded-input px-3 py-1 font-heading text-xs font-semibold transition-colors",
                tripType === opt.id
                  ? "bg-surface text-text shadow-xs"
                  : "text-text-muted hover:text-text"
              )}
            >
              {opt.label}
            </button>
          ))}
        </div>
      </div>

      <form onSubmit={handleSubmit} className="space-y-3">
        <div className="grid grid-cols-1 items-end gap-3 md:grid-cols-[1fr_auto_1fr]">
          <AirportInput
            label="From airport"
            value={origin}
            selectedAirport={originAirport}
            disabled={!duffelConfigured}
            onSelect={(iata, airport) => {
              setOrigin(iata);
              setOriginAirport(airport);
            }}
          />

          <button
            type="button"
            onClick={handleSwap}
            disabled={!duffelConfigured}
            aria-label="Swap origin and destination airports"
            className="inline-flex min-h-[42px] cursor-pointer items-center justify-center rounded-input border border-border bg-bg px-3 font-heading text-xs font-semibold text-text hover:border-text-muted disabled:cursor-not-allowed disabled:opacity-50"
          >
            ⇄
          </button>

          <AirportInput
            label="To airport"
            value={destination}
            selectedAirport={destinationAirport}
            disabled={!duffelConfigured}
            onSelect={(iata, airport) => {
              setDestination(iata);
              setDestinationAirport(airport);
            }}
          />
        </div>

        <div className="grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-4">
          <div className="flex flex-col gap-1.5">
            <label
              htmlFor={depId}
              className="font-heading text-xs font-semibold text-text"
            >
              Departure date
            </label>
            <input
              id={depId}
              type="date"
              disabled={!duffelConfigured}
              value={departureDate}
              onChange={(e) => setDepartureDate(e.target.value)}
              className="min-h-[42px] rounded-input border border-border bg-bg px-3 py-2 text-sm text-text focus:border-primary focus:outline-none disabled:opacity-60"
            />
          </div>

          {tripType === "round_trip" && (
            <div className="flex flex-col gap-1.5">
              <label
                htmlFor={retId}
                className="font-heading text-xs font-semibold text-text"
              >
                Return date
              </label>
              <input
                id={retId}
                type="date"
                disabled={!duffelConfigured}
                value={returnDate}
                min={departureDate || undefined}
                onChange={(e) => setReturnDate(e.target.value)}
                className="min-h-[42px] rounded-input border border-border bg-bg px-3 py-2 text-sm text-text focus:border-primary focus:outline-none disabled:opacity-60"
              />
            </div>
          )}

          <div className="flex flex-col gap-1.5">
            <label
              htmlFor={adultsId}
              className="font-heading text-xs font-semibold text-text"
            >
              Adults
            </label>
            <input
              id={adultsId}
              type="number"
              min={1}
              max={9}
              disabled={!duffelConfigured}
              value={adults}
              onChange={(e) => setAdults(e.target.value)}
              className="min-h-[42px] rounded-input border border-border bg-bg px-3 py-2 text-sm text-text focus:border-primary focus:outline-none disabled:opacity-60"
            />
          </div>

          <div className="flex flex-col gap-1.5">
            <label
              htmlFor={cabinId}
              className="font-heading text-xs font-semibold text-text"
            >
              Cabin class
            </label>
            <select
              id={cabinId}
              disabled={!duffelConfigured}
              value={cabinClass}
              onChange={(e) => setCabinClass(e.target.value)}
              className="min-h-[42px] rounded-input border border-border bg-bg px-3 py-2 text-sm text-text focus:border-primary focus:outline-none disabled:opacity-60"
            >
              {CABIN_OPTIONS.map((opt) => (
                <option key={opt.value} value={opt.value}>
                  {opt.label}
                </option>
              ))}
            </select>
          </div>
        </div>

        {formError && (
          <p role="alert" className="text-xs font-medium text-[var(--danger-text)]">
            {formError}
          </p>
        )}

        <div className="flex flex-wrap items-center justify-between gap-2 pt-1">
          <p className="text-xs text-text-muted">
            {duffelConfigured
              ? "Sorted cheapest first · max 1 connection"
              : "Flight search is not configured on the backend."}
          </p>
          <Button
            type="submit"
            disabled={!duffelConfigured}
            loading={searching}
          >
            Search flights
          </Button>
        </div>
      </form>
    </Card>
  );
}
