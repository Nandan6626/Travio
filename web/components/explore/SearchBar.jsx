"use client";

import { useState } from "react";
import { Search } from "@/components/icons/Icons";
import Button from "@/components/ui/Button";
import Input from "@/components/ui/Input";

export default function SearchBar({ initialCity = "", onSearch, loading = false }) {
  const [city, setCity] = useState(initialCity);
  const [error, setError] = useState("");

  function handleSubmit(event) {
    event.preventDefault();
    const cleaned = city.trim().replace(/\s+/g, " ");
    if (cleaned.length < 2) {
      setError("Type a city name");
      return;
    }
    setError("");
    onSearch?.(cleaned);
  }

  return (
    <form
      onSubmit={handleSubmit}
      noValidate
      className="flex flex-col gap-3 sm:flex-row sm:items-start"
    >
      <div className="min-w-0 flex-1">
        <Input
          label="City"
          placeholder="e.g. Mysuru"
          maxLength={80}
          value={city}
          onChange={(e) => {
            setCity(e.target.value);
            if (error) setError("");
          }}
          error={error}
        />
      </div>

      <div className="sm:pt-[26px]">
        <Button
          type="submit"
          variant="primary"
          size="md"
          loading={loading}
          className="w-full sm:w-auto [&>span]:inline-flex [&>span]:items-center [&>span]:gap-2"
        >
          <Search className="h-4 w-4" />
          <span>Search</span>
        </Button>
      </div>
    </form>
  );
}
