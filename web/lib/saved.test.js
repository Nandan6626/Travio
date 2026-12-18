import { describe, expect, test } from "vitest";
import {
  collectionLabel,
  filterSaved,
  groupByCity,
  normalizeExplorePlaceForKey,
  promptMentionsSaved,
  savedKey,
  savedToMarkers,
  toSavedPayload,
} from "./saved";

const SHARED_FIXTURES = [
  {
    input: {
      place_id: "51a943c323a42a534059d17347f53c9c2840f00101f901a7df250000000000c00208",
      name: "Viva Panjim",
      lat: 15.4963,
      lon: 73.8299,
    },
    expected: "geo:51a943c323a42a534059d17347f53c9c2840f00101f901a7df250000000000c00208",
  },
  {
    input: {
      place_id: null,
      name: "Chapora Fort",
      lat: 15.6063,
      lon: 73.7367,
    },
    expected: "pt:15.60630,73.73670:chapora fort",
  },
  {
    input: {
      place_id: "",
      name: "  Sri Chamundeshwari Temple Hilltop Complex  ",
      lat: 12.272456,
      lon: 76.673,
    },
    expected: "pt:12.27246,76.67300:sri chamundeshwari temple hill",
  },
  {
    input: {
      place_id: null,
      name: "Origin Cove",
      lat: -0.000001,
      lon: -0.000002,
    },
    expected: "pt:0.00000,0.00000:origin cove",
  },
];

describe("savedKey", () => {
  test.each(SHARED_FIXTURES)("matches shared backend fixture -> $expected", ({ input, expected }) => {
    expect(savedKey(input)).toBe(expected);
  });

  test("normalizeExplorePlaceForKey maps Geoapify explore id cleanly", () => {
    const normalized = normalizeExplorePlaceForKey({
      id: "geo-explore-1",
      name: "Baga",
      lat: 15.55,
      lon: 73.75,
    });
    expect(savedKey(normalized)).toBe("geo:geo-explore-1");
  });
});

describe("toSavedPayload", () => {
  test("extracts explore place id while ignoring plan synthetic stop.id", () => {
    const explorePayload = toSavedPayload(
      { id: "geo-99", name: "Mylari", category: "food", lat: 12.3, lon: 76.6, address: "Nazarbad" },
      "explore",
      "Mysuru"
    );
    expect(explorePayload.place_id).toBe("geo-99");
    expect(explorePayload.city).toBe("Mysuru");
    expect(explorePayload.source).toBe("explore");

    const planPayload = toSavedPayload(
      { id: "d1s1", place_id: null, name: "Sunset Point", category: "unknown", lat: 15.5, lon: 73.8 },
      "plan",
      "Goa"
    );
    expect(planPayload.place_id).toBeNull();
    expect(planPayload.category).toBe("sights");
    expect(planPayload.source).toBe("plan");
  });
});

describe("filterSaved, groupByCity, collectionLabel, markers & prompts", () => {
  const items = [
    {
      id: "1",
      name: "Viva Panjim",
      category: "food",
      lat: 15.496,
      lon: 73.829,
      city: "Goa",
      collection: "Must try",
      note: "Prawn curry",
    },
    {
      id: "2",
      name: "Mysuru Palace",
      category: "sights",
      lat: 12.305,
      lon: 76.655,
      city: "Mysuru",
      collection: "Heritage",
    },
    {
      id: "3",
      name: "Secret Beach",
      category: "nature",
      lat: 15.01,
      lon: 74.02,
      city: "",
      collection: "Must try",
    },
  ];

  test("filters by collection, category, city and text query", () => {
    expect(filterSaved(items, { collection: "must try" })).toHaveLength(2);
    expect(filterSaved(items, { category: "food", city: "Goa" })).toHaveLength(1);
    expect(filterSaved(items, { q: "prawn" })).toHaveLength(1);
  });

  test("groups alphabetically with Other places last", () => {
    const groups = groupByCity(items);
    expect(groups.map((g) => g.city)).toEqual(["Goa", "Mysuru", "Other places"]);
  });

  test("collectionLabel handles null/empty and builds map markers", () => {
    expect(collectionLabel(null)).toBe("All saved");
    expect(collectionLabel(" Cafes ")).toBe("Cafes");
    const markers = savedToMarkers(items);
    expect(markers).toHaveLength(3);
    expect(markers[0].label).toBe("1");
  });

  test.each([
    ["2 days in Goa, include my saved places", true],
    ["Use my favourites in Mysuru", true],
    ["places I saved", true],
    ["(Use my saved places.)", true],
    ["3 days in Coorg", false],
    ["I saved money for this trip", false],
    ["my list of temples", false],
  ])("promptMentionsSaved(%j) -> %s", (text, expected) => {
    expect(promptMentionsSaved(text)).toBe(expected);
  });
});
