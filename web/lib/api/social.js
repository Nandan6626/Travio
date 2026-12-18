import { apiFetch } from "@/lib/api/client";

export function getSocialSummary(tripId) {
  return apiFetch(`/trips/${tripId}/social`);
}

export function voteStop(tripId, itemId) {
  return apiFetch(`/trips/${tripId}/items/${itemId}/vote`, {
    method: "PUT",
  });
}

export function unvoteStop(tripId, itemId) {
  return apiFetch(`/trips/${tripId}/items/${itemId}/vote`, {
    method: "DELETE",
  });
}

export function listComments(tripId, { dayId = "general", limit = 100, before } = {}) {
  const params = new URLSearchParams();
  params.set("day_id", dayId || "general");
  if (limit) params.set("limit", String(limit));
  if (before) params.set("before", before);
  return apiFetch(`/trips/${tripId}/comments?${params.toString()}`);
}

export function addComment(tripId, { dayId = null, body }) {
  return apiFetch(`/trips/${tripId}/comments`, {
    method: "POST",
    body: {
      day_id: dayId === "general" ? null : dayId,
      body,
    },
  });
}

export function editComment(tripId, commentId, body) {
  return apiFetch(`/trips/${tripId}/comments/${commentId}`, {
    method: "PATCH",
    body: { body },
  });
}

export function deleteComment(tripId, commentId) {
  return apiFetch(`/trips/${tripId}/comments/${commentId}`, {
    method: "DELETE",
  });
}
