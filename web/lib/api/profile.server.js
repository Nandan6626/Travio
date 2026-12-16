import "server-only";

import { apiFetchServer } from "@/lib/api/server";

export function getMeServer() {
  return apiFetchServer("/me");
}
