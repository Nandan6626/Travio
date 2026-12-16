import { dayColor } from "@/lib/map/colors";

export function isValidCoord(lat, lon) {
  if (typeof lat !== "number" || typeof lon !== "number") return false;
  if (!Number.isFinite(lat) || !Number.isFinite(lon)) return false;
  if (lat < -90 || lat > 90 || lon < -180 || lon > 180) return false;
  if (lat === 0 && lon === 0) return false;
  return true;
}

export function cleanStops(stops) {
  if (!Array.isArray(stops)) return [];
  return stops
    .filter((stop) => stop && typeof stop === "object" && isValidCoord(stop.lat, stop.lon))
    .slice()
    .sort((a, b) => (Number(a.day) || 0) - (Number(b.day) || 0) || (Number(a.order) || 0) - (Number(b.order) || 0));
}

export function filterByDay(stops, day) {
  if (!Array.isArray(stops)) return [];
  if (day === null || day === undefined || day === "all") {
    return stops;
  }
  const target = Number(day);
  return stops.filter((stop) => Number(stop?.day) === target);
}

export function computeBounds(stops, extraCoords = []) {
  const valid = cleanStops(stops);
  const validExtra = Array.isArray(extraCoords)
    ? extraCoords.filter(
        (pt) => Array.isArray(pt) && pt.length >= 2 && isValidCoord(pt[1], pt[0])
      )
    : [];
  if (valid.length === 0 && validExtra.length === 0) return null;

  let minLat = Infinity;
  let maxLat = -Infinity;
  let minLon = Infinity;
  let maxLon = -Infinity;

  for (const stop of valid) {
    if (stop.lat < minLat) minLat = stop.lat;
    if (stop.lat > maxLat) maxLat = stop.lat;
    if (stop.lon < minLon) minLon = stop.lon;
    if (stop.lon > maxLon) maxLon = stop.lon;
  }

  for (const [lon, lat] of validExtra) {
    if (lat < minLat) minLat = lat;
    if (lat > maxLat) maxLat = lat;
    if (lon < minLon) minLon = lon;
    if (lon > maxLon) maxLon = lon;
  }

  if (minLat === maxLat && minLon === maxLon) {
    const pad = 0.01;
    return [
      [
        Number(Math.max(-180, minLon - pad).toFixed(6)),
        Number(Math.max(-90, minLat - pad).toFixed(6)),
      ],
      [
        Number(Math.min(180, maxLon + pad).toFixed(6)),
        Number(Math.min(90, maxLat + pad).toFixed(6)),
      ],
    ];
  }

  return [
    [minLon, minLat],
    [maxLon, maxLat],
  ];
}

export function routesToGeoJSON(routes, selectedDay = null, dimOtherDays = false) {
  if (!Array.isArray(routes)) {
    return { type: "FeatureCollection", features: [] };
  }

  const filterDay =
    selectedDay !== null && selectedDay !== undefined && selectedDay !== "all";
  const targetDay = filterDay ? Number(selectedDay) : null;

  const features = [];
  for (const route of routes) {
    if (!route || typeof route !== "object") continue;
    const isOtherDay = filterDay && Number(route.day) !== targetDay;
    if (isOtherDay && !dimOtherDays) continue;

    const coords = Array.isArray(route.coordinates)
      ? route.coordinates.filter(
          (pt) => Array.isArray(pt) && pt.length >= 2 && isValidCoord(pt[1], pt[0])
        )
      : [];

    if (coords.length < 2) continue;

    features.push({
      type: "Feature",
      properties: {
        day: route.day,
        color: dayColor(route.day),
        source: route.source === "osrm" ? "osrm" : "estimate",
        dimmed: isOtherDay,
      },
      geometry: {
        type: "LineString",
        coordinates: coords.map(([lon, lat]) => [lon, lat]),
      },
    });
  }

  return {
    type: "FeatureCollection",
    features,
  };
}

export function straightLineRoutes(stops) {
  const cleaned = cleanStops(stops);
  const byDay = new Map();

  for (const stop of cleaned) {
    const day = Number(stop.day) || 1;
    if (!byDay.has(day)) {
      byDay.set(day, []);
    }
    byDay.get(day).push([stop.lon, stop.lat]);
  }

  const routes = [];
  for (const [day, coordinates] of byDay.entries()) {
    if (coordinates.length >= 2) {
      routes.push({ day, coordinates });
    }
  }
  return routes;
}

export function markerLabel(stop) {
  if (typeof stop?.ariaLabel === "string" && stop.ariaLabel.trim()) {
    return stop.ariaLabel.trim();
  }
  return `Stop ${stop.order}: ${stop.name}, Day ${stop.day}`;
}
