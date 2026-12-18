import { apiFetch } from "@/lib/api/client";

export function getSharing(tripId) {
  return apiFetch(`/trips/${tripId}/sharing`);
}

export function updateSharing(tripId, { enabled, show_budget }) {
  return apiFetch(`/trips/${tripId}/sharing`, {
    method: "PUT",
    body: { enabled: Boolean(enabled), show_budget: Boolean(show_budget) },
  });
}

export function resetShareLink(tripId) {
  return apiFetch(`/trips/${tripId}/sharing/reset`, {
    method: "POST",
  });
}
