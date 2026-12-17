import { apiFetch } from "@/lib/api/client";

export function listSavedPlaces({
  city,
  collection,
  category,
  limit = 100,
  offset = 0,
} = {}) {
  const params = new URLSearchParams();
  if (city) params.set("city", city);
  if (collection) params.set("collection", collection);
  if (category) params.set("category", category);
  params.set("limit", String(limit));
  params.set("offset", String(offset));
  return apiFetch(`/me/saved-places?${params.toString()}`);
}

export function savePlace(payload) {
  return apiFetch("/me/saved-places", {
    method: "POST",
    body: payload,
  });
}

export function updateSavedPlace(id, body) {
  return apiFetch(`/me/saved-places/${id}`, {
    method: "PATCH",
    body,
  });
}

export function removeSavedPlace(id) {
  return apiFetch(`/me/saved-places/${id}`, {
    method: "DELETE",
  });
}

export function removeSavedPlaceByKey(placeKey) {
  const params = new URLSearchParams({ place_key: placeKey });
  return apiFetch(`/me/saved-places?${params.toString()}`, {
    method: "DELETE",
  });
}

export function listSavedCollections() {
  return apiFetch("/me/saved-places/collections");
}

export function lookupSavedPlaces(placeKeys) {
  return apiFetch("/me/saved-places/lookup", {
    method: "POST",
    body: { place_keys: placeKeys },
  });
}
