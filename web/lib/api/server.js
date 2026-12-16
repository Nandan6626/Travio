import "server-only";

import { ApiError } from "@/lib/api/errors";
import { request } from "@/lib/api/core";
import { createClient } from "@/lib/supabase/server";

export async function apiFetchServer(path, options = {}) {
  const supabase = await createClient();
  if (!supabase) {
    throw new ApiError(
      401,
      "unauthorized",
      "Your session has expired. Please log in again."
    );
  }

  const { data: claimsData, error: claimsError } =
    await supabase.auth.getClaims();
  if (claimsError || !claimsData?.claims) {
    throw new ApiError(
      401,
      "unauthorized",
      "Your session has expired. Please log in again."
    );
  }

  const { data: sessionData } = await supabase.auth.getSession();
  const token = sessionData?.session?.access_token;
  if (!token) {
    throw new ApiError(
      401,
      "unauthorized",
      "Your session has expired. Please log in again."
    );
  }

  return request(path, { ...options, token });
}
