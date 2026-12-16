import { formatTripDates } from "@/lib/itinerary";

export function tripToSnapshot(trip) {
  if (!trip || typeof trip !== "object") return null;

  const sortedDays = Array.isArray(trip.days)
    ? trip.days
        .slice()
        .sort((a, b) => (Number(a?.day_number) || 0) - (Number(b?.day_number) || 0))
    : [];

  return {
    schema_version: 1,
    title: trip.title || "Your trip",
    destination: {
      name: trip.destination_name || trip.title || "Destination",
      region: null,
      country: "India",
      lat: trip.destination_lat ?? null,
      lon: trip.destination_lon ?? null,
    },
    start_date: trip.start_date || null,
    num_days: trip.num_days ?? sortedDays.length,
    travelers: trip.travelers ?? 2,
    currency: trip.currency || "INR",
    budget: trip.budget || null,
    days: sortedDays.map((dayItem) => {
      const sortedItems = Array.isArray(dayItem?.items)
        ? dayItem.items
            .slice()
            .sort((a, b) => (Number(a?.position) || 0) - (Number(b?.position) || 0))
        : [];
      return {
        day: dayItem.day_number,
        date: dayItem.date || null,
        title: dayItem.title || `Day ${dayItem.day_number}`,
        summary: dayItem.summary || "",
        weather: dayItem.weather || null,
        route: dayItem.route || null,
        stops: sortedItems.map((item, idx) => ({
          id: item.id,
          order: item.position ?? idx + 1,
          name: item.name,
          category: item.category || "other",
          lat: item.lat,
          lon: item.lon,
          start_time: item.start_time || null,
          duration_min: item.duration_min ?? null,
          travel_from_prev_min: item.travel_from_prev_min ?? null,
          cost_estimate: item.cost_estimate ?? null,
          cost_kind: item.cost_kind || "estimated",
          notes: item.notes || null,
          place_id: item.place_id || null,
        })),
      };
    }),
    warnings: [],
    assumptions: [],
  };
}

export function conflictText(days) {
  if (!Array.isArray(days) || days.length === 0) return "";
  const sorted = [...new Set(days.map((d) => Number(d)).filter(Number.isFinite))].sort(
    (a, b) => a - b
  );
  if (sorted.length === 0) return "";
  if (sorted.length === 1) return `Day ${sorted[0]}`;
  if (sorted.length === 2) return `Days ${sorted[0]} and ${sorted[1]}`;
  const head = sorted.slice(0, -1).join(", ");
  const last = sorted[sorted.length - 1];
  return `Days ${head} and ${last}`;
}

export function formatRole(role) {
  if (role === "OWNER") return "Owner";
  if (role === "EDITOR") return "Can edit";
  if (role === "VIEWER") return "Can view";
  return role || "";
}

export function canEdit(role) {
  return role === "OWNER" || role === "EDITOR";
}

export function tripSummaryLine(trip) {
  if (!trip || typeof trip !== "object") return "";
  const daysNum = trip.num_days ?? trip.day_count ?? 0;
  const dates = formatTripDates(trip.start_date, daysNum);
  const parts = [
    trip.destination_name || null,
    dates,
    daysNum > 0 ? `${daysNum} ${daysNum === 1 ? "day" : "days"}` : null,
    typeof trip.travelers === "number"
      ? `${trip.travelers} ${trip.travelers === 1 ? "traveller" : "travellers"}`
      : null,
  ].filter(Boolean);
  return parts.join(" · ");
}
