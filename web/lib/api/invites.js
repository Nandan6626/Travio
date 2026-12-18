import { apiFetch } from "@/lib/api/client";

export function createInvite(tripId, body) {
  return apiFetch(`/trips/${tripId}/invites`, {
    method: "POST",
    body,
  });
}

export function listInvites(tripId) {
  return apiFetch(`/trips/${tripId}/invites`);
}

export function revokeInvite(tripId, inviteId) {
  return apiFetch(`/trips/${tripId}/invites/${inviteId}`, {
    method: "DELETE",
  });
}

export function previewInvite(token) {
  return apiFetch("/invites/preview", {
    method: "POST",
    body: { token },
  });
}

export function acceptInvite(token) {
  return apiFetch("/invites/accept", {
    method: "POST",
    body: { token },
  });
}
