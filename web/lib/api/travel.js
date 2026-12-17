import { apiFetch } from "@/lib/api/client";

export function searchAirports({ q = "", limit = 20, signal } = {}) {
  const params = new URLSearchParams({ limit: String(limit) });
  if (q && q.trim()) {
    params.set("q", q.trim());
  }
  return apiFetch(`/airports?${params.toString()}`, { signal });
}

export function getNearestAirports({ lat, lon, limit = 3, signal } = {}) {
  const params = new URLSearchParams({
    lat: String(lat),
    lon: String(lon),
    limit: String(limit),
  });
  return apiFetch(`/airports/nearest?${params.toString()}`, { signal });
}

export function getTripTravel(tripId, { signal } = {}) {
  return apiFetch(`/trips/${encodeURIComponent(tripId)}/travel`, { signal });
}

export function searchTripFlights(tripId, payload, { signal } = {}) {
  return apiFetch(`/trips/${encodeURIComponent(tripId)}/flights/search`, {
    method: "POST",
    body: JSON.stringify(payload),
    signal,
  });
}

export function saveTripFlight(tripId, offerId) {
  return apiFetch(`/trips/${encodeURIComponent(tripId)}/flights`, {
    method: "POST",
    body: JSON.stringify({ offer_id: offerId }),
  });
}

export function refreshTripFlight(tripId, flightId) {
  return apiFetch(
    `/trips/${encodeURIComponent(tripId)}/flights/${encodeURIComponent(flightId)}/refresh`,
    { method: "POST" }
  );
}

export function deleteTripFlight(tripId, flightId) {
  return apiFetch(
    `/trips/${encodeURIComponent(tripId)}/flights/${encodeURIComponent(flightId)}`,
    { method: "DELETE" }
  );
}

export function createTripStay(tripId, payload) {
  return apiFetch(`/trips/${encodeURIComponent(tripId)}/stays`, {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export function updateTripStay(tripId, stayId, payload) {
  return apiFetch(
    `/trips/${encodeURIComponent(tripId)}/stays/${encodeURIComponent(stayId)}`,
    {
      method: "PATCH",
      body: JSON.stringify(payload),
    }
  );
}

export function deleteTripStay(tripId, stayId) {
  return apiFetch(
    `/trips/${encodeURIComponent(tripId)}/stays/${encodeURIComponent(stayId)}`,
    { method: "DELETE" }
  );
}
