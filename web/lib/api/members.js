import { apiFetch } from "@/lib/api/client";

export function listMembers(tripId) {
  return apiFetch(`/trips/${tripId}/members`);
}

export function changeMemberRole(tripId, userId, role) {
  return apiFetch(`/trips/${tripId}/members/${userId}`, {
    method: "PATCH",
    body: { role },
  });
}

export function removeOrLeaveMember(tripId, userId) {
  return apiFetch(`/trips/${tripId}/members/${userId}`, {
    method: "DELETE",
  });
}
