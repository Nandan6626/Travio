"use client";

import { SWRConfig } from "swr";
import { apiFetch } from "@/lib/api/client";

export function swrFetcher(path) {
  return apiFetch(path);
}

const SWR_DEFAULTS = {
  fetcher: swrFetcher,
  revalidateOnFocus: false,
  errorRetryCount: 3,
  shouldRetryOnError: (err) =>
    !(err?.status && [401, 403, 404].includes(err.status)),
};

export default function SWRProvider({ children }) {
  return <SWRConfig value={SWR_DEFAULTS}>{children}</SWRConfig>;
}
