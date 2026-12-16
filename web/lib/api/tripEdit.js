import { apiFetch } from "@/lib/api/client";

export function addDay(tripId, baseUpdatedAt, body = {}) {
  return apiFetch(`/trips/${tripId}/days`, {
    method: "POST",
    body: {
      base_updated_at: baseUpdatedAt,
      ...body,
    },
  });
}

export function updateDay(tripId, dayId, baseUpdatedAt, body) {
  return apiFetch(`/trips/${tripId}/days/${dayId}`, {
    method: "PATCH",
    body: {
      base_updated_at: baseUpdatedAt,
      ...body,
    },
  });
}

export function deleteDay(tripId, dayId, baseUpdatedAt) {
  const qs = new URLSearchParams({ base_updated_at: baseUpdatedAt }).toString();
  return apiFetch(`/trips/${tripId}/days/${dayId}?${qs}`, {
    method: "DELETE",
  });
}

export function addItem(tripId, dayId, baseUpdatedAt, item) {
  return apiFetch(`/trips/${tripId}/days/${dayId}/items`, {
    method: "POST",
    body: {
      base_updated_at: baseUpdatedAt,
      ...item,
    },
  });
}

export function updateItem(tripId, itemId, baseUpdatedAt, body) {
  return apiFetch(`/trips/${tripId}/items/${itemId}`, {
    method: "PATCH",
    body: {
      base_updated_at: baseUpdatedAt,
      ...body,
    },
  });
}

export function deleteItem(tripId, itemId, baseUpdatedAt) {
  const qs = new URLSearchParams({ base_updated_at: baseUpdatedAt }).toString();
  return apiFetch(`/trips/${tripId}/items/${itemId}?${qs}`, {
    method: "DELETE",
  });
}

export function setDayOrder(tripId, dayId, baseUpdatedAt, itemIds) {
  return apiFetch(`/trips/${tripId}/days/${dayId}/order`, {
    method: "PUT",
    body: {
      base_updated_at: baseUpdatedAt,
      item_ids: itemIds,
    },
  });
}
