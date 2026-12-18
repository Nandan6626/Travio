import { describe, expect, it } from "vitest";
import { ART_TYPES } from "@/lib/landing";
import {
  buildTripsUrl,
  canEdit,
  conflictText,
  coverArtFor,
  formatRole,
  parseTripsParams,
  peopleLabel,
  statusLabel,
  tripSummaryLine,
  tripToSnapshot,
} from "@/lib/trips";

describe("tripToSnapshot", () => {
  it("orders days and items, preserves routes/weather, handles day gaps, and handles empty trips", () => {
    const trip = {
      id: "trip-1",
      title: "Karnataka Highlights",
      destination_name: "Mysuru",
      destination_lat: 12.2958,
      destination_lon: 76.6394,
      start_date: "2026-12-19",
      num_days: 5,
      travelers: 4,
      currency: "INR",
      budget: { total_estimate: 10000, per_person: 2500, breakdown: { stay: 4000, food: 2000, transport: 2000, activities: 1500, other: 500 } },
      days: [
        {
          id: "d4",
          day_number: 4,
          date: "2026-12-22",
          title: "Coorg",
          summary: "Coffee walk",
          weather: null,
          route: null,
          items: [
            { id: "i2", position: 2, name: "Abbey Falls", category: "nature", lat: 12.45, lon: 75.71, cost_kind: "estimated" },
            { id: "i1", position: 1, name: "Raja Seat", category: "sights", lat: 12.41, lon: 75.73, cost_kind: "estimated" },
          ],
        },
        {
          id: "d2",
          day_number: 2,
          date: "2026-12-20",
          title: "Mysuru Day",
          summary: "Palace",
          weather: { summary: "Clear", temp_min_c: 19, temp_max_c: 29, rain_chance_pct: 5, source: "open-meteo" },
          route: { coordinates: [[76.65, 12.3], [76.66, 12.31]], distance_km: 3.1, duration_min: 10, source: "osrm" },
          items: [],
        },
      ],
    };

    const snap = tripToSnapshot(trip);
    expect(snap.days.map((d) => d.day)).toEqual([2, 4]);
    expect(snap.days[0].weather?.source).toBe("open-meteo");
    expect(snap.days[0].route?.source).toBe("osrm");
    expect(snap.days[1].stops.map((s) => s.name)).toEqual(["Raja Seat", "Abbey Falls"]);
    expect(snap.days[1].stops.map((s) => s.order)).toEqual([1, 2]);

    const emptySnap = tripToSnapshot({ title: "Empty", days: [] });
    expect(emptySnap.days).toEqual([]);
  });
});

describe("conflictText", () => {
  it("formats 1, 2, 3, and 5 conflicting days cleanly", () => {
    expect(conflictText([1])).toBe("Day 1");
    expect(conflictText([1, 2])).toBe("Days 1 and 2");
    expect(conflictText([1, 2, 3])).toBe("Days 1, 2 and 3");
    expect(conflictText([5, 1, 3, 2, 4])).toBe("Days 1, 2, 3, 4 and 5");
  });
});

describe("formatRole, canEdit, tripSummaryLine", () => {
  it("formats roles and summary lines without dates cleanly", () => {
    expect(formatRole("OWNER")).toBe("Owner");
    expect(formatRole("EDITOR")).toBe("Can edit");
    expect(formatRole("VIEWER")).toBe("View only");
    expect(canEdit("OWNER")).toBe(true);
    expect(canEdit("EDITOR")).toBe(true);
    expect(canEdit("VIEWER")).toBe(false);

    expect(
      tripSummaryLine({
        destination_name: "Goa",
        start_date: null,
        num_days: 3,
        travelers: 4,
      })
    ).toBe("Goa · Dates not set · 3 days · 4 travellers");
  });
});

describe("parseTripsParams & buildTripsUrl", () => {
  it("normalizes search params and builds clean round-trip URLs", () => {
    expect(parseTripsParams(new URLSearchParams("tab=past&q=%20goa%20"))).toEqual({
      tab: "past",
      q: "goa",
    });
    expect(parseTripsParams(new URLSearchParams("tab=bogus"))).toEqual({
      tab: "upcoming",
      q: "",
    });

    const url = buildTripsUrl({ tab: "undated", q: "mysuru" });
    expect(url).toBe("/trips?tab=undated&q=mysuru");
    const parsed = parseTripsParams(new URLSearchParams(url.split("?")[1]));
    expect(parsed).toEqual({ tab: "undated", q: "mysuru" });

    expect(buildTripsUrl({ tab: "upcoming", q: "" })).toBe("/trips");
  });
});

describe("statusLabel, peopleLabel, coverArtFor", () => {
  it("formats trip status pills and people labels", () => {
    expect(statusLabel({ status: "upcoming", days_until: 0 })).toBe("Today");
    expect(statusLabel({ status: "upcoming", days_until: 1 })).toBe("Tomorrow");
    expect(statusLabel({ status: "upcoming", days_until: 5 })).toBe("In 5 days");
    expect(statusLabel({ status: "ongoing", days_until: null })).toBe("Ongoing");
    expect(statusLabel({ status: "past", days_until: null })).toBe("Ended");
    expect(statusLabel({ status: "undated", days_until: null })).toBe("No dates");

    expect(peopleLabel(1)).toBe("Just you");
    expect(peopleLabel(3)).toBe("3 people");
  });

  it("picks deterministic valid cover art per destination", () => {
    const goa1 = coverArtFor("Goa");
    const goa2 = coverArtFor("  goa ");
    expect(goa1).toBe(goa2);
    expect(ART_TYPES).toContain(goa1);
    expect(ART_TYPES).toContain(coverArtFor(null));
  });
});
