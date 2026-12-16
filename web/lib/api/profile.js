import { apiFetch } from "@/lib/api/client";

export function getMe() {
  return apiFetch("/me");
}

export function updateMe(data) {
  return apiFetch("/me", {
    method: "PATCH",
    body: data,
  });
}
