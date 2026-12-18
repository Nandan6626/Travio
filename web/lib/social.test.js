import { describe, expect, test } from "vitest";
import {
  COMMENT_MAX,
  mergeOptimistic,
  relativeTime,
  voteLabel,
  votersText,
} from "@/lib/social";

describe("social helpers", () => {
  const now = Date.parse("2026-12-18T12:00:00+05:30");

  test("COMMENT_MAX is 1000", () => {
    expect(COMMENT_MAX).toBe(1000);
  });

  test("relativeTime formats 30s and 59s as just now", () => {
    expect(relativeTime("2026-12-18T11:59:30+05:30", now)).toBe("just now");
    expect(relativeTime("2026-12-18T11:59:01+05:30", now)).toBe("just now");
  });

  test("relativeTime formats minutes and hours ago", () => {
    expect(relativeTime("2026-12-18T11:55:00+05:30", now)).toBe("5 min ago");
    expect(relativeTime("2026-12-18T10:00:00+05:30", now)).toBe("2 h ago");
  });

  test("relativeTime formats yesterday in IST", () => {
    expect(relativeTime("2026-12-17T09:00:00+05:30", now)).toBe("yesterday");
  });

  test("relativeTime shows Asia/Kolkata calendar date near UTC midnight", () => {
    // 2026-12-12T20:00:00Z is 2026-12-13 01:30 AM IST, not 12 Dec
    expect(relativeTime("2026-12-12T20:00:00Z", now)).toBe("13 Dec");
  });

  test("voteLabel handles liked and unliked states", () => {
    expect(voteLabel(0, false)).toBe("Like this stop");
    expect(voteLabel(3, false)).toBe("Like this stop (3)");
    expect(voteLabel(2, true)).toBe("Remove your like (2)");
  });

  test("votersText handles 1, 2, 3 and 5 voters", () => {
    expect(votersText([], 0)).toBe("");
    expect(votersText(["Asha"], 1)).toBe("Asha");
    expect(votersText(["Asha", "Ravi"], 2)).toBe("Asha and Ravi");
    expect(votersText(["Asha", "Ravi", "Meena"], 3)).toBe(
      "Asha, Ravi and Meena"
    );
    expect(votersText(["Asha", "Ravi", "Meena"], 5)).toBe(
      "Asha, Ravi, Meena and 2 others"
    );
  });

  test("mergeOptimistic appends pending items, replaces matching client_id, and keeps order", () => {
    const server = [
      { id: "s1", body: "Hello", client_id: "c1" },
      { id: "s2", body: "World", client_id: "c3" },
    ];
    const pending = [
      { id: "tmp1", client_id: "c1", body: "Hello" },
      { id: "tmp2", client_id: "c2", body: "Second" },
    ];
    const merged = mergeOptimistic(server, pending);
    expect(merged.map((m) => m.id)).toEqual(["s1", "s2", "tmp2"]);
  });
});
