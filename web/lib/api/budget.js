import { apiFetch } from "@/lib/api/client";

export function getTripBudget(tripId, { signal } = {}) {
  return apiFetch(`/trips/${encodeURIComponent(tripId)}/budget`, { signal });
}

export function getTripExpenses(tripId, { signal } = {}) {
  return apiFetch(`/trips/${encodeURIComponent(tripId)}/expenses`, { signal });
}

export function createTripExpense(tripId, payload) {
  return apiFetch(`/trips/${encodeURIComponent(tripId)}/expenses`, {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export function updateTripExpense(tripId, expenseId, payload) {
  return apiFetch(
    `/trips/${encodeURIComponent(tripId)}/expenses/${encodeURIComponent(expenseId)}`,
    {
      method: "PATCH",
      body: JSON.stringify(payload),
    }
  );
}

export function deleteTripExpense(tripId, expenseId) {
  return apiFetch(
    `/trips/${encodeURIComponent(tripId)}/expenses/${encodeURIComponent(expenseId)}`,
    { method: "DELETE" }
  );
}

export function updateTripBudgetLimit(tripId, { budgetLimit, baseUpdatedAt }) {
  return apiFetch(`/trips/${encodeURIComponent(tripId)}/budget-limit`, {
    method: "PATCH",
    body: JSON.stringify({
      budget_limit: budgetLimit,
      base_updated_at: baseUpdatedAt,
    }),
  });
}
