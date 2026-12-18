import { toFriendlyMessage } from "@/lib/api/errors";

export const SHARE_ERRORS = {
  rate_limited:
    "Too many people opened share links just now. Please wait a minute and try again.",
  share_not_found:
    "This share link is not valid or has been turned off by the trip owner.",
  sharing_off: "Turn on public sharing before resetting the link.",
  forbidden: "Only the trip owner can change public link settings.",
  network: "Can't reach the Travio server. Check your internet and try again.",
  timeout: "The server is taking too long. Please try again.",
  unavailable:
    "We couldn't load this shared trip right now. Please try again in a moment.",
};

export function shareErrorMessage(err) {
  const code = err?.code;
  if (code && SHARE_ERRORS[code]) {
    return SHARE_ERRORS[code];
  }
  if (err?.status === 429) return SHARE_ERRORS.rate_limited;
  if (err?.status === 404) return SHARE_ERRORS.share_not_found;
  if (err?.status === 403) return SHARE_ERRORS.forbidden;
  return toFriendlyMessage(err);
}

export function shareUrl(urlPath, origin = "") {
  if (typeof urlPath !== "string") return "";
  const trimmed = urlPath.trim();
  if (!trimmed) return "";
  if (trimmed.startsWith("http://") || trimmed.startsWith("https://")) {
    return trimmed;
  }
  const normalizedPath = trimmed.startsWith("/") ? trimmed : `/${trimmed}`;
  const cleanOrigin = (
    origin || (typeof window !== "undefined" ? window.location.origin : "")
  )
    .trim()
    .replace(/\/+$/, "");

  return cleanOrigin ? `${cleanOrigin}${normalizedPath}` : normalizedPath;
}

export function publicToSnapshot(pub) {
  if (!pub || typeof pub !== "object") return null;

  const days = Array.isArray(pub.days)
    ? pub.days.map((d) => {
        const stops = Array.isArray(d.stops)
          ? d.stops.map((s, idx) => ({
              id: `pub-d${d.day}-s${s.order ?? idx + 1}-${idx}`,
              order: s.order ?? idx + 1,
              name: s.name || "Stop",
              category: s.category || "sights",
              lat: s.lat,
              lon: s.lon,
              start_time: s.start_time || null,
              duration_min:
                typeof s.duration_min === "number" ? s.duration_min : null,
              travel_from_prev_min:
                typeof s.travel_from_prev_min === "number"
                  ? s.travel_from_prev_min
                  : null,
              cost_estimate: null,
              cost_kind: "estimated",
              notes: null,
              place_id: null,
            }))
          : [];
        return {
          day: d.day,
          date: d.date || null,
          title: d.title || `Day ${d.day}`,
          summary: d.summary || null,
          weather: d.weather || null,
          route: d.route || null,
          stops,
        };
      })
    : [];

  return {
    schema_version: 1,
    title: pub.title || pub.destination_name || "Shared trip",
    destination: {
      name: pub.destination_name || pub.title || "Trip",
      region: null,
      country: null,
      lat: typeof pub.destination_lat === "number" ? pub.destination_lat : null,
      lon: typeof pub.destination_lon === "number" ? pub.destination_lon : null,
    },
    start_date: pub.start_date || null,
    num_days: pub.num_days ?? days.length,
    travelers: pub.travelers ?? 1,
    currency: pub.currency || "INR",
    budget:
      pub.budget && typeof pub.budget === "object"
        ? {
            total_estimate: pub.budget.total_estimate,
            per_person: pub.budget.per_person,
            breakdown: pub.budget.breakdown || {},
            note: pub.budget.note || null,
          }
        : null,
    days,
    warnings: [],
    assumptions: [],
  };
}

export function sharePlanHref(pub) {
  const dest =
    typeof pub?.destination_name === "string"
      ? pub.destination_name.trim()
      : "";
  if (!dest) return "/plan";
  const days = Number(pub?.num_days) || 0;
  const prompt = days > 0 ? `${days} days in ${dest}` : `Trip to ${dest}`;
  return `/plan?q=${encodeURIComponent(prompt)}`;
}
