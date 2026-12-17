"use client";

import { useEffect, useId, useRef, useState } from "react";
import { searchAirports } from "@/lib/api/travel";
import { cn } from "@/lib/cn";
import { buildAirportLabel } from "@/lib/travel";

export default function AirportInput({
  id,
  label,
  value,
  selectedAirport,
  placeholder = "City or IATA (e.g. BLR)",
  disabled = false,
  onSelect,
}) {
  const autoId = useId();
  const inputId = id || autoId;
  const listboxId = `${inputId}-listbox`;
  const containerRef = useRef(null);

  const [query, setQuery] = useState(
    selectedAirport ? buildAirportLabel(selectedAirport) : value || ""
  );
  const [open, setOpen] = useState(false);
  const [options, setOptions] = useState([]);
  const [activeIndex, setActiveIndex] = useState(0);

  useEffect(() => {
    const t = setTimeout(() => {
      setQuery((prev) => {
        if (selectedAirport && selectedAirport.iata === value) {
          return buildAirportLabel(selectedAirport);
        }
        if (value && !prev.toUpperCase().startsWith(value.toUpperCase())) {
          return value;
        }
        return prev;
      });
    }, 0);
    return () => clearTimeout(t);
  }, [value, selectedAirport]);

  useEffect(() => {
    if (!open) return;
    const controller = new AbortController();
    const timer = setTimeout(() => {
      const searchQ = query.includes("—") ? value || "" : query;
      searchAirports({ q: searchQ, limit: 10, signal: controller.signal })
        .then((res) => {
          setOptions(Array.isArray(res?.items) ? res.items : []);
          setActiveIndex(0);
        })
        .catch(() => {});
    }, 150);
    return () => {
      clearTimeout(timer);
      controller.abort();
    };
  }, [open, query, value]);

  useEffect(() => {
    if (!open) return;
    function onDocMouseDown(e) {
      if (containerRef.current && !containerRef.current.contains(e.target)) {
        setOpen(false);
      }
    }
    document.addEventListener("mousedown", onDocMouseDown);
    return () => document.removeEventListener("mousedown", onDocMouseDown);
  }, [open]);

  function choose(airport) {
    setQuery(buildAirportLabel(airport));
    setOpen(false);
    onSelect?.(airport.iata, airport);
  }

  function handleChange(e) {
    const next = e.target.value;
    setQuery(next);
    setOpen(true);
    const trimmed = next.trim().toUpperCase();
    if (/^[A-Z]{3}$/.test(trimmed)) {
      onSelect?.(trimmed, null);
    } else if (!trimmed) {
      onSelect?.("", null);
    }
  }

  function handleKeyDown(e) {
    if (!open) {
      if (e.key === "ArrowDown") {
        setOpen(true);
      }
      return;
    }
    if (e.key === "ArrowDown") {
      e.preventDefault();
      setActiveIndex((idx) => (options.length ? (idx + 1) % options.length : 0));
    } else if (e.key === "ArrowUp") {
      e.preventDefault();
      setActiveIndex((idx) =>
        options.length ? (idx - 1 + options.length) % options.length : 0
      );
    } else if (e.key === "Enter" && options[activeIndex]) {
      e.preventDefault();
      choose(options[activeIndex]);
    } else if (e.key === "Escape") {
      setOpen(false);
    }
  }

  return (
    <div ref={containerRef} className="relative flex flex-col gap-1.5">
      <label
        htmlFor={inputId}
        className="font-heading text-xs font-semibold text-text"
      >
        {label}
      </label>
      <input
        id={inputId}
        type="text"
        role="combobox"
        aria-autocomplete="list"
        aria-expanded={open}
        aria-controls={listboxId}
        disabled={disabled}
        value={query}
        placeholder={placeholder}
        onFocus={() => setOpen(true)}
        onChange={handleChange}
        onKeyDown={handleKeyDown}
        className={cn(
          "min-h-[42px] w-full rounded-input border border-border bg-bg px-3 py-2 text-sm text-text placeholder:text-text-muted/70 focus:border-primary focus:outline-none",
          disabled && "cursor-not-allowed opacity-60"
        )}
      />

      {open && options.length > 0 && (
        <ul
          id={listboxId}
          role="listbox"
          className="absolute top-full left-0 z-30 mt-1 max-h-60 w-full overflow-y-auto rounded-card border border-border bg-surface p-1 shadow-lg"
        >
          {options.map((airport, index) => (
            <li
              key={airport.iata}
              role="option"
              aria-selected={index === activeIndex}
              onMouseDown={(e) => {
                e.preventDefault();
                choose(airport);
              }}
              onMouseEnter={() => setActiveIndex(index)}
              className={cn(
                "flex cursor-pointer items-center justify-between gap-2 rounded-input px-2.5 py-2 text-xs transition-colors",
                index === activeIndex ? "bg-primary/12 text-text" : "text-text"
              )}
            >
              <div className="min-w-0">
                <p className="truncate font-heading font-semibold text-text">
                  {airport.city} · {airport.name}
                </p>
                <p className="truncate text-[11px] text-text-muted">
                  {airport.state}
                </p>
              </div>
              <span className="shrink-0 rounded-pill border border-border bg-bg px-2 py-0.5 font-heading text-[11px] font-bold text-primary">
                {airport.iata}
              </span>
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}
