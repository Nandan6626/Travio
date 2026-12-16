import { apiFetch } from "@/lib/api/client";

export function searchPlaces({
  city,
  category = "food",
  limit = 20,
  offset = 0,
  signal,
} = {}) {
  const params = new URLSearchParams({
    city: String(city || ""),
    category: String(category || "food"),
    limit: String(limit),
    offset: String(offset),
  });
  return apiFetch(`/places/search?${params.toString()}`, { signal });
}

export function getPlace(id, { signal } = {}) {
  return apiFetch(`/places/${encodeURIComponent(String(id || ""))}`, {
    signal,
  });
}
