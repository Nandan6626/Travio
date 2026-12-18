import "server-only";

import { cache } from "react";
import { SHARE_ERRORS } from "@/lib/share";

const SHARE_TIMEOUT_MS = 10000;

export const getPublicTrip = cache(async (token) => {
  const cleanToken = typeof token === "string" ? token.trim() : "";
  if (!cleanToken) {
    return { status: "not_found" };
  }

  const baseUrl = (process.env.NEXT_PUBLIC_API_URL || "")
    .trim()
    .replace(/\/+$/, "");

  if (!baseUrl) {
    return {
      status: "unavailable",
      message: SHARE_ERRORS.unavailable,
    };
  }

  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort(), SHARE_TIMEOUT_MS);

  try {
    const response = await fetch(
      `${baseUrl}/api/v1/share/${encodeURIComponent(cleanToken)}`,
      {
        method: "GET",
        cache: "no-store",
        headers: { Accept: "application/json" },
        signal: controller.signal,
      }
    );

    if (response.status === 404) {
      return { status: "not_found" };
    }
    if (response.status === 429) {
      return {
        status: "rate_limited",
        message: SHARE_ERRORS.rate_limited,
      };
    }
    if (!response.ok) {
      return {
        status: "unavailable",
        message: SHARE_ERRORS.unavailable,
      };
    }

    const trip = await response.json();
    return { status: "ok", trip };
  } catch {
    return {
      status: "unavailable",
      message: SHARE_ERRORS.unavailable,
    };
  } finally {
    clearTimeout(timer);
  }
});
