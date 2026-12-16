import { CATEGORY_COLORS } from "@/lib/map/colors";
import { cleanStops } from "@/lib/map/geo";

export const CATEGORIES = [
  { id: "food", label: "Food", icon: "utensils" },
  { id: "sights", label: "Sights", icon: "compass" },
  { id: "stays", label: "Stays", icon: "bed" },
  { id: "nature", label: "Nature", icon: "trees" },
  { id: "temples", label: "Temples", icon: "landmark" },
  { id: "shopping", label: "Shopping", icon: "shopping-bag" },
];

export const POPULAR_CITIES = [
  "Mysuru",
  "Goa",
  "Jaipur",
  "Munnar",
  "Varanasi",
  "Hampi",
];

const VALID_CATEGORY_IDS = new Set(CATEGORIES.map((c) => c.id));
const CATEGORY_LABELS = Object.fromEntries(CATEGORIES.map((c) => [c.id, c.label]));

export function parseExploreParams(searchParams) {
  const getVal = (key) => {
    if (!searchParams) return "";
    if (typeof searchParams.get === "function") {
      return searchParams.get(key) || "";
    }
    const val = searchParams[key];
    return typeof val === "string" ? val : "";
  };

  const rawCity = getVal("city").trim().replace(/\s+/g, " ").slice(0, 80);
  const rawCategory = getVal("category").trim().toLowerCase();
  const category = VALID_CATEGORY_IDS.has(rawCategory) ? rawCategory : "food";

  return {
    city: rawCity,
    category,
  };
}

export function buildExploreUrl({ city = "", category = "food" } = {}) {
  const safeCategory = VALID_CATEGORY_IDS.has(category) ? category : "food";
  const cleanedCity =
    typeof city === "string"
      ? city.trim().replace(/\s+/g, " ").slice(0, 80)
      : "";

  const params = new URLSearchParams();
  if (cleanedCity) {
    params.set("city", cleanedCity);
  }
  params.set("category", safeCategory);
  return `/explore?${params.toString()}`;
}

export function placesToMarkers(results, startIndex = 0) {
  if (!Array.isArray(results)) return [];

  const mapped = results.map((place, index) => {
    const num = startIndex + index + 1;
    const categoryId = place?.category || "food";
    const categoryLabel = CATEGORY_LABELS[categoryId] || categoryId;

    return {
      id: place?.id,
      name: place?.name,
      lat: place?.lat,
      lon: place?.lon,
      day: 1,
      order: num,
      label: String(num),
      color: CATEGORY_COLORS[categoryId] || CATEGORY_COLORS.food,
      ariaLabel: `${num}. ${place?.name || "Place"}, ${categoryLabel}`,
    };
  });

  return cleanStops(mapped);
}

export function safeExternalUrl(url) {
  if (typeof url !== "string" || !url.trim()) return null;
  try {
    const parsed = new URL(url.trim());
    if (parsed.protocol === "http:" || parsed.protocol === "https:") {
      return parsed.href;
    }
    return null;
  } catch {
    return null;
  }
}

export function formatAddress(place) {
  if (!place || typeof place !== "object") return "";
  return place.address || place.city || "";
}
