import { describe, expect, it } from "vitest";
import { diffItineraries } from "@/lib/planDiff";

function stop(id, order, name, { lat = 12.3, lon = 76.6, time = "09:00", placeId = null } = {}) {
  return {
    id,
    order,
    name,
    category: "sights",
    lat,
    lon,
    start_time: time,
    place_id: placeId,
  };
}

describe("diffItineraries", () => {
  it("handles null or undefined inputs safely", () => {
    const empty = diffItineraries(null, undefined);
    expect(empty.count).toBe(0);
    expect(empty.daysChanged).toBe(false);
    expect(empty.changedStopIds.size).toBe(0);
  });

  it("returns count 0 when two snapshots match", () => {
    const base = {
      days: [
        { day: 1, stops: [stop("d1s1", 1, "Palace", { placeId: "p1" })] },
        { day: 2, stops: [stop("d2s1", 1, "Hills", { placeId: "p2" })] },
      ],
    };
    const res = diffItineraries(base, structuredClone(base));
    expect(res.count).toBe(0);
    expect(res.daysChanged).toBe(false);
    expect(res.changedStopIds.size).toBe(0);
  });

  it("detects removed and added stops", () => {
    const before = {
      days: [
        {
          day: 1,
          stops: [
            stop("d1s1", 1, "Palace", { placeId: "p1" }),
            stop("d1s2", 2, "Devaraja Market", { placeId: "p2" }),
          ],
        },
      ],
    };
    const after = {
      days: [
        {
          day: 1,
          stops: [
            stop("d1s1", 1, "Palace", { placeId: "p1" }),
            stop("d1s2", 2, "Brindavan Gardens", { placeId: "p3" }),
          ],
        },
      ],
    };
    const res = diffItineraries(before, after);
    expect(res.removed).toHaveLength(1);
    expect(res.removed[0].stop.name).toBe("Devaraja Market");
    expect(res.added).toHaveLength(1);
    expect(res.added[0].stop.name).toBe("Brindavan Gardens");
    expect(res.changedStopIds.has("d1s2")).toBe(true);
    expect(res.stopChanges.get("d1s2")).toBe("added");
    expect(res.count).toBe(2);
  });

  it("detects moved stops when swapping two days", () => {
    const before = {
      days: [
        { day: 1, stops: [stop("d1s1", 1, "Palace", { placeId: "p1" })] },
        { day: 2, stops: [stop("d2s1", 1, "Hills", { placeId: "p2" })] },
      ],
    };
    const after = {
      days: [
        { day: 1, stops: [stop("d1s1", 1, "Hills", { placeId: "p2" })] },
        { day: 2, stops: [stop("d2s1", 1, "Palace", { placeId: "p1" })] },
      ],
    };
    const res = diffItineraries(before, after);
    expect(res.moved).toHaveLength(2);
    expect(res.changedStopIds.has("d1s1")).toBe(true);
    expect(res.changedStopIds.has("d2s1")).toBe(true);
    expect(res.stopChanges.get("d1s1")).toBe("moved");
  });

  it("detects retimed stops in the same day and order", () => {
    const before = {
      days: [{ day: 1, stops: [stop("d1s1", 1, "Palace", { time: "09:00", placeId: "p1" })] }],
    };
    const after = {
      days: [{ day: 1, stops: [stop("d1s1", 1, "Palace", { time: "10:30", placeId: "p1" })] }],
    };
    const res = diffItineraries(before, after);
    expect(res.retimed).toEqual([
      expect.objectContaining({ day: 1, from: "09:00", to: "10:30" }),
    ]);
    expect(res.stopChanges.get("d1s1")).toBe("retimed");
  });

  it("matches stops without place_id by lowercased name and 4-decimal coords", () => {
    const before = {
      days: [
        {
          day: 1,
          stops: [
            stop("d1s1", 1, "Mysuru Palace", { lat: 12.30524, lon: 76.65521, time: "09:00" }),
          ],
        },
      ],
    };
    const after = {
      days: [
        {
          day: 2,
          stops: [
            stop("d2s1", 1, " mysuru palace ", { lat: 12.30521, lon: 76.65524, time: "09:00" }),
          ],
        },
      ],
    };
    const res = diffItineraries(before, after);
    expect(res.added).toHaveLength(0);
    expect(res.removed).toHaveLength(0);
    expect(res.moved).toHaveLength(1);
    expect(res.moved[0].fromDay).toBe(1);
    expect(res.moved[0].toDay).toBe(2);
  });
});
