import { formatDuration, formatMoney } from "@/lib/itinerary";

const ISO_DURATION_RE =
  /^P(?:(\d+)D)?(?:T(?:(\d+)H)?(?:(\d+)M)?(?:(\d+)S)?)?$/;
const ISO_DATE_RE = /^(\d{4})-(\d{2})-(\d{2})$/;

export const CABIN_OPTIONS = [
  { value: "economy", label: "Economy" },
  { value: "premium_economy", label: "Premium Economy" },
  { value: "business", label: "Business" },
  { value: "first", label: "First" },
];

export function parseIsoDurationMinutes(iso) {
  if (typeof iso !== "string") return null;
  const match = ISO_DURATION_RE.exec(iso.trim());
  if (!match) return null;
  const days = Number(match[1] || 0);
  const hours = Number(match[2] || 0);
  const mins = Number(match[3] || 0);
  const secs = Number(match[4] || 0);
  return days * 1440 + hours * 60 + mins + (secs >= 30 ? 1 : 0);
}

export function formatFlightDuration(slice) {
  if (!slice) return "";
  const min =
    typeof slice.duration_min === "number" && Number.isFinite(slice.duration_min)
      ? slice.duration_min
      : parseIsoDurationMinutes(slice.duration);
  return formatDuration(min);
}

export function formatFlightTime(isoTimestamp, { timeZone = "Asia/Kolkata" } = {}) {
  if (typeof isoTimestamp !== "string" || !isoTimestamp.trim()) return "";
  const date = new Date(isoTimestamp);
  if (Number.isNaN(date.getTime())) return "";
  try {
    return new Intl.DateTimeFormat("en-GB", {
      hour: "2-digit",
      minute: "2-digit",
      hour12: false,
      timeZone,
    }).format(date);
  } catch {
    return "";
  }
}

export function formatFlightShortDate(isoTimestamp, { timeZone = "Asia/Kolkata" } = {}) {
  if (typeof isoTimestamp !== "string" || !isoTimestamp.trim()) return "";
  const date = new Date(isoTimestamp);
  if (Number.isNaN(date.getTime())) return "";
  try {
    return new Intl.DateTimeFormat("en-GB", {
      day: "numeric",
      month: "short",
      timeZone,
    }).format(date);
  } catch {
    return "";
  }
}

export function formatStayDate(isoDate) {
  if (typeof isoDate !== "string") return "";
  const match = ISO_DATE_RE.exec(isoDate.trim());
  if (!match) return "";
  const d = new Date(Date.UTC(Number(match[1]), Number(match[2]) - 1, Number(match[3])));
  if (Number.isNaN(d.getTime())) return "";
  return new Intl.DateTimeFormat("en-GB", {
    day: "numeric",
    month: "short",
    year: "numeric",
    timeZone: "UTC",
  }).format(d);
}

export function stopsLabel(stops) {
  const n = Number(stops);
  if (!Number.isFinite(n) || n <= 0) return "Nonstop";
  if (n === 1) return "1 stop";
  return `${Math.floor(n)} stops`;
}

export function isOfferExpired(item, nowMs = Date.now()) {
  if (!item) return true;
  if (item.available === false || item.expired === true) return true;
  if (!item.expires_at) return false;
  const exp = new Date(item.expires_at).getTime();
  if (Number.isNaN(exp)) return false;
  return exp <= nowMs;
}

export function formatExpiryCountdown(expiresAt, nowMs = Date.now()) {
  if (!expiresAt) return "";
  const exp = new Date(expiresAt).getTime();
  if (Number.isNaN(exp)) return "";
  const diffMs = exp - nowMs;
  if (diffMs <= 0) return "Expired";
  const mins = Math.floor(diffMs / 60000);
  if (mins < 1) return "Expires in <1 min";
  if (mins < 60) return `Expires in ${mins} min`;
  const hrs = Math.floor(mins / 60);
  const remMins = mins % 60;
  if (hrs < 24) {
    return remMins > 0 ? `Expires in ${hrs} h ${remMins} min` : `Expires in ${hrs} h`;
  }
  const days = Math.floor(hrs / 24);
  return `Expires in ${days} d`;
}

export function formatFlightPrice(totalAmount, currency = "INR") {
  const num = Number(totalAmount);
  if (!Number.isFinite(num)) return String(totalAmount || "");
  return formatMoney(num, currency);
}

export function stayNights(checkIn, checkOut) {
  if (typeof checkIn !== "string" || typeof checkOut !== "string") return 0;
  const m1 = ISO_DATE_RE.exec(checkIn.trim());
  const m2 = ISO_DATE_RE.exec(checkOut.trim());
  if (!m1 || !m2) return 0;
  const t1 = Date.UTC(Number(m1[1]), Number(m1[2]) - 1, Number(m1[3]));
  const t2 = Date.UTC(Number(m2[1]), Number(m2[2]) - 1, Number(m2[3]));
  const diff = Math.round((t2 - t1) / 86400000);
  return diff > 0 ? diff : 0;
}

export function buildAirportLabel(airport) {
  if (!airport) return "";
  return `${airport.iata} — ${airport.city} · ${airport.name}`;
}

export function defaultFlightDates(trip) {
  if (!trip?.start_date) {
    return { departureDate: "", returnDate: "" };
  }
  const departureDate = String(trip.start_date);
  const days = Number(trip.num_days);
  if (!Number.isFinite(days) || days <= 1) {
    return { departureDate, returnDate: "" };
  }
  const m = ISO_DATE_RE.exec(departureDate);
  if (!m) return { departureDate, returnDate: "" };
  const end = new Date(Date.UTC(Number(m[1]), Number(m[2]) - 1, Number(m[3])));
  end.setUTCDate(end.getUTCDate() + Math.floor(days) - 1);
  return {
    departureDate,
    returnDate: end.toISOString().slice(0, 10),
  };
}

export function flightConditionLabels(conditions) {
  const labels = [];
  if (conditions?.refundable_before_departure === true) {
    labels.push("Refundable before departure");
  } else if (conditions?.refundable_before_departure === false) {
    labels.push("Non-refundable");
  }
  if (conditions?.changeable_before_departure === true) {
    labels.push("Changes allowed");
  } else if (conditions?.changeable_before_departure === false) {
    labels.push("No pre-departure changes");
  }
  return labels.length > 0 ? labels : ["Standard airline fare conditions"];
}
