import { describe, expect, test } from "vitest";
import {
  publicToSnapshot,
  SHARE_ERRORS,
  shareErrorMessage,
  sharePlanHref,
  shareUrl,
} from "@/lib/share";

describe("share helpers", () => {
  test("shareUrl combines origin and urlPath safely", () => {
    expect(shareUrl("/share/abc_123", "https://travio.in/")).toBe(
      "https://travio.in/share/abc_123"
    );
    expect(shareUrl("share/abc_123", "http://localhost:3000")).toBe(
      "http://localhost:3000/share/abc_123"
    );
    expect(shareUrl("https://cdn.example.com/share/x", "http://localhost:3000")).toBe(
      "https://cdn.example.com/share/x"
    );
    expect(shareUrl(null, "http://localhost:3000")).toBe("");
  });

  test("publicToSnapshot converts days, stops, routes, and optional budget without private fields", () => {
    const snap = publicToSnapshot({
      title: "Mysuru Weekend",
      destination_name: "Mysuru",
      destination_lat: 12.2958,
      destination_lon: 76.6394,
      start_date: "2027-02-10",
      end_date: "2027-02-11",
      num_days: 2,
      travelers: 3,
      currency: "INR",
      budget: {
        total_estimate: 15000,
        per_person: 5000,
        breakdown: { stay: 9000, food: 6000 },
        note: "Estimated totals",
      },
      days: [
        {
          day: 1,
          date: "2027-02-10",
          title: "Heritage",
          summary: "Palace walk",
          weather: null,
          route: { source: "osrm", distance_km: 4.2, duration_min: 14, coordinates: [[76.65, 12.3]] },
          stops: [
            {
              order: 1,
              name: "Mysuru Palace",
              category: "sights",
              lat: 12.305,
              lon: 76.655,
              start_time: "09:00",
              duration_min: 90,
              travel_from_prev_min: null,
            },
          ],
        },
      ],
    });

    expect(snap.title).toBe("Mysuru Weekend");
    expect(snap.destination.name).toBe("Mysuru");
    expect(snap.budget.total_estimate).toBe(15000);
    expect(snap.days[0].id).toBeUndefined();
    expect(snap.days[0].route.source).toBe("osrm");
    expect(snap.days[0].stops[0].id).toBe("pub-d1-s1-0");
    expect(snap.days[0].stops[0].notes).toBeNull();
    expect(snap.days[0].stops[0].cost_estimate).toBeNull();
  });

  test("publicToSnapshot preserves null budget when omitted", () => {
    const snap = publicToSnapshot({
      title: "Solo Escape",
      destination_name: "Coorg",
      num_days: 1,
      travelers: 1,
      currency: "INR",
      budget: null,
      days: [],
    });
    expect(snap.budget).toBeNull();
    expect(snap.days).toEqual([]);
  });

  test("sharePlanHref pre-fills destination and days", () => {
    expect(sharePlanHref({ destination_name: "Mysuru", num_days: 3 })).toBe(
      "/plan?q=3%20days%20in%20Mysuru"
    );
    expect(sharePlanHref({ destination_name: "" })).toBe("/plan");
  });

  test("shareErrorMessage maps rate_limited, sharing_off, and 404 cleanly", () => {
    expect(shareErrorMessage({ code: "rate_limited" })).toBe(
      SHARE_ERRORS.rate_limited
    );
    expect(shareErrorMessage({ code: "sharing_off" })).toBe(
      SHARE_ERRORS.sharing_off
    );
    expect(shareErrorMessage({ status: 404 })).toBe(
      SHARE_ERRORS.share_not_found
    );
  });
});
