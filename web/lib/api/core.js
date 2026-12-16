import { ApiError } from "@/lib/api/errors";

export async function request(
  path,
  { method = "GET", body, token, timeoutMs = 15000, signal } = {}
) {
  const baseUrl = (process.env.NEXT_PUBLIC_API_URL || "")
    .trim()
    .replace(/\/+$/, "");

  if (!baseUrl) {
    throw new ApiError(0, "config", "The server address is not set.");
  }
  if (!path || !path.startsWith("/")) {
    throw new ApiError(0, "config", "API path must start with '/'.");
  }

  const headers = {
    Accept: "application/json",
  };

  let serializedBody;
  if (body !== undefined) {
    headers["Content-Type"] = "application/json";
    serializedBody = typeof body === "string" ? body : JSON.stringify(body);
  }
  if (token) {
    headers.Authorization = `Bearer ${token}`;
  }

  const controller = new AbortController();
  let timedOut = false;

  const onExternalAbort = () => {
    controller.abort(signal?.reason);
  };

  if (signal) {
    if (signal.aborted) {
      controller.abort(signal.reason);
    } else {
      signal.addEventListener("abort", onExternalAbort, { once: true });
    }
  }

  const timer = setTimeout(() => {
    timedOut = true;
    controller.abort();
  }, timeoutMs);

  let response;
  try {
    response = await fetch(`${baseUrl}${path}`, {
      method,
      headers,
      body: serializedBody,
      signal: controller.signal,
    });
  } catch (err) {
    if (timedOut) {
      throw new ApiError(
        0,
        "timeout",
        "The server is taking too long. Please try again."
      );
    }
    if (err instanceof ApiError) {
      throw err;
    }
    throw new ApiError(
      0,
      "network",
      "Can't reach the Travio server. Check your internet and try again."
    );
  } finally {
    clearTimeout(timer);
    signal?.removeEventListener("abort", onExternalAbort);
  }

  const headerRequestId = response.headers?.get("x-request-id") || null;

  if (response.status === 204) {
    return null;
  }

  let parsed = null;
  const rawText = await response.text();
  if (rawText) {
    try {
      parsed = JSON.parse(rawText);
    } catch {
      parsed = null;
    }
  }

  if (!response.ok) {
    const requestId = headerRequestId || parsed?.request_id || null;
    const message =
      (typeof parsed?.detail === "string" && parsed.detail) ||
      response.statusText ||
      "Request failed";
    const details = parsed?.errors || parsed || null;
    const code =
      parsed?.code || (response.status >= 500 ? "server_error" : "http_error");
    throw new ApiError(
      response.status,
      code,
      message,
      requestId,
      details,
      parsed
    );
  }

  return parsed;
}
