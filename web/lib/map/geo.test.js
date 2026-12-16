import { describe, expect, it } from "vitest";
import { DAY_COLORS, dayColor } from "@/lib/map/colors";
import {
  cleanStops,
  computeBounds,
  filterByDay,
  isValidCoord,
  markerLabel,
  routesToGeoJSON,
  straightLineRoutes,
} from "@/lib/map/geo";
import { SAMPLE_MYSURU_STOPS } from "@/lib/map/sampleTrip";
import { getMapStyleUrl } from "@/lib/map/styles";

describe("isValidCoord()", () => {
  it("validates latitude/longitude bounds and rejects (0,0) or non-numbers", () => {
    expect(isValidCoord(12.3, 76.6)).toBe(true);
    expect(isValidCoord(0, 0)).toBe(false);
    expect(isValidCoord(91, 10)).toBe(false);
    expect(isValidCoord(10, 181)).toBe(false);
    expect(isValidCoord(NaN, 1)).toBe(false);
    expect(isValidCoord("12", "76")).toBe(false);
  });
});

describe("cleanStops()", () => {
  it("filters invalid stops, sorts by day then order, and handles null", () => {
    expect(cleanStops(null)).toEqual([]);

    const dirty = [
      { id: "b", name: "B", lat: 12.3, lon: 76.6, day: 2, order: 1 },
      { id: "bad", name: "Bad", lat: 0, lon: 0, day: 1, order: 1 },
      { id: "a2", name: "A2", lat: 12.31, lon: 76.65, day: 1, order: 2 },
      { id: "a1", name: "A1", lat: 12.3, lon: 76.65, day: 1, order: 1 },
    ];
    expect(cleanStops(dirty).map((s) => s.id)).toEqual(["a1", "a2", "b"]);
  });
});

describe("filterByDay()", () => {
  it("returns all stops for null or 'all', and filters specific days", () => {
    expect(filterByDay(SAMPLE_MYSURU_STOPS, null)).toHaveLength(5);
    expect(filterByDay(SAMPLE_MYSURU_STOPS, "all")).toHaveLength(5);
    expect(filterByDay(SAMPLE_MYSURU_STOPS, 2).map((s) => s.id)).toEqual([
      "chamundi-hills",
      "brindavan-gardens",
    ]);
    expect(filterByDay(SAMPLE_MYSURU_STOPS, 9)).toEqual([]);
  });
});

describe("computeBounds()", () => {
  it("computes [lon, lat] bounds for multiple stops, pads single stop, and returns null for empty", () => {
    expect(computeBounds([])).toBeNull();

    const single = computeBounds([
      { id: "1", name: "One", lat: 12.3, lon: 76.6, day: 1, order: 1 },
    ]);
    expect(single).toEqual([
      [76.59, 12.29],
      [76.61, 12.31],
    ]);

    const pair = computeBounds([
      { id: "1", name: "A", lat: 12.2, lon: 76.8, day: 1, order: 1 },
      { id: "2", name: "B", lat: 12.5, lon: 76.5, day: 1, order: 2 },
    ]);
    expect(pair).toEqual([
      [76.5, 12.2],
      [76.8, 12.5],
    ]);

    const withRouteCoords = computeBounds(
      [{ id: "1", name: "A", lat: 12.2, lon: 76.5, day: 1, order: 1 }],
      [[76.9, 12.4]]
    );
    expect(withRouteCoords).toEqual([
      [76.5, 12.2],
      [76.9, 12.4],
    ]);
  });
});

describe("routesToGeoJSON() & straightLineRoutes()", () => {
  it("builds FeatureCollection, preserves source, supports dimOtherDays, and respects selectedDay", () => {
    const routes = [
      { day: 1, source: "osrm", coordinates: [[76.65, 12.3], [76.66, 12.31]] },
      { day: 2, coordinates: [[76.67, 12.27]] },
      { day: 3, coordinates: [[76.57, 12.42], [76.58, 12.43]] },
    ];

    const all = routesToGeoJSON(routes, null);
    expect(all.type).toBe("FeatureCollection");
    expect(all.features).toHaveLength(2);
    expect(all.features[0].properties.color).toBe(dayColor(1));
    expect(all.features[0].properties.source).toBe("osrm");
    expect(all.features[1].properties.color).toBe(dayColor(3));
    expect(all.features[1].properties.source).toBe("estimate");

    const onlyDay1 = routesToGeoJSON(routes, 1);
    expect(onlyDay1.features).toHaveLength(1);
    expect(onlyDay1.features[0].properties.day).toBe(1);

    const dimmed = routesToGeoJSON(routes, 1, true);
    expect(dimmed.features).toHaveLength(2);
    expect(dimmed.features[0].properties.dimmed).toBe(false);
    expect(dimmed.features[1].properties.dimmed).toBe(true);
  });

  it("creates 2 straight-line routes in [lon, lat] order for sample Mysuru trip", () => {
    const routes = straightLineRoutes(SAMPLE_MYSURU_STOPS);
    expect(routes).toHaveLength(2);
    expect(routes[0].day).toBe(1);
    expect(routes[0].coordinates).toHaveLength(3);
    expect(routes[0].coordinates[0]).toEqual([76.6552, 12.3052]);
    expect(routes[1].day).toBe(2);
    expect(routes[1].coordinates).toHaveLength(2);
  });
});

describe("dayColor(), getMapStyleUrl(), markerLabel()", () => {
  it("cycles unique day colors", () => {
    expect(new Set(DAY_COLORS).size).toBe(DAY_COLORS.length);
    expect(dayColor(1)).toBe(dayColor(8));
  });

  it("builds light/dark Geoapify URLs with encoded key and returns null for empty key", () => {
    expect(getMapStyleUrl("light", "")).toBeNull();
    expect(getMapStyleUrl("light", "abc+123/=")).toBe(
      "https://maps.geoapify.com/v1/styles/osm-bright/style.json?apiKey=abc%2B123%2F%3D"
    );
    expect(getMapStyleUrl("dark", "mykey")).toBe(
      "https://maps.geoapify.com/v1/styles/dark-matter-brown/style.json?apiKey=mykey"
    );
  });

  it("formats accessible marker labels and respects custom ariaLabel", () => {
    expect(
      markerLabel({ id: "devaraja", name: "Devaraja Market", day: 1, order: 2 })
    ).toBe("Stop 2: Devaraja Market, Day 1");
    expect(
      markerLabel({
        id: "p1",
        name: "Mylari",
        day: 1,
        order: 1,
        ariaLabel: "1. Mylari, Food",
      })
    ).toBe("1. Mylari, Food");
  });

  it("preserves optional color/label through cleanStops and handles empty routes", () => {
    const cleaned = cleanStops([
      {
        id: "p1",
        name: "Mylari",
        lat: 12.3,
        lon: 76.6,
        day: 1,
        order: 21,
        label: "21",
        color: "#C2410C",
      },
    ]);
    expect(cleaned[0].label).toBe("21");
    expect(cleaned[0].color).toBe("#C2410C");
    expect(routesToGeoJSON([], null)).toEqual({
      type: "FeatureCollection",
      features: [],
    });
  });
});
