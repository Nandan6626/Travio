import { describe, expect, it } from "vitest";
import {
  buildAirportLabel,
  defaultFlightDates,
  flightConditionLabels,
  formatExpiryCountdown,
  formatFlightDuration,
  formatFlightPrice,
  formatFlightTime,
  isOfferExpired,
  parseIsoDurationMinutes,
  stayNights,
  stopsLabel,
} from "./travel";

describe("travel helpers", () => {
  it("parses ISO flight durations into minutes and formats slices", () => {
    expect(parseIsoDurationMinutes("PT2H15M")).toBe(135);
    expect(parseIsoDurationMinutes("PT45M")).toBe(45);
    expect(parseIsoDurationMinutes("P1DT1H")).toBe(1500);
    expect(parseIsoDurationMinutes("bad")).toBeNull();
    expect(formatFlightDuration({ duration: "PT1H20M" })).toBe("1 h 20 min");
    expect(formatFlightDuration({ duration_min: 55 })).toBe("55 min");
  });

  it("formats flight times cleanly with explicit timezone", () => {
    expect(
      formatFlightTime("2026-12-20T06:30:00Z", { timeZone: "Asia/Kolkata" })
    ).toBe("12:00");
    expect(formatFlightTime("invalid")).toBe("");
  });

  it("checks expiry and formats countdown", () => {
    const now = Date.UTC(2026, 11, 20, 10, 0, 0);
    expect(
      isOfferExpired({ expires_at: "2026-12-20T09:55:00Z", available: true }, now)
    ).toBe(true);
    expect(
      isOfferExpired({ expires_at: "2026-12-20T10:15:00Z", available: true }, now)
    ).toBe(false);
    expect(
      isOfferExpired({ expires_at: "2026-12-20T10:15:00Z", available: false }, now)
    ).toBe(true);
    expect(formatExpiryCountdown("2026-12-20T10:15:00Z", now)).toBe(
      "Expires in 15 min"
    );
    expect(formatExpiryCountdown("2026-12-20T09:59:00Z", now)).toBe("Expired");
  });

  it("computes stay nights, stop labels, prices, and condition labels", () => {
    expect(stayNights("2026-12-20", "2026-12-23")).toBe(3);
    expect(stayNights("2026-12-23", "2026-12-20")).toBe(0);
    expect(stopsLabel(0)).toBe("Nonstop");
    expect(stopsLabel(1)).toBe("1 stop");
    expect(stopsLabel(2)).toBe("2 stops");
    expect(formatFlightPrice("4950.00", "INR")).toContain("4,950");
    expect(
      flightConditionLabels({
        refundable_before_departure: false,
        changeable_before_departure: true,
      })
    ).toEqual(["Non-refundable", "Changes allowed"]);
  });

  it("derives default flight dates and airport labels", () => {
    expect(defaultFlightDates({ start_date: "2026-12-20", num_days: 4 })).toEqual({
      departureDate: "2026-12-20",
      returnDate: "2026-12-23",
    });
    expect(defaultFlightDates({ start_date: null, num_days: 3 })).toEqual({
      departureDate: "",
      returnDate: "",
    });
    expect(
      buildAirportLabel({
        iata: "BLR",
        city: "Bengaluru",
        name: "Kempegowda International Airport",
      })
    ).toBe("BLR — Bengaluru · Kempegowda International Airport");
  });
});
