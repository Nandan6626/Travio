import { apiFetch } from "@/lib/api/client";

export function listTrips({
  when = "upcoming",
  q = "",
  limit = 20,
  offset = 0,
} = {}) {
  const params = new URLSearchParams({
    when: String(when || "upcoming"),
    limit: String(limit),
    offset: String(offset),
  });
  const cleanQ = typeof q === "string" ? q.trim() : "";
  if (cleanQ) {
    params.set("q", cleanQ);
  }
  return apiFetch(`/trips?${params.toString()}`);
}

export function createTrip(body) {
  return apiFetch("/trips", {
    method: "POST",
    body,
  });
}

export function getTrip(id, { signal } = {}) {
  return apiFetch(`/trips/${id}`, { signal });
}

export function updateTrip(id, body) {
  return apiFetch(`/trips/${id}`, {
    method: "PATCH",
    body,
  });
}

export function deleteTrip(id) {
  return apiFetch(`/trips/${id}`, {
    method: "DELETE",
  });
}

export function applyPlan(sessionId, body) {
  return apiFetch(`/plan/sessions/${sessionId}/apply`, {
    method: "POST",
    body,
  });
}
