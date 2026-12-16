import { ApiError, toFriendlyMessage } from "@/lib/api/errors";
import { cleanStops, isValidCoord } from "@/lib/map/geo";

export const PLAN_STEPS = [
  { key: "understanding", label: "Understanding your trip" },
  { key: "finding_places", label: "Finding places" },
  { key: "checking_weather", label: "Checking weather" },
  { key: "building_days", label: "Building your days" },
  { key: "checking_budget", label: "Checking the budget" },
];

export const ACTIVE_STATUSES = ["PENDING", "RUNNING"];

const UUID_RE =
  /^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i;

export function isUuid(value) {
  return typeof value === "string" && UUID_RE.test(value);
}

export function isActiveStatus(status) {
  return ACTIVE_STATUSES.includes(status);
}

export function canEditPlan(session) {
  return Boolean(session && session.status === "READY");
}

export function canUndo(session) {
  return Boolean(session && session.status === "READY" && session.can_undo);
}

export function planCardSubtitle(session) {
  if (!session || typeof session !== "object") return "";
  if (session.status === "NEEDS_INPUT") return "Needs your answer";
  if (session.status === "PENDING" || session.status === "RUNNING") {
    return "Planning…";
  }
  if (session.status === "FAILED") return "Couldn't finish";

  const parts = [];
  if (typeof session.destination_name === "string" && session.destination_name.trim()) {
    parts.push(session.destination_name.trim());
  }
  if (typeof session.num_days === "number" && session.num_days > 0) {
    parts.push(`${session.num_days} ${session.num_days === 1 ? "day" : "days"}`);
  }
  return parts.join(" · ");
}

export function stepStates(session) {
  const status = session?.status || "PENDING";

  if (status === "READY") {
    return PLAN_STEPS.map((step) => ({ ...step, state: "done" }));
  }

  if (status === "NEEDS_INPUT") {
    return PLAN_STEPS.map((step) => ({ ...step, state: "waiting" }));
  }

  if (status === "PENDING") {
    return PLAN_STEPS.map((step, index) => ({
      ...step,
      state: index === 0 ? "active" : "waiting",
    }));
  }

  const foundIndex = PLAN_STEPS.findIndex((s) => s.key === session?.step);
  const currentIndex = foundIndex >= 0 ? foundIndex : 0;

  if (status === "FAILED") {
    return PLAN_STEPS.map((step, index) => {
      if (index < currentIndex) return { ...step, state: "done" };
      if (index === currentIndex) return { ...step, state: "failed" };
      return { ...step, state: "waiting" };
    });
  }

  return PLAN_STEPS.map((step, index) => {
    if (index < currentIndex) return { ...step, state: "done" };
    if (index === currentIndex) return { ...step, state: "active" };
    return { ...step, state: "waiting" };
  });
}

export function shouldPoll(session, startedAtMs, nowMs, maxMs = 180000) {
  if (!session || !isActiveStatus(session.status)) return false;
  if (typeof startedAtMs !== "number" || typeof nowMs !== "number") return false;
  return nowMs - startedAtMs < maxMs;
}

export function pollInterval(session) {
  if (!session || !isActiveStatus(session.status)) return 0;
  const ms = session.poll_after_ms;
  if (
    typeof ms === "number" &&
    Number.isFinite(ms) &&
    ms >= 1000 &&
    ms <= 10000
  ) {
    return ms;
  }
  return 2000;
}

export function snapshotToStops(snapshot) {
  if (!snapshot || typeof snapshot !== "object" || !Array.isArray(snapshot.days)) {
    return [];
  }

  const rawStops = [];
  for (const dayItem of snapshot.days) {
    if (!dayItem || !Array.isArray(dayItem.stops)) continue;
    const dayNum = Number(dayItem.day) || 1;
    for (let idx = 0; idx < dayItem.stops.length; idx++) {
      const stop = dayItem.stops[idx];
      if (!stop || typeof stop !== "object") continue;
      const order = Number(stop.order) || idx + 1;
      const name = typeof stop.name === "string" ? stop.name : "";
      rawStops.push({
        id: stop.id || `d${dayNum}s${order}`,
        name,
        lat: stop.lat,
        lon: stop.lon,
        day: dayNum,
        order,
        startTime: stop.start_time || null,
        durationMin: stop.duration_min ?? null,
        category: stop.category || "other",
        costEstimate: stop.cost_estimate ?? null,
        notes: stop.notes || null,
        ariaLabel: `Day ${dayNum}, stop ${order}: ${name}`,
      });
    }
  }

  return cleanStops(rawStops);
}

export function snapshotToRoutes(snapshot) {
  if (!snapshot || typeof snapshot !== "object" || !Array.isArray(snapshot.days)) {
    return [];
  }

  const routes = [];
  for (const dayItem of snapshot.days) {
    if (!dayItem || typeof dayItem !== "object") continue;
    const dayNum = Number(dayItem.day) || 1;
    const route = dayItem.route;

    if (route && typeof route === "object" && Array.isArray(route.coordinates)) {
      const validCoords = route.coordinates.filter(
        (pt) => Array.isArray(pt) && pt.length >= 2 && isValidCoord(pt[1], pt[0])
      );
      if (validCoords.length >= 2) {
        routes.push({
          day: dayNum,
          coordinates: validCoords.map(([lon, lat]) => [lon, lat]),
          source: route.source === "osrm" ? "osrm" : "estimate",
          distanceKm:
            typeof route.distance_km === "number" ? route.distance_km : null,
          durationMin:
            typeof route.duration_min === "number" ? route.duration_min : null,
        });
        continue;
      }
    }

    const stops = Array.isArray(dayItem.stops) ? dayItem.stops : [];
    const fallbackCoords = stops
      .filter((s) => s && isValidCoord(s.lat, s.lon))
      .map((s) => [s.lon, s.lat]);
    if (fallbackCoords.length >= 2) {
      routes.push({
        day: dayNum,
        coordinates: fallbackCoords,
        source: "estimate",
        distanceKm: null,
        durationMin: null,
      });
    }
  }

  return routes;
}

export function snapshotSummary(snapshot) {
  if (!snapshot || typeof snapshot !== "object") return null;
  const dest = snapshot.destination || {};
  const placeParts = [dest.name, dest.region].filter(
    (part) => typeof part === "string" && part.trim().length > 0
  );
  const days =
    typeof snapshot.num_days === "number"
      ? snapshot.num_days
      : Array.isArray(snapshot.days)
        ? snapshot.days.length
        : 0;

  return {
    title: snapshot.title || dest.name || "Your trip",
    place: placeParts.join(", "),
    days,
    travelers: typeof snapshot.travelers === "number" ? snapshot.travelers : null,
    total:
      typeof snapshot.budget?.total_estimate === "number"
        ? snapshot.budget.total_estimate
        : undefined,
    currency: snapshot.currency || "INR",
  };
}

export function originalPrompt(messages) {
  if (!Array.isArray(messages)) return "";
  const found = messages.find(
    (msg) => msg && msg.role === "user" && msg.kind === "prompt"
  );
  return typeof found?.content === "string" ? found.content : "";
}

export function planErrorMessage(error) {
  if (error instanceof ApiError) {
    if (error.status === 429) {
      if (
        typeof error.message === "string" &&
        error.message.trim() &&
        !error.message.startsWith("HTTP ")
      ) {
        return error.message;
      }
      return "Too many plan requests. Please wait a moment.";
    }
    if (error.status === 503) {
      return "The AI planner isn't available right now. Please try again later.";
    }
    if (error.status === 404) {
      return "We couldn't find this plan. It may have been deleted.";
    }
  }
  return toFriendlyMessage(error);
}

export function formatRelativeTime(isoString, nowMs = Date.now()) {
  if (!isoString) return "";
  const parsed = Date.parse(isoString);
  if (!Number.isFinite(parsed)) return "";
  const diffSec = Math.round((parsed - nowMs) / 1000);
  const rtf = new Intl.RelativeTimeFormat("en", { numeric: "auto" });

  const abs = Math.abs(diffSec);
  if (abs < 60) return rtf.format(diffSec, "second");
  const diffMin = Math.round(diffSec / 60);
  if (Math.abs(diffMin) < 60) return rtf.format(diffMin, "minute");
  const diffHr = Math.round(diffMin / 60);
  if (Math.abs(diffHr) < 24) return rtf.format(diffHr, "hour");
  const diffDay = Math.round(diffHr / 24);
  return rtf.format(diffDay, "day");
}

export function formatElapsed(seconds) {
  const safe = Math.max(0, Math.floor(seconds));
  const mins = Math.floor(safe / 60);
  const secs = safe % 60;
  return `${mins}:${String(secs).padStart(2, "0")}`;
}
