const TIME_RE = /^([01]\d|2[0-3]):([0-5]\d)$/;
const HM_RE = /^(?:(\d+)\s*h)?\s*(?:(\d+)\s*m(?:in)?)?$/i;
const COLON_DUR_RE = /^(\d{1,2}):([0-5]\d)$/;

export function validateTime(value) {
  return typeof value === "string" && TIME_RE.test(value);
}

export function parseDuration(input) {
  if (typeof input === "number" && Number.isFinite(input)) {
    const rounded = Math.round(input);
    return rounded >= 0 && rounded <= 720 ? rounded : null;
  }
  if (typeof input !== "string") return null;
  const trimmed = input.trim();
  if (!trimmed) return null;

  if (/^\d+$/.test(trimmed)) {
    const mins = Number(trimmed);
    return mins >= 0 && mins <= 720 ? mins : null;
  }

  const colonMatch = COLON_DUR_RE.exec(trimmed);
  if (colonMatch) {
    const mins = Number(colonMatch[1]) * 60 + Number(colonMatch[2]);
    return mins >= 0 && mins <= 720 ? mins : null;
  }

  const hmMatch = HM_RE.exec(trimmed);
  if (hmMatch && (hmMatch[1] !== undefined || hmMatch[2] !== undefined)) {
    const hrs = hmMatch[1] ? Number(hmMatch[1]) : 0;
    const mins = hmMatch[2] ? Number(hmMatch[2]) : 0;
    const total = hrs * 60 + mins;
    return total >= 0 && total <= 720 ? total : null;
  }

  return null;
}

export function nextStartTime(lastItem) {
  if (!lastItem || !validateTime(lastItem.start_time)) {
    return "09:00";
  }
  const [hh, mm] = lastItem.start_time.split(":").map(Number);
  const dur =
    typeof lastItem.duration_min === "number" &&
    Number.isFinite(lastItem.duration_min) &&
    lastItem.duration_min >= 0
      ? lastItem.duration_min
      : 60;
  const total = Math.min(23 * 60 + 59, hh * 60 + mm + dur + 30);
  return `${String(Math.floor(total / 60)).padStart(2, "0")}:${String(
    total % 60
  ).padStart(2, "0")}`;
}

export function reorderWithin(items, fromIndex, toIndex) {
  if (!Array.isArray(items)) return [];
  const len = items.length;
  if (
    fromIndex === toIndex ||
    fromIndex < 0 ||
    fromIndex >= len ||
    toIndex < 0 ||
    toIndex >= len
  ) {
    return items.map((item, idx) => ({ ...item, position: idx + 1 }));
  }

  const copy = items.slice();
  const [moved] = copy.splice(fromIndex, 1);
  copy.splice(toIndex, 0, moved);
  return copy.map((item, idx) => ({ ...item, position: idx + 1 }));
}

export function moveItem(days, itemId, toDayId, toIndex) {
  if (!Array.isArray(days)) return [];

  let foundItem = null;
  let fromDayId = null;
  for (const day of days) {
    const items = Array.isArray(day?.items) ? day.items : [];
    const match = items.find((i) => i.id === itemId);
    if (match) {
      foundItem = match;
      fromDayId = day.id;
      break;
    }
  }

  if (!foundItem || !days.some((d) => d.id === toDayId)) {
    return days;
  }

  if (fromDayId === toDayId) {
    return days.map((day) => {
      if (day.id !== toDayId) return day;
      const items = Array.isArray(day.items) ? day.items : [];
      const fromIdx = items.findIndex((i) => i.id === itemId);
      const clampedTo = Math.max(0, Math.min(items.length - 1, toIndex));
      return {
        ...day,
        items: reorderWithin(items, fromIdx, clampedTo),
      };
    });
  }

  return days.map((day) => {
    const items = Array.isArray(day.items) ? day.items : [];
    if (day.id === fromDayId) {
      const remaining = items
        .filter((i) => i.id !== itemId)
        .map((item, idx) => ({ ...item, position: idx + 1 }));
      return { ...day, items: remaining };
    }
    if (day.id === toDayId) {
      const clampedTo = Math.max(0, Math.min(items.length, toIndex));
      const next = items.slice();
      next.splice(clampedTo, 0, foundItem);
      return {
        ...day,
        items: next.map((item, idx) => ({ ...item, position: idx + 1 })),
      };
    }
    return day;
  });
}

export function applyOrderLocally(trip, dayId, itemIds) {
  if (!trip || !Array.isArray(trip.days) || !Array.isArray(itemIds)) {
    return trip;
  }

  const byId = new Map();
  for (const day of trip.days) {
    for (const item of day.items || []) {
      byId.set(item.id, item);
    }
  }

  const movedSet = new Set(itemIds);
  const newTargetItems = itemIds
    .map((id) => byId.get(id))
    .filter(Boolean)
    .map((item, idx) => ({ ...item, position: idx + 1 }));

  const nextDays = trip.days.map((day) => {
    if (day.id === dayId) {
      return { ...day, items: newTargetItems };
    }
    const remaining = (day.items || [])
      .filter((item) => !movedSet.has(item.id))
      .map((item, idx) => ({ ...item, position: idx + 1 }));
    return { ...day, items: remaining };
  });

  return { ...trip, days: nextDays };
}

export function isStaleError(err) {
  return Boolean(
    err &&
      err.status === 409 &&
      (err.code === "stale" || err.body?.code === "stale")
  );
}
