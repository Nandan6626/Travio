function stopIdentity(stop) {
  if (stop && typeof stop.place_id === "string" && stop.place_id.trim()) {
    return `pid:${stop.place_id.trim()}`;
  }
  const name =
    typeof stop?.name === "string" ? stop.name.trim().toLowerCase() : "";
  const lat =
    typeof stop?.lat === "number" && Number.isFinite(stop.lat)
      ? stop.lat.toFixed(4)
      : "0.0000";
  const lon =
    typeof stop?.lon === "number" && Number.isFinite(stop.lon)
      ? stop.lon.toFixed(4)
      : "0.0000";
  return `name:${name}:${lat}:${lon}`;
}

function indexStops(itinerary) {
  const entries = new Map();
  if (!itinerary || typeof itinerary !== "object" || !Array.isArray(itinerary.days)) {
    return entries;
  }

  const seenCounts = new Map();
  for (const dayItem of itinerary.days) {
    if (!dayItem || !Array.isArray(dayItem.stops)) continue;
    const dayNum = Number(dayItem.day) || 1;
    for (let idx = 0; idx < dayItem.stops.length; idx++) {
      const stop = dayItem.stops[idx];
      if (!stop || typeof stop !== "object") continue;
      const baseKey = stopIdentity(stop);
      const count = seenCounts.get(baseKey) || 0;
      seenCounts.set(baseKey, count + 1);
      const key = count === 0 ? baseKey : `${baseKey}#${count}`;
      const order = Number(stop.order) || idx + 1;
      entries.set(key, { day: dayNum, order, stop });
    }
  }
  return entries;
}

export function diffItineraries(before, after) {
  const added = [];
  const removed = [];
  const moved = [];
  const retimed = [];
  const changedStopIds = new Set();
  const stopChanges = new Map();

  if (!before || !after) {
    return {
      added,
      removed,
      moved,
      retimed,
      daysChanged: false,
      count: 0,
      changedStopIds,
      stopChanges,
    };
  }

  const beforeMap = indexStops(before);
  const afterMap = indexStops(after);

  for (const [key, curr] of afterMap.entries()) {
    const prev = beforeMap.get(key);
    if (!prev) {
      added.push({ day: curr.day, stop: curr.stop });
      if (curr.stop.id) {
        changedStopIds.add(curr.stop.id);
        stopChanges.set(curr.stop.id, "added");
      }
      continue;
    }

    if (prev.day !== curr.day || prev.order !== curr.order) {
      moved.push({
        stop: curr.stop,
        fromDay: prev.day,
        toDay: curr.day,
        fromOrder: prev.order,
        toOrder: curr.order,
      });
      if (curr.stop.id) {
        changedStopIds.add(curr.stop.id);
        stopChanges.set(curr.stop.id, "moved");
      }
    } else if ((prev.stop.start_time || null) !== (curr.stop.start_time || null)) {
      retimed.push({
        day: curr.day,
        stop: curr.stop,
        from: prev.stop.start_time || null,
        to: curr.stop.start_time || null,
      });
      if (curr.stop.id) {
        changedStopIds.add(curr.stop.id);
        stopChanges.set(curr.stop.id, "retimed");
      }
    }
  }

  for (const [key, prev] of beforeMap.entries()) {
    if (!afterMap.has(key)) {
      removed.push({ day: prev.day, stop: prev.stop });
    }
  }

  const count = added.length + removed.length + moved.length + retimed.length;
  const beforeDayCount = Array.isArray(before.days) ? before.days.length : 0;
  const afterDayCount = Array.isArray(after.days) ? after.days.length : 0;
  const daysChanged = count > 0 || beforeDayCount !== afterDayCount;

  return {
    added,
    removed,
    moved,
    retimed,
    daysChanged,
    count,
    changedStopIds,
    stopChanges,
  };
}
