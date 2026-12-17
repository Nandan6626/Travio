import { apiFetch } from "@/lib/api/client";

export function getTravelProfile({ signal } = {}) {
  return apiFetch("/me/travel-profile", { signal });
}

export function putTravelProfile(payload) {
  return apiFetch("/me/travel-profile", {
    method: "PUT",
    body: JSON.stringify(payload),
  });
}

export function deleteTravelProfile() {
  return apiFetch("/me/travel-profile", {
    method: "DELETE",
  });
}
