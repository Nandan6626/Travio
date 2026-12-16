import "server-only";

import { apiFetchServer } from "@/lib/api/server";

export function getMeServer(options = {}) {
  return apiFetchServer("/me", options);
}
