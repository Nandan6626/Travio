import "server-only";

import { apiFetchServer } from "@/lib/api/server";
import { ApiError } from "@/lib/api/errors";

export async function getTravelProfileServer() {
  try {
    return await apiFetchServer("/me/travel-profile");
  } catch (err) {
    if (err instanceof ApiError && err.status === 404 && err.code === "no_profile") {
      return null;
    }
    throw err;
  }
}
