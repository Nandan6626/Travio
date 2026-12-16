"use client";

import { useEffect, useRef, useState } from "react";
import { Close, Search } from "@/components/icons/Icons";
import Input from "@/components/ui/Input";

export default function TripSearch({ value, onSearch }) {
  const [draft, setDraft] = useState(value || "");
  const lastExternalRef = useRef(value || "");

  useEffect(() => {
    const incoming = value || "";
    if (incoming !== lastExternalRef.current) {
      lastExternalRef.current = incoming;
      const syncTimer = setTimeout(() => setDraft(incoming), 0);
      return () => clearTimeout(syncTimer);
    }
  }, [value]);

  useEffect(() => {
    const trimmed = draft.trim().slice(0, 80);
    if (trimmed === lastExternalRef.current) return;
    const debounce = setTimeout(() => {
      lastExternalRef.current = trimmed;
      onSearch?.(trimmed);
    }, 300);
    return () => clearTimeout(debounce);
  }, [draft, onSearch]);

  function handleClear() {
    lastExternalRef.current = "";
    setDraft("");
    onSearch?.("");
  }

  function handleKeyDown(event) {
    if (event.key === "Escape" && draft) {
      event.preventDefault();
      handleClear();
    }
  }

  return (
    <div className="relative w-full sm:max-w-xs">
      <Input
        label="Search trips"
        type="search"
        maxLength={80}
        value={draft}
        onChange={(e) => setDraft(e.target.value)}
        onKeyDown={handleKeyDown}
        placeholder="Title or destination…"
        className="pl-10 pr-9"
      />
      <Search
        aria-hidden="true"
        className="pointer-events-none absolute bottom-3 left-3 h-4 w-4 text-text-muted"
      />
      {draft && (
        <button
          type="button"
          aria-label="Clear search"
          onClick={handleClear}
          className="absolute bottom-1.5 right-1.5 inline-flex h-8 w-8 cursor-pointer items-center justify-center rounded-card text-text-muted transition-colors hover:bg-bg hover:text-text"
        >
          <Close className="h-4 w-4" />
        </button>
      )}
    </div>
  );
}
