import { describe, expect, it } from "vitest";
import {
  applyOrderLocally,
  moveItem,
  nextStartTime,
  parseDuration,
  reorderWithin,
  validateTime,
} from "@/lib/tripEdit";

describe("reorderWithin & moveItem", () => {
  it("reorders first to last, last to first, and handles same index", () => {
    const items = [
      { id: "a", position: 1 },
      { id: "b", position: 2 },
      { id: "c", position: 3 },
    ];

    const firstToLast = reorderWithin(items, 0, 2);
    expect(firstToLast.map((i) => [i.id, i.position])).toEqual([
      ["b", 1],
      ["c", 2],
      ["a", 3],
    ]);
    // Input remains unmutated
    expect(items.map((i) => i.id)).toEqual(["a", "b", "c"]);

    const lastToFirst = reorderWithin(items, 2, 0);
    expect(lastToFirst.map((i) => i.id)).toEqual(["c", "a", "b"]);

    const same = reorderWithin(items, 1, 1);
    expect(same.map((i) => i.id)).toEqual(["a", "b", "c"]);
  });

  it("moves an item between days immutably and updates both days", () => {
    const days = [
      {
        id: "d1",
        items: [
          { id: "a", position: 1 },
          { id: "b", position: 2 },
        ],
      },
      {
        id: "d2",
        items: [{ id: "c", position: 1 }],
      },
    ];

    const next = moveItem(days, "a", "d2", 0);
    expect(next[0].items.map((i) => [i.id, i.position])).toEqual([["b", 1]]);
    expect(next[1].items.map((i) => [i.id, i.position])).toEqual([
      ["a", 1],
      ["c", 2],
    ]);
    // Original unchanged
    expect(days[0].items).toHaveLength(2);
    expect(days[1].items).toHaveLength(1);
  });

  it("applies full target day order across days in applyOrderLocally", () => {
    const trip = {
      id: "t1",
      days: [
        { id: "d1", items: [{ id: "a", position: 1 }, { id: "b", position: 2 }] },
        { id: "d2", items: [{ id: "c", position: 1 }] },
      ],
    };
    const updated = applyOrderLocally(trip, "d2", ["b", "c"]);
    expect(updated.days[0].items.map((i) => [i.id, i.position])).toEqual([["a", 1]]);
    expect(updated.days[1].items.map((i) => [i.id, i.position])).toEqual([
      ["b", 1],
      ["c", 2],
    ]);
  });
});

describe("validateTime, parseDuration & nextStartTime", () => {
  it("validates 24-hour HH:MM strings", () => {
    expect(validateTime("09:00")).toBe(true);
    expect(validateTime("23:59")).toBe(true);
    expect(validateTime("9:00")).toBe(false);
    expect(validateTime("24:00")).toBe(false);
    expect(validateTime("12:60")).toBe(false);
  });

  it("parses durations cleanly", () => {
    expect(parseDuration("90")).toBe(90);
    expect(parseDuration("1h 30m")).toBe(90);
    expect(parseDuration("1:30")).toBe(90);
    expect(parseDuration("2h")).toBe(120);
    expect(parseDuration("abc")).toBeNull();
    expect(parseDuration("")).toBeNull();
  });

  it("computes nextStartTime cleanly", () => {
    expect(nextStartTime(null)).toBe("09:00");
    expect(nextStartTime({ start_time: "10:00", duration_min: 90 })).toBe("12:00");
  });
});
