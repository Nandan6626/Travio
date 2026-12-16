import { CATEGORIES } from "@/lib/explore";
import { CATEGORY_COLORS } from "@/lib/map/colors";

const TIME_RE = /^([01]\d|2[0-3]):([0-5]\d)$/;
const ISO_DATE_RE = /^(\d{4})-(\d{2})-(\d{2})$/;

const EXPLORE_CATEGORY_MAP = Object.fromEntries(
  CATEGORIES.map((c) => [
    c.id,
    { label: c.label, icon: c.icon, color: CATEGORY_COLORS[c.id] || "#0B8480" },
  ])
);

const EXTRA_CATEGORY_MAP = {
  transport: { label: "Transport", icon: "car", color: "#525775" },
  other: { label: "Other", icon: "map-pin", color: "#525775" },
};

export function parseTimeMinutes(hhmm) {
  if (typeof hhmm !== "string") return null;
  const match = TIME_RE.exec(hhmm.trim());
  if (!match) return null;
  return Number(match[1]) * 60 + Number(match[2]);
}

export function addMinutes(hhmm, minutes) {
  const start = parseTimeMinutes(hhmm);
  if (start === null) {
    return { time: "", nextDay: false };
  }
  const add =
    typeof minutes === "number" && Number.isFinite(minutes) && minutes >= 0
      ? Math.round(minutes)
      : 0;
  const total = start + add;
  if (total >= 24 * 60) {
    return { time: "23:59", nextDay: true };
  }
  const hrs = Math.floor(total / 60);
  const mins = total % 60;
  return {
    time: `${String(hrs).padStart(2, "0")}:${String(mins).padStart(2, "0")}`,
    nextDay: false,
  };
}

export function formatTimeRange(startTime, durationMin) {
  const startMin = parseTimeMinutes(startTime);
  if (startMin === null) return "";
  const cleanStart = startTime.trim();
  if (
    typeof durationMin !== "number" ||
    !Number.isFinite(durationMin) ||
    durationMin <= 0
  ) {
    return cleanStart;
  }
  const end = addMinutes(cleanStart, durationMin);
  if (!end.time) return cleanStart;
  return `${cleanStart}–${end.time}${end.nextDay ? " (+1)" : ""}`;
}

export function formatDuration(min) {
  if (typeof min !== "number" || !Number.isFinite(min) || min < 0) return "";
  const rounded = Math.round(min);
  if (rounded < 60) return `${rounded} min`;
  const hrs = Math.floor(rounded / 60);
  const rem = rounded % 60;
  if (rem === 0) return `${hrs} h`;
  return `${hrs} h ${rem} min`;
}

export function formatDistance(km) {
  if (typeof km !== "number" || !Number.isFinite(km) || km < 0) return "";
  if (km < 1) {
    return `${Math.round(km * 1000)} m`;
  }
  return `${km.toFixed(1)} km`;
}

export function formatMoney(amount, currency = "INR") {
  if (typeof amount !== "number" || !Number.isFinite(amount)) return "";
  const code =
    typeof currency === "string" && currency.trim().length === 3
      ? currency.trim().toUpperCase()
      : "INR";
  try {
    return new Intl.NumberFormat("en-IN", {
      style: "currency",
      currency: code,
      maximumFractionDigits: 0,
    }).format(amount);
  } catch {
    return `${code} ${Math.round(amount)}`;
  }
}

function parseUtcDate(isoDate) {
  if (typeof isoDate !== "string") return null;
  const match = ISO_DATE_RE.exec(isoDate.trim());
  if (!match) return null;
  const year = Number(match[1]);
  const month = Number(match[2]);
  const day = Number(match[3]);
  const date = new Date(Date.UTC(year, month - 1, day));
  if (
    date.getUTCFullYear() !== year ||
    date.getUTCMonth() !== month - 1 ||
    date.getUTCDate() !== day
  ) {
    return null;
  }
  return date;
}

const WEEKDAY_FMT = new Intl.DateTimeFormat("en-US", {
  weekday: "short",
  timeZone: "UTC",
});
const DAY_MONTH_FMT = new Intl.DateTimeFormat("en-GB", {
  day: "numeric",
  month: "short",
  timeZone: "UTC",
});
const DAY_ONLY_FMT = new Intl.DateTimeFormat("en-GB", {
  day: "numeric",
  timeZone: "UTC",
});
const MONTH_YEAR_FMT = new Intl.DateTimeFormat("en-GB", {
  month: "short",
  year: "numeric",
  timeZone: "UTC",
});

export function formatDayDate(isoDate) {
  const date = parseUtcDate(isoDate);
  if (!date) return "";
  return `${WEEKDAY_FMT.format(date)}, ${DAY_MONTH_FMT.format(date)}`;
}

export function formatTripDates(startDate, numDays) {
  const start = parseUtcDate(startDate);
  if (!start) return "Dates not set";
  const count =
    typeof numDays === "number" && Number.isFinite(numDays) && numDays >= 1
      ? Math.floor(numDays)
      : 1;
  const end = new Date(start.getTime());
  end.setUTCDate(end.getUTCDate() + (count - 1));

  const sameYear = start.getUTCFullYear() === end.getUTCFullYear();
  const sameMonth = sameYear && start.getUTCMonth() === end.getUTCMonth();

  if (count === 1) {
    return `${DAY_ONLY_FMT.format(start)} ${MONTH_YEAR_FMT.format(start)}`;
  }
  if (sameMonth) {
    return `${DAY_ONLY_FMT.format(start)}–${DAY_ONLY_FMT.format(end)} ${MONTH_YEAR_FMT.format(start)}`;
  }
  if (sameYear) {
    return `${DAY_MONTH_FMT.format(start)} – ${DAY_MONTH_FMT.format(end)} ${start.getUTCFullYear()}`;
  }
  return `${DAY_MONTH_FMT.format(start)} ${start.getUTCFullYear()} – ${DAY_MONTH_FMT.format(end)} ${end.getUTCFullYear()}`;
}

export function weatherIcon(summary) {
  if (typeof summary !== "string") return "mixed";
  const s = summary.toLowerCase();
  if (s.includes("thunder") || s.includes("storm")) return "storm";
  if (s.includes("snow") || s.includes("sleet")) return "snow";
  if (s.includes("fog") || s.includes("mist") || s.includes("haze")) return "fog";
  if (s.includes("rain") || s.includes("shower") || s.includes("drizzle")) {
    return "rain";
  }
  if (s.includes("cloud") || s.includes("overcast")) return "cloud";
  if (s.includes("clear") || s.includes("sun") || s.includes("warm") || s.includes("pleasant")) {
    return "sun";
  }
  return "mixed";
}

export function dayTotals(day) {
  const stops = Array.isArray(day?.stops) ? day.stops : [];
  let travelMin = 0;
  let activityMin = 0;
  let spend = 0;

  for (const stop of stops) {
    if (
      typeof stop?.travel_from_prev_min === "number" &&
      Number.isFinite(stop.travel_from_prev_min)
    ) {
      travelMin += stop.travel_from_prev_min;
    }
    if (
      typeof stop?.duration_min === "number" &&
      Number.isFinite(stop.duration_min)
    ) {
      activityMin += stop.duration_min;
    }
    if (
      typeof stop?.cost_estimate === "number" &&
      Number.isFinite(stop.cost_estimate)
    ) {
      spend += stop.cost_estimate;
    }
  }

  return {
    stops: stops.length,
    travelMin,
    activityMin,
    spend,
  };
}

const BUDGET_ROWS_META = [
  { key: "stay", label: "Stay" },
  { key: "food", label: "Food" },
  { key: "transport", label: "Transport" },
  { key: "activities", label: "Activities" },
  { key: "other", label: "Other" },
];

export function budgetRows(budget) {
  if (!budget || typeof budget !== "object") return [];
  const breakdown = budget.breakdown || {};
  const total =
    typeof budget.total_estimate === "number" &&
    Number.isFinite(budget.total_estimate) &&
    budget.total_estimate > 0
      ? budget.total_estimate
      : 0;

  return BUDGET_ROWS_META.map(({ key, label }) => {
    const raw = breakdown[key];
    const amount =
      typeof raw === "number" && Number.isFinite(raw) && raw >= 0 ? raw : 0;
    const pct = total > 0 ? Math.min(100, Math.round((amount / total) * 100)) : 0;
    return {
      key,
      label,
      amount,
      pct,
      empty: amount === 0,
    };
  });
}

export function categoryMeta(category) {
  if (typeof category !== "string") return EXTRA_CATEGORY_MAP.other;
  const key = category.trim().toLowerCase();
  return (
    EXPLORE_CATEGORY_MAP[key] ||
    EXTRA_CATEGORY_MAP[key] ||
    EXTRA_CATEGORY_MAP.other
  );
}

export function itineraryToText(snapshot) {
  if (!snapshot || typeof snapshot !== "object") return "";
  const currency = snapshot.currency || "INR";
  const dest = snapshot.destination || {};
  const place = [dest.name, dest.region].filter(Boolean).join(", ");
  const dates = formatTripDates(snapshot.start_date, snapshot.num_days);
  const daysCount = snapshot.num_days ?? (Array.isArray(snapshot.days) ? snapshot.days.length : 0);
  const travelersCount = snapshot.travelers ?? 1;

  const lines = [];
  lines.push(snapshot.title || dest.name || "Your trip");
  const metaParts = [
    place || null,
    dates,
    daysCount ? `${daysCount} ${daysCount === 1 ? "day" : "days"}` : null,
    `${travelersCount} ${travelersCount === 1 ? "traveller" : "travellers"}`,
  ].filter(Boolean);
  lines.push(metaParts.join(" · "));

  const days = Array.isArray(snapshot.days) ? snapshot.days : [];
  for (const day of days) {
    lines.push("");
    const dayDate = formatDayDate(day.date);
    const datePart = dayDate ? ` (${dayDate})` : "";
    lines.push(`Day ${day.day} — ${day.title || "Schedule"}${datePart}`);

    const stops = Array.isArray(day.stops) ? day.stops : [];
    for (let i = 0; i < stops.length; i++) {
      const stop = stops[i];
      if (i > 0 && typeof stop.travel_from_prev_min === "number") {
        const travelStr = formatDuration(stop.travel_from_prev_min);
        if (travelStr) {
          lines.push(`  ${travelStr} travel`);
        }
      }
      const timeStr = formatTimeRange(stop.start_time, stop.duration_min);
      const catLabel = categoryMeta(stop.category).label;
      const costStr =
        typeof stop.cost_estimate === "number" && stop.cost_estimate > 0
          ? ` — ${formatMoney(stop.cost_estimate, currency)}`
          : "";
      const prefix = timeStr ? `  ${timeStr} ` : "  ";
      lines.push(`${prefix}${stop.name || "Stop"} (${catLabel})${costStr}`);
    }
  }

  if (snapshot.budget && typeof snapshot.budget.total_estimate === "number") {
    const totalStr = formatMoney(snapshot.budget.total_estimate, currency);
    const ppStr =
      typeof snapshot.budget.per_person === "number"
        ? ` (${formatMoney(snapshot.budget.per_person, currency)} per person)`
        : "";
    lines.push("");
    lines.push(`Budget: about ${totalStr} total${ppStr}`);
  }

  lines.push("Made with Travio");
  return lines.join("\n");
}
