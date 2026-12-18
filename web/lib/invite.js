import { toFriendlyMessage } from "@/lib/api/errors";

export const INVITE_ERROR_MESSAGES = {
  too_many_invites:
    "You reached the active invite limit for this trip. Revoke an old link first.",
  cannot_change_owner: "The trip owner's role cannot be changed.",
  owner_cannot_leave:
    "As the trip owner you cannot leave. Delete the trip in Details if needed.",
  forbidden: "You don't have permission to do this on the trip.",
  invite_not_found: "This invite link isn't valid.",
  invite_revoked: "This invite link was turned off by the owner.",
  invite_expired: "This invite link has expired. Ask the owner for a new one.",
  invite_used_up:
    "This invite link has been used the maximum number of times.",
  rate_limited: "Too many tries. Wait a minute and try again.",
};

export function inviteErrorMessage(err) {
  const code = err?.code || err?.body?.code;
  if (typeof code === "string" && INVITE_ERROR_MESSAGES[code]) {
    return INVITE_ERROR_MESSAGES[code];
  }
  return toFriendlyMessage(err);
}

export function inviteUrl(origin, urlPath) {
  const cleanPath =
    typeof urlPath === "string"
      ? `/${urlPath.trim().replace(/^\/+/, "")}`
      : "";
  if (typeof origin !== "string" || !origin.trim()) {
    return cleanPath;
  }
  const cleanOrigin = origin.trim().replace(/\/+$/, "");
  return `${cleanOrigin}${cleanPath}`;
}

function toTimestampMs(value) {
  if (value instanceof Date) return value.getTime();
  if (typeof value === "number") return value;
  if (typeof value === "string" && value.trim()) {
    const parsed = Date.parse(value);
    return Number.isNaN(parsed) ? null : parsed;
  }
  return null;
}

export function inviteStatus(invite, now) {
  if (!invite) return "expired";
  if (invite.revoked_at) return "revoked";
  const nowMs = toTimestampMs(now);
  const expMs = toTimestampMs(invite.expires_at);
  if (expMs !== null && nowMs !== null && expMs <= nowMs) {
    return "expired";
  }
  if (
    typeof invite.use_count === "number" &&
    typeof invite.max_uses === "number" &&
    invite.use_count >= invite.max_uses
  ) {
    return "used_up";
  }
  return invite.status || "active";
}

export function expiryLabel(expiresAt, now) {
  const expMs = toTimestampMs(expiresAt);
  const nowMs = toTimestampMs(now);
  if (expMs === null || nowMs === null) return "";
  if (expMs <= nowMs) return "Expired";

  const msPerDay = 86400000;
  const diffDays = Math.floor((expMs - nowMs) / msPerDay);
  if (diffDays <= 0) return "Expires today";
  if (diffDays === 1) return "Expires in 1 day";
  return `Expires in ${diffDays} days`;
}
