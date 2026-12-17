import { formatMoney } from "@/lib/itinerary";

export const COMMON_CURRENCIES = [
  "INR",
  "USD",
  "EUR",
  "GBP",
  "AED",
  "SGD",
  "THB",
];

export const BUDGET_CATEGORIES = [
  { key: "stay", label: "Stay", solidClass: "bg-primary" },
  { key: "food", label: "Food", solidClass: "bg-accent" },
  { key: "transport", label: "Transport", solidClass: "bg-success" },
  { key: "flights", label: "Flights", solidClass: "bg-primary/75" },
  { key: "activities", label: "Activities", solidClass: "bg-accent/75" },
  { key: "shopping", label: "Shopping", solidClass: "bg-success/75" },
  { key: "other", label: "Other", solidClass: "bg-text-muted" },
];

const CATEGORY_MAP = Object.fromEntries(
  BUDGET_CATEGORIES.map((item) => [item.key, item])
);

export function categoryStyle(key) {
  return CATEGORY_MAP[key] || CATEGORY_MAP.other;
}

export function formatAmount(amount, currency = "INR") {
  const num = typeof amount === "number" ? amount : Number(amount);
  if (!Number.isFinite(num)) return "";
  const code =
    typeof currency === "string" && currency.trim().length === 3
      ? currency.trim().toUpperCase()
      : "INR";

  if (code === "INR") {
    return formatMoney(Math.round(num), "INR");
  }

  try {
    return new Intl.NumberFormat("en-IN", {
      style: "currency",
      currency: code,
      minimumFractionDigits: 2,
      maximumFractionDigits: 2,
    }).format(num);
  } catch {
    return `${code} ${num.toFixed(2)}`;
  }
}

export function statusTone(status) {
  if (status === "under") return "verified";
  if (status === "near") return "estimated";
  if (status === "over") return "warning";
  return "neutral";
}

export function limitLabel(budget) {
  if (
    !budget ||
    budget.budget_limit === null ||
    budget.budget_limit === undefined
  ) {
    return "No budget set";
  }
  const currency = budget.currency || "INR";
  const diff = Number(budget.vs_limit);
  if (!Number.isFinite(diff)) return "No budget set";
  if (diff >= 0) {
    return `${formatAmount(diff, currency)} under your budget`;
  }
  return `${formatAmount(Math.abs(diff), currency)} over your budget`;
}

export function pctWidths(categories) {
  if (!Array.isArray(categories) || categories.length === 0) return [];
  const totals = categories.map((c) => Math.max(0, Number(c?.total) || 0));
  const grand = totals.reduce((acc, v) => acc + v, 0);

  if (grand <= 0) {
    return categories.map((c) => ({
      key: c.key,
      totalPct: 0,
      estimatedPct: 0,
      realPct: 0,
    }));
  }

  // Raw percentages with a minimum of 2 for non-zero rows
  const raw = totals.map((val) => {
    if (val <= 0) return 0;
    return Math.max(2, Math.round((val / grand) * 100));
  });

  // Scale down proportionally if sum exceeds 100
  let sum = raw.reduce((a, b) => a + b, 0);
  if (sum > 100) {
    let over = sum - 100;
    // Trim from largest bars first while keeping non-zero bars >= 2
    const indices = raw
      .map((v, i) => ({ v, i }))
      .sort((a, b) => b.v - a.v)
      .map((x) => x.i);
    for (const idx of indices) {
      if (over <= 0) break;
      if (raw[idx] > 2) {
        const take = Math.min(over, raw[idx] - 2);
        raw[idx] -= take;
        over -= take;
      }
    }
  }

  return categories.map((c, idx) => {
    const totalPct = raw[idx];
    const total = totals[idx];
    if (total <= 0 || totalPct <= 0) {
      return { key: c.key, totalPct: 0, estimatedPct: 0, realPct: 0 };
    }
    const planned = Math.max(0, Number(c?.planned) || 0);
    const estShare = Math.min(1, planned / total);
    const estimatedPct = Math.round(totalPct * estShare);
    const realPct = Math.max(0, totalPct - estimatedPct);
    return {
      key: c.key,
      totalPct,
      estimatedPct,
      realPct,
    };
  });
}

export function groupLines(lines) {
  const groups = { planned: [], booking: [], expense: [] };
  if (!Array.isArray(lines)) return groups;
  for (const line of lines) {
    if (!line || typeof line !== "object") continue;
    if (line.source === "planned") groups.planned.push(line);
    else if (line.source === "booking") groups.booking.push(line);
    else if (line.source === "expense") groups.expense.push(line);
  }
  return groups;
}

export function expenseDefaults(trip, day = null, todayIso = "") {
  const currency =
    typeof trip?.currency === "string" && trip.currency.trim().length === 3
      ? trip.currency.trim().toUpperCase()
      : "INR";

  let spentOn = "";
  if (day?.date) {
    spentOn = String(day.date);
  } else if (todayIso && trip?.start_date) {
    spentOn = String(trip.start_date);
  } else if (trip?.start_date) {
    spentOn = String(trip.start_date);
  } else if (todayIso) {
    spentOn = String(todayIso);
  }

  return {
    title: "",
    category: "food",
    amount: "",
    currency,
    spentOn,
    dayId: day?.id || "",
    itemId: "",
    paidBy: "",
    notes: "",
  };
}
