import { ApiError } from "@/lib/api/errors";
import { request } from "@/lib/api/core";
import { createClient } from "@/lib/supabase/client";

export async function apiFetch(path, options = {}) {
  const supabase = createClient();
  let token;

  if (supabase) {
    const { data } = await supabase.auth.getSession();
    token = data?.session?.access_token;
  }

  try {
    return await request(path, { ...options, token });
  } catch (error) {
    if (!(error instanceof ApiError) || error.status !== 401) {
      throw error;
    }

    if (supabase) {
      const { data: refreshed, error: refreshError } =
        await supabase.auth.refreshSession();
      const freshToken = refreshed?.session?.access_token;

      if (!refreshError && freshToken) {
        try {
          return await request(path, { ...options, token: freshToken });
        } catch (retryError) {
          if (!(retryError instanceof ApiError) || retryError.status !== 401) {
            throw retryError;
          }
        }
      }
    }

    if (typeof window !== "undefined") {
      const currentPath = `${window.location.pathname}${window.location.search}`;
      const loginUrl = new URL("/login", window.location.origin);
      loginUrl.searchParams.set("next", currentPath);
      window.location.assign(loginUrl.toString());
    }

    throw error;
  }
}
