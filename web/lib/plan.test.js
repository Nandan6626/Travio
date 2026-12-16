import { beforeEach, describe, expect, it, vi } from "vitest";
import { ApiError } from "@/lib/api/errors";
import {
  canEditPlan,
  canUndo,
  originalPrompt,
  planCardSubtitle,
  planErrorMessage,
  pollInterval,
  shouldPoll,
  snapshotSummary,
  snapshotToRoutes,
  snapshotToStops,
  stepStates,
} from "@/lib/plan";

const apiFetchMock = vi.fn();
vi.mock("@/lib/api/client", () => ({
  apiFetch: (...args) => apiFetchMock(...args),
}));

import {
  answerPlan,
  deletePlan,
  generatePlan,
  getVersion,
  listVersions,
  renamePlan,
  undoPlan,
} from "@/lib/api/plan";

describe("stepStates", () => {
  it("marks first step active when PENDING", () => {
    const res = stepStates({ status: "PENDING", step: null });
    expect(res.map((s) => s.state)).toEqual([
      "active",
      "waiting",
      "waiting",
      "waiting",
      "waiting",
    ]);
  });

  it("marks prior steps done, current active, remaining waiting when RUNNING", () => {
    const res = stepStates({ status: "RUNNING", step: "checking_weather" });
    expect(res.map((s) => s.state)).toEqual([
      "done",
      "done",
      "active",
      "waiting",
      "waiting",
    ]);
  });

  it("marks all steps done when READY", () => {
    const res = stepStates({ status: "READY", step: null });
    expect(res.every((s) => s.state === "done")).toBe(true);
  });

  it("marks failed step when FAILED at building_days", () => {
    const res = stepStates({ status: "FAILED", step: "building_days" });
    expect(res.map((s) => s.state)).toEqual([
      "done",
      "done",
      "done",
      "failed",
      "waiting",
    ]);
  });

  it("marks all steps waiting when NEEDS_INPUT", () => {
    const res = stepStates({ status: "NEEDS_INPUT", step: null });
    expect(res.every((s) => s.state === "waiting")).toBe(true);
  });

  it("falls back to first step active for unknown RUNNING step", () => {
    const res = stepStates({ status: "RUNNING", step: "something_else" });
    expect(res.map((s) => s.state)).toEqual([
      "active",
      "waiting",
      "waiting",
      "waiting",
      "waiting",
    ]);
  });
});

describe("shouldPoll & pollInterval", () => {
  it("polls only while active within max window", () => {
    expect(shouldPoll({ status: "PENDING" }, 1000, 5000)).toBe(true);
    expect(shouldPoll({ status: "RUNNING" }, 1000, 181001)).toBe(false);
    expect(shouldPoll({ status: "READY" }, 1000, 5000)).toBe(false);
    expect(shouldPoll(null, 1000, 5000)).toBe(false);
  });

  it("uses valid poll_after_ms and clamps out-of-range values", () => {
    expect(pollInterval({ status: "RUNNING", poll_after_ms: 2000 })).toBe(2000);
    expect(pollInterval({ status: "RUNNING", poll_after_ms: 50 })).toBe(2000);
    expect(pollInterval({ status: "READY", poll_after_ms: 2000 })).toBe(0);
  });
});

describe("snapshotToStops & snapshotSummary", () => {
  it("flattens 2 days, drops (0,0) coordinates, and sets ariaLabel", () => {
    const snapshot = {
      title: "Mysuru Escape",
      num_days: 2,
      travelers: 2,
      currency: "INR",
      destination: { name: "Mysuru", region: "Karnataka", lat: 12.29, lon: 76.63 },
      days: [
        {
          day: 1,
          stops: [
            { id: "d1s1", order: 1, name: "Palace", lat: 12.3052, lon: 76.6552 },
            { id: "d1s2", order: 2, name: "Broken", lat: 0, lon: 0 },
          ],
        },
        {
          day: 2,
          stops: [
            { id: "d2s1", order: 1, name: "Zoo", lat: 12.3021, lon: 76.6641 },
          ],
        },
      ],
    };

    const stops = snapshotToStops(snapshot);
    expect(stops).toHaveLength(2);
    expect(stops[0].ariaLabel).toBe("Day 1, stop 1: Palace");
    expect(stops[1].ariaLabel).toBe("Day 2, stop 1: Zoo");
    expect(snapshotToStops(null)).toEqual([]);

    const summary = snapshotSummary(snapshot);
    expect(summary).toEqual({
      title: "Mysuru Escape",
      place: "Mysuru, Karnataka",
      days: 2,
      travelers: 2,
      total: undefined,
      currency: "INR",
    });
    expect(snapshotSummary(null)).toBeNull();
  });

  it("extracts OSRM routes, falls back to estimate straight lines for old snapshots, and handles null", () => {
    const osrmSnap = {
      days: [
        {
          day: 1,
          route: {
            coordinates: [[76.65, 12.3], [76.655, 12.305], [76.66, 12.31]],
            distance_km: 4.2,
            duration_min: 14,
            source: "osrm",
          },
          stops: [],
        },
        {
          day: 2,
          route: null,
          stops: [
            { id: "d2s1", lat: 12.31, lon: 76.65 },
            { id: "d2s2", lat: 12.32, lon: 76.66 },
          ],
        },
        {
          day: 3,
          route: null,
          stops: [{ id: "d3s1", lat: 12.33, lon: 76.67 }],
        },
      ],
    };

    const routes = snapshotToRoutes(osrmSnap);
    expect(routes).toHaveLength(2);
    expect(routes[0]).toEqual({
      day: 1,
      coordinates: [[76.65, 12.3], [76.655, 12.305], [76.66, 12.31]],
      source: "osrm",
      distanceKm: 4.2,
      durationMin: 14,
    });
    expect(routes[1]).toEqual({
      day: 2,
      coordinates: [[76.65, 12.31], [76.66, 12.32]],
      source: "estimate",
      distanceKm: null,
      durationMin: null,
    });
    expect(snapshotToRoutes(null)).toEqual([]);
  });
});

describe("originalPrompt & planErrorMessage", () => {
  it("finds first user prompt message and maps errors cleanly", () => {
    expect(
      originalPrompt([
        { role: "user", kind: "prompt", content: "2 days in Goa" },
        { role: "assistant", kind: "question", content: "Budget?" },
      ])
    ).toBe("2 days in Goa");
    expect(originalPrompt([])).toBe("");

    expect(
      planErrorMessage(new ApiError(429, "rate_limit", "You already have plans running."))
    ).toBe("You already have plans running.");
    expect(planErrorMessage(new ApiError(503, "unavailable", "Service down"))).toBe(
      "The AI planner isn't available right now. Please try again later."
    );
    expect(planErrorMessage(new ApiError(404, "not_found", "Plan not found"))).toBe(
      "We couldn't find this plan. It may have been deleted."
    );
    expect(planErrorMessage(new ApiError(0, "network", "Failed"))).toBe(
      "Can't reach the Travio server. Check your internet and try again."
    );
  });
});

describe("plan API wrappers", () => {
  beforeEach(() => {
    apiFetchMock.mockReset();
    apiFetchMock.mockResolvedValue({ ok: true });
  });

  it("calls expected paths and HTTP methods", async () => {
    await generatePlan("3 days in Goa");
    expect(apiFetchMock).toHaveBeenCalledWith("/plan/generate", {
      method: "POST",
      body: { prompt: "3 days in Goa" },
    });

    await answerPlan("abc-123", "Jaipur");
    expect(apiFetchMock).toHaveBeenCalledWith("/plan/sessions/abc-123/messages", {
      method: "POST",
      body: { content: "Jaipur" },
    });

    await deletePlan("abc-123");
    expect(apiFetchMock).toHaveBeenCalledWith("/plan/sessions/abc-123", {
      method: "DELETE",
    });

    await undoPlan("abc-123");
    expect(apiFetchMock).toHaveBeenCalledWith("/plan/sessions/abc-123/undo", {
      method: "POST",
    });

    await listVersions("abc-123");
    expect(apiFetchMock).toHaveBeenCalledWith("/plan/sessions/abc-123/versions");

    await getVersion("abc-123", 2);
    expect(apiFetchMock).toHaveBeenCalledWith("/plan/sessions/abc-123/versions/2");

    await renamePlan("abc-123", "Goa Weekend");
    expect(apiFetchMock).toHaveBeenCalledWith("/plan/sessions/abc-123", {
      method: "PATCH",
      body: { title: "Goa Weekend" },
    });
  });
});

describe("planCardSubtitle", () => {
  it("formats status and destination/days across states", () => {
    expect(
      planCardSubtitle({ status: "READY", destination_name: "Goa", num_days: 3 })
    ).toBe("Goa · 3 days");
    expect(planCardSubtitle({ status: "PENDING" })).toBe("Planning…");
    expect(planCardSubtitle({ status: "RUNNING" })).toBe("Planning…");
    expect(planCardSubtitle({ status: "NEEDS_INPUT" })).toBe("Needs your answer");
    expect(planCardSubtitle({ status: "FAILED" })).toBe("Couldn't finish");
  });
});

describe("canEditPlan & canUndo", () => {
  it("allows editing and undoing only when READY and undoable", () => {
    expect(canEditPlan({ status: "READY" })).toBe(true);
    expect(canEditPlan({ status: "RUNNING" })).toBe(false);
    expect(canEditPlan(null)).toBe(false);

    expect(canUndo({ status: "READY", can_undo: true })).toBe(true);
    expect(canUndo({ status: "READY", can_undo: false })).toBe(false);
    expect(canUndo({ status: "PENDING", can_undo: true })).toBe(false);
  });
});
