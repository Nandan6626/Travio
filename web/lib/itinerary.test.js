import { describe, expect, it } from "vitest";
import { SAMPLE_ITINERARY } from "@/lib/fixtures/sampleItinerary";
import {
  addMinutes,
  budgetRows,
  categoryMeta,
  dayTotals,
  formatDayDate,
  formatDistance,
  formatDuration,
  formatMoney,
  formatTimeRange,
  formatTripDates,
  itineraryToText,
  weatherIcon,
} from "@/lib/itinerary";

describe("addMinutes & formatTimeRange", () => {
  it("formats ranges, caps overflow with nextDay flag, and handles invalid times", () => {
    expect(formatTimeRange("09:00", 90)).toBe("09:00–10:30");
    expect(addMinutes("23:30", 60)).toEqual({ time: "23:59", nextDay: true });
    expect(formatTimeRange("23:30", 60)).toBe("23:30–23:59 (+1)");
    expect(formatTimeRange("09:00", null)).toBe("09:00");
    expect(formatTimeRange("9am", 60)).toBe("");
    expect(formatTimeRange(null, 60)).toBe("");
  });
});

describe("formatDuration", () => {
  it("formats minutes, hours, and nulls cleanly", () => {
    expect(formatDuration(0)).toBe("0 min");
    expect(formatDuration(45)).toBe("45 min");
    expect(formatDuration(60)).toBe("1 h");
    expect(formatDuration(90)).toBe("1 h 30 min");
    expect(formatDuration(135)).toBe("2 h 15 min");
    expect(formatDuration(null)).toBe("");
  });
});

describe("formatDistance", () => {
  it("formats metres under 1 km, one-decimal km above 1 km, and handles nulls", () => {
    expect(formatDistance(0.8)).toBe("800 m");
    expect(formatDistance(12.44)).toBe("12.4 km");
    expect(formatDistance(10)).toBe("10.0 km");
    expect(formatDistance(null)).toBe("");
  });
});

describe("formatMoney", () => {
  it("formats INR with Indian digit grouping and handles null", () => {
    expect(formatMoney(1200)).toBe("₹1,200");
    expect(formatMoney(100000)).toBe("₹1,00,000");
    expect(formatMoney(null)).toBe("");
  });
});

describe("formatDayDate & formatTripDates", () => {
  it("formats day dates in UTC and handles same/cross month/year ranges", () => {
    expect(formatDayDate("2026-12-19")).toBe("Sat, 19 Dec");
    expect(formatDayDate(null)).toBe("");
    expect(formatTripDates("2026-12-19", 3)).toBe("19–21 Dec 2026");
    expect(formatTripDates("2026-11-29", 4)).toBe("29 Nov – 2 Dec 2026");
    expect(formatTripDates("2026-12-30", 3)).toBe("30 Dec 2026 – 1 Jan 2027");
    expect(formatTripDates(null, 2)).toBe("Dates not set");
  });
});

describe("weatherIcon", () => {
  it("maps weather keywords to expected icon keys", () => {
    expect(weatherIcon("Clear sky")).toBe("sun");
    expect(weatherIcon("Partly cloudy")).toBe("cloud");
    expect(weatherIcon("Light rain")).toBe("rain");
    expect(weatherIcon("Thunderstorms")).toBe("storm");
    expect(weatherIcon("Morning fog")).toBe("fog");
    expect(weatherIcon("Snow showers")).toBe("snow");
    expect(weatherIcon("Unknown")).toBe("mixed");
  });
});

describe("dayTotals, budgetRows, categoryMeta", () => {
  it("computes day totals safely even when fields are null", () => {
    expect(dayTotals(SAMPLE_ITINERARY.days[0])).toEqual({
      stops: 2,
      travelMin: 25,
      activityMin: 150,
      spend: 200,
    });
    expect(dayTotals(SAMPLE_ITINERARY.days[1])).toEqual({
      stops: 1,
      travelMin: 0,
      activityMin: 90,
      spend: 50,
    });
  });

  it("computes ordered budget rows and handles zero totals", () => {
    const rows = budgetRows(SAMPLE_ITINERARY.budget);
    expect(rows.map((r) => r.label)).toEqual([
      "Stay",
      "Food",
      "Transport",
      "Activities",
      "Other",
    ]);
    expect(rows[0]).toEqual({
      key: "stay",
      label: "Stay",
      amount: 5000,
      pct: 55,
      empty: false,
    });

    const zeroRows = budgetRows({
      total_estimate: 0,
      breakdown: { stay: 0, food: 0, transport: 0, activities: 0, other: 0 },
    });
    expect(zeroRows.every((r) => r.pct === 0 && r.empty)).toBe(true);
  });

  it("maps known and unknown categories", () => {
    expect(categoryMeta("food").label).toBe("Food");
    expect(categoryMeta("transport").label).toBe("Transport");
    expect(categoryMeta("alien_category")).toEqual(categoryMeta("other"));
  });
});

describe("itineraryToText", () => {
  it("renders readable clipboard text including stops without times", () => {
    const text = itineraryToText(SAMPLE_ITINERARY);
    expect(text).toContain("2-day trip to Mysuru");
    expect(text).toContain("Day 1 — Royal heritage & bazaars (Sat, 19 Dec)");
    expect(text).toContain("  09:00–10:30 Mysuru Palace (Sights) — ₹200");
    expect(text).toContain("  25 min travel");
    expect(text).toContain("  Chamundi Hills Temple (Temples) — ₹50");
    expect(text).toContain("Budget: about ₹9,120 total (₹4,560 per person)");
    expect(text.endsWith("Made with Travio")).toBe(true);
  });
});
