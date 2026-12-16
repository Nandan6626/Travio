import { apiFetch } from "@/lib/api/client";

export function generatePlan(prompt) {
  return apiFetch("/plan/generate", {
    method: "POST",
    body: { prompt },
  });
}

export function listPlans({ limit = 5, offset = 0 } = {}) {
  const params = new URLSearchParams({
    limit: String(limit),
    offset: String(offset),
  });
  return apiFetch(`/plan/sessions?${params.toString()}`);
}

export function getPlan(id, { signal } = {}) {
  return apiFetch(`/plan/sessions/${id}`, { signal });
}

export function answerPlan(id, content) {
  return apiFetch(`/plan/sessions/${id}/messages`, {
    method: "POST",
    body: { content },
  });
}

export function deletePlan(id) {
  return apiFetch(`/plan/sessions/${id}`, {
    method: "DELETE",
  });
}

export function undoPlan(id) {
  return apiFetch(`/plan/sessions/${id}/undo`, {
    method: "POST",
  });
}

export function listVersions(id) {
  return apiFetch(`/plan/sessions/${id}/versions`);
}

export function getVersion(id, version) {
  return apiFetch(`/plan/sessions/${id}/versions/${version}`);
}

export function renamePlan(id, title) {
  return apiFetch(`/plan/sessions/${id}`, {
    method: "PATCH",
    body: { title },
  });
}
