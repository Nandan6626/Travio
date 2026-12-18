export const COMMENT_MAX = 1000;

function toMs(value) {
  if (value instanceof Date) return value.getTime();
  if (typeof value === "number") return Number.isFinite(value) ? value : null;
  if (typeof value === "string" && value.trim()) {
    const t = Date.parse(value);
    return Number.isNaN(t) ? null : t;
  }
  return null;
}

function istDayKey(ms) {
  const parts = new Intl.DateTimeFormat("en-CA", {
    timeZone: "Asia/Kolkata",
    year: "numeric",
    month: "2-digit",
    day: "2-digit",
  }).format(new Date(ms));
  return parts; // YYYY-MM-DD
}

export function relativeTime(iso, now) {
  const targetMs = toMs(iso);
  const nowMs = toMs(now);
  if (targetMs === null || nowMs === null) return "";

  const diffSec = Math.max(0, Math.floor((nowMs - targetMs) / 1000));
  if (diffSec < 60) return "just now";

  const diffMin = Math.floor(diffSec / 60);
  if (diffMin < 60) return `${diffMin} min ago`;

  const diffHr = Math.floor(diffMin / 60);
  if (diffHr < 24) return `${diffHr} h ago`;

  const targetDay = istDayKey(targetMs);
  const yesterdayDay = istDayKey(nowMs - 86400000);
  if (targetDay === yesterdayDay) return "yesterday";

  return new Intl.DateTimeFormat("en-IN", {
    day: "numeric",
    month: "short",
    timeZone: "Asia/Kolkata",
  }).format(new Date(targetMs));
}

export function voteLabel(count, mine) {
  const base = mine ? "Remove your like" : "Like this stop";
  const n = Number(count) || 0;
  return n > 0 ? `${base} (${n})` : base;
}

export function votersText(names = [], count = 0) {
  const cleanNames = Array.isArray(names)
    ? names.map((n) => (typeof n === "string" ? n.trim() : "")).filter(Boolean)
    : [];
  const total = Math.max(cleanNames.length, Number(count) || 0);
  if (total === 0) return "";
  if (cleanNames.length === 0) {
    return `${total} ${total === 1 ? "person" : "people"}`;
  }
  if (cleanNames.length === 1 && total === 1) return cleanNames[0];
  if (cleanNames.length === 2 && total === 2) {
    return `${cleanNames[0]} and ${cleanNames[1]}`;
  }
  if (cleanNames.length === 3 && total === 3) {
    return `${cleanNames[0]}, ${cleanNames[1]} and ${cleanNames[2]}`;
  }
  const shown = cleanNames.slice(0, 3);
  const rem = total - shown.length;
  return `${shown.join(", ")} and ${rem} ${rem === 1 ? "other" : "others"}`;
}

export function groupCommentsByDay(items = []) {
  const groups = {};
  if (!Array.isArray(items)) return groups;
  for (const item of items) {
    const key = item?.day_id || "general";
    if (!groups[key]) groups[key] = [];
    groups[key].push(item);
  }
  return groups;
}

export function mergeOptimistic(serverList = [], pendingList = []) {
  const base = Array.isArray(serverList) ? serverList : [];
  if (!Array.isArray(pendingList) || pendingList.length === 0) return base;
  const serverIds = new Set(base.map((c) => c?.id).filter(Boolean));
  const serverClientIds = new Set(base.map((c) => c?.client_id).filter(Boolean));
  const remaining = pendingList.filter(
    (p) =>
      p &&
      (!p.serverId || !serverIds.has(p.serverId)) &&
      (!p.client_id || !serverClientIds.has(p.client_id))
  );
  return remaining.length > 0 ? [...base, ...remaining] : base;
}
