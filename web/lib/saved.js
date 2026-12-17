import { CATEGORY_COLORS } from "@/lib/map/colors";
import { cleanStops } from "@/lib/map/geo";

const VALID_CATEGORIES = new Set([
  "food",
  "sights",
  "stays",
  "nature",
  "temples",
  "shopping",
]);

const SAVED_PHRASES = [
  "saved places",
  "my saved",
  "my favourites",
  "my favorites",
  "places i saved",
  "my list",
];

/**
 * Compute a deterministic key matching backend compute_place_key().
 * Keep rule identical in backend/app/services/saved_places.py.
 */
export function savedKey(place) {
  if (!place) return "pt:0.00000,0.00000:";
  if (typeof place.place_key === "string" && place.place_key.trim()) {
    return place.place_key.trim().slice(0, 80);
  }
  const pid = typeof place.place_id === "string" ? place.place_id.trim() : "";
  if (pid) {
    return `geo:${pid.slice(0, 76)}`;
  }

  const latNum = Number(place.lat ?? 0);
  const lonNum = Number(place.lon ?? 0);
  let latStr = (Number.isFinite(latNum) ? latNum : 0).toFixed(5);
  let lonStr = (Number.isFinite(lonNum) ? lonNum : 0).toFixed(5);
  if (latStr === "-0.00000") latStr = "0.00000";
  if (lonStr === "-0.00000") lonStr = "0.00000";

  const normName = String(place.name ?? "")
    .trim()
    .toLowerCase()
    .replace(/\s+/g, " ")
    .slice(0, 30);

  return `pt:${latStr},${lonStr}:${normName}`;
}

export function normalizeExplorePlaceForKey(place) {
  if (!place) return place;
  if (typeof place.place_id === "string" && place.place_id.trim()) {
    return place;
  }
  return {
    ...place,
    place_id: typeof place.id === "string" ? place.id : null,
  };
}

export function toSavedPayload(item, source = "explore", city = null) {
  const rawCategory = String(item?.category ?? "sights").trim().toLowerCase();
  const category = VALID_CATEGORIES.has(rawCategory) ? rawCategory : "sights";
  const resolvedPlaceId =
    typeof item?.place_id === "string" && item.place_id.trim()
      ? item.place_id.trim()
      : source === "explore" && typeof item?.id === "string" && item.id.trim()
        ? item.id.trim()
        : null;

  const rawCity =
    typeof city === "string" && city.trim()
      ? city.trim()
      : typeof item?.city === "string" && item.city.trim()
        ? item.city.trim()
        : null;

  const rawAddress =
    typeof item?.address === "string" && item.address.trim()
      ? item.address.trim()
      : null;

  return {
    place_id: resolvedPlaceId,
    name: String(item?.name ?? "").trim(),
    category,
    lat: Number(item?.lat),
    lon: Number(item?.lon),
    address: rawAddress,
    city: rawCity,
    source: source === "plan" || source === "trip" ? source : "explore",
  };
}

export function collectionLabel(name) {
  if (typeof name !== "string" || !name.trim()) {
    return "All saved";
  }
  return name.trim();
}

export function filterSaved(items, filters = {}) {
  if (!Array.isArray(items)) return [];
  const collection =
    typeof filters.collection === "string" ? filters.collection.trim().toLowerCase() : "";
  const category =
    typeof filters.category === "string" ? filters.category.trim().toLowerCase() : "";
  const city = typeof filters.city === "string" ? filters.city.trim().toLowerCase() : "";
  const query = typeof filters.q === "string" ? filters.q.trim().toLowerCase() : "";

  return items.filter((item) => {
    if (collection && String(item?.collection || "").trim().toLowerCase() !== collection) {
      return false;
    }
    if (category && String(item?.category || "").trim().toLowerCase() !== category) {
      return false;
    }
    if (city && String(item?.city || "").trim().toLowerCase() !== city) {
      return false;
    }
    if (query) {
      const haystack = [item?.name, item?.city, item?.address, item?.note, item?.collection]
        .filter(Boolean)
        .join(" ")
        .toLowerCase();
      if (!haystack.includes(query)) return false;
    }
    return true;
  });
}

export function groupByCity(items) {
  if (!Array.isArray(items) || items.length === 0) return [];
  const groups = new Map();
  for (const item of items) {
    const rawCity = typeof item?.city === "string" ? item.city.trim() : "";
    const label = rawCity || "Other places";
    const key = rawCity ? rawCity.toLowerCase() : "~other";
    if (!groups.has(key)) {
      groups.set(key, { city: label, items: [] });
    }
    groups.get(key).items.push(item);
  }
  return Array.from(groups.entries())
    .sort(([aKey, aVal], [bKey, bVal]) => {
      if (aKey === "~other") return 1;
      if (bKey === "~other") return -1;
      return aVal.city.localeCompare(bVal.city);
    })
    .map(([, group]) => group);
}

export function savedToMarkers(items) {
  if (!Array.isArray(items)) return [];
  const mapped = items.map((item, idx) => {
    const num = idx + 1;
    const cat = String(item?.category || "sights").toLowerCase();
    return {
      id: item?.id || item?.place_key || `saved-${num}`,
      name: item?.name || "Saved place",
      lat: item?.lat,
      lon: item?.lon,
      day: 1,
      order: num,
      label: String(num),
      color: CATEGORY_COLORS[cat] || CATEGORY_COLORS.sights,
      ariaLabel: `${num}. ${item?.name || "Saved place"}`,
    };
  });
  return cleanStops(mapped);
}

export function promptMentionsSaved(text) {
  if (typeof text !== "string" || !text.trim()) return false;
  const lowered = text.toLowerCase();
  return SAVED_PHRASES.some((phrase) => lowered.includes(phrase));
}
