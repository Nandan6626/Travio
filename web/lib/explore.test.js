import { describe, expect, it } from "vitest";
import {
  buildExploreUrl,
  CATEGORIES,
  parseExploreParams,
  placesToMarkers,
  safeExternalUrl,
} from "@/lib/explore";
import { CATEGORY_COLORS } from "@/lib/map/colors";

describe("parseExploreParams()", () => {
  it("defaults missing values and sanitizes city and category", () => {
    expect(parseExploreParams(new URLSearchParams())).toEqual({
      city: "",
      category: "food",
    });

    expect(
      parseExploreParams(new URLSearchParams("city=%20%20Goa%20%20&category=sights"))
    ).toEqual({
      city: "Goa",
      category: "sights",
    });

    expect(
      parseExploreParams(new URLSearchParams("city=Jaipur&category=pubs"))
    ).toEqual({
      city: "Jaipur",
      category: "food",
    });

    const longCity = "a".repeat(200);
    expect(
      parseExploreParams(new URLSearchParams(`city=${longCity}`)).city.length
    ).toBe(80);
  });
});

describe("buildExploreUrl()", () => {
  it("builds URLs with encoded city names and omits empty city", () => {
    const url = buildExploreUrl({ city: "New Delhi", category: "sights" });
    const parsed = new URLSearchParams(url.split("?")[1]);
    expect(url.startsWith("/explore?")).toBe(true);
    expect(parsed.get("city")).toBe("New Delhi");
    expect(parsed.get("category")).toBe("sights");

    expect(buildExploreUrl({ city: "", category: "food" })).toBe(
      "/explore?category=food"
    );
  });
});

describe("placesToMarkers()", () => {
  it("maps places with offset numbering, category colors, and removes invalid coordinates", () => {
    const places = [
      {
        id: "p1",
        name: "Mylari Dosa",
        category: "food",
        lat: 12.3022,
        lon: 76.6637,
      },
      {
        id: "p2",
        name: "Invalid Spot",
        category: "food",
        lat: 0,
        lon: 0,
      },
    ];

    const markers = placesToMarkers(places, 20);
    expect(markers).toHaveLength(1);
    expect(markers[0]).toMatchObject({
      id: "p1",
      name: "Mylari Dosa",
      order: 21,
      label: "21",
      color: CATEGORY_COLORS.food,
      ariaLabel: "21. Mylari Dosa, Food",
    });
  });
});

describe("safeExternalUrl()", () => {
  it("accepts http/https URLs and rejects unsafe schemes or invalid strings", () => {
    expect(safeExternalUrl("https://example.com/place")).toBe(
      "https://example.com/place"
    );
    expect(safeExternalUrl("http://example.com")).toBe("http://example.com/");
    expect(safeExternalUrl("javascript:alert(1)")).toBeNull();
    expect(safeExternalUrl("data:text/html,x")).toBeNull();
    expect(safeExternalUrl("ftp://example.com/file")).toBeNull();
    expect(safeExternalUrl("not a url")).toBeNull();
    expect(safeExternalUrl(null)).toBeNull();
  });
});

describe("CATEGORIES", () => {
  it("matches backend Category enum ids exactly", () => {
    expect(CATEGORIES.map((c) => c.id)).toEqual([
      "food",
      "sights",
      "stays",
      "nature",
      "temples",
      "shopping",
    ]);
  });
});
