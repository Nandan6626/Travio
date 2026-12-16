import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { request } from "@/lib/api/core";
import { ApiError, toFriendlyMessage } from "@/lib/api/errors";

describe("api core request()", () => {
  const originalEnv = process.env.NEXT_PUBLIC_API_URL;
  const originalFetch = globalThis.fetch;

  beforeEach(() => {
    process.env.NEXT_PUBLIC_API_URL = "http://localhost:8000/api/v1/";
  });

  afterEach(() => {
    process.env.NEXT_PUBLIC_API_URL = originalEnv;
    globalThis.fetch = originalFetch;
    vi.restoreAllMocks();
  });

  it("adds Bearer header when token is provided", async () => {
    const mockFetch = vi.fn().mockResolvedValue(
      new Response(JSON.stringify({ ok: true }), {
        status: 200,
        headers: { "content-type": "application/json" },
      })
    );
    globalThis.fetch = mockFetch;

    const data = await request("/me", { token: "jwt-token-123" });

    expect(data).toEqual({ ok: true });
    expect(mockFetch).toHaveBeenCalledTimes(1);
    const [url, init] = mockFetch.mock.calls[0];
    expect(url).toBe("http://localhost:8000/api/v1/me");
    expect(init.headers.Authorization).toBe("Bearer jwt-token-123");
  });

  it("omits Authorization header when token is not given", async () => {
    const mockFetch = vi.fn().mockResolvedValue(
      new Response(JSON.stringify({ status: "ok" }), {
        status: 200,
        headers: { "content-type": "application/json" },
      })
    );
    globalThis.fetch = mockFetch;

    await request("/health");

    const [, init] = mockFetch.mock.calls[0];
    expect(init.headers.Authorization).toBeUndefined();
  });

  it("returns null on 204 No Content", async () => {
    globalThis.fetch = vi.fn().mockResolvedValue(new Response(null, { status: 204 }));

    const result = await request("/me", { method: "DELETE" });
    expect(result).toBeNull();
  });

  it("throws ApiError with details on 422", async () => {
    const body = {
      detail: "Validation error",
      errors: [{ field: "currency", message: "String should match pattern" }],
    };
    globalThis.fetch = vi.fn().mockResolvedValue(
      new Response(JSON.stringify(body), {
        status: 422,
        headers: {
          "content-type": "application/json",
          "x-request-id": "req-422",
        },
      })
    );

    await expect(request("/me", { method: "PATCH", body: { currency: "inr" } })).rejects.toMatchObject({
      name: "ApiError",
      status: 422,
      requestId: "req-422",
      details: body.errors,
    });
  });

  it("maps fetch failure to network ApiError", async () => {
    globalThis.fetch = vi.fn().mockRejectedValue(new TypeError("Failed to fetch"));

    await expect(request("/me")).rejects.toMatchObject({
      name: "ApiError",
      status: 0,
      code: "network",
    });
  });

  it("maps aborted timeout to timeout ApiError", async () => {
    globalThis.fetch = vi.fn().mockImplementation((_url, { signal }) => {
      return new Promise((_resolve, reject) => {
        signal.addEventListener("abort", () => {
          reject(new DOMException("Aborted", "AbortError"));
        });
      });
    });

    await expect(request("/me", { timeoutMs: 15 })).rejects.toMatchObject({
      name: "ApiError",
      status: 0,
      code: "timeout",
    });
  });

  it("throws config ApiError when base URL is missing", async () => {
    process.env.NEXT_PUBLIC_API_URL = "";

    await expect(request("/me")).rejects.toMatchObject({
      name: "ApiError",
      status: 0,
      code: "config",
    });
  });

  it("preserves parsed 409 body fields (code, conflicting_days, trip_id)", async () => {
    const conflictBody = {
      detail: "This trip already has days 1, 2.",
      code: "day_conflict",
      conflicting_days: [1, 2],
    };
    globalThis.fetch = vi.fn().mockResolvedValue(
      new Response(JSON.stringify(conflictBody), {
        status: 409,
        headers: { "content-type": "application/json" },
      })
    );

    await expect(
      request("/plan/sessions/abc/apply", { method: "POST", body: {} })
    ).rejects.toMatchObject({
      name: "ApiError",
      status: 409,
      code: "day_conflict",
      body: conflictBody,
    });
  });
});

describe("toFriendlyMessage()", () => {
  it("maps 401, 422, and 500 with requestId", () => {
    expect(toFriendlyMessage(new ApiError(401, "http_error", "Not authenticated"))).toBe(
      "Your session has expired. Please log in again."
    );

    expect(
      toFriendlyMessage(
        new ApiError(422, "http_error", "Validation error", "req-1", [
          { field: "currency", message: "Currency must be 3 uppercase letters" },
        ])
      )
    ).toBe("Currency must be 3 uppercase letters");

    expect(
      toFriendlyMessage(new ApiError(500, "server_error", "Internal server error", "req-999"))
    ).toBe("Something went wrong on our side. Please try again. (Ref: req-999)");
  });
});
