"use client";

import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import Map, {
  AttributionControl,
  Layer,
  Marker,
  NavigationControl,
  Source,
} from "react-map-gl/maplibre";
import "maplibre-gl/dist/maplibre-gl.css";
import MapFallback from "@/components/map/MapFallback";
import StopMarker from "@/components/map/StopMarker";
import useMapTheme from "@/components/map/useMapTheme";
import { cn } from "@/lib/cn";
import { ROUTE_CASING_COLORS } from "@/lib/map/colors";
import {
  cleanStops,
  computeBounds,
  filterByDay,
  routesToGeoJSON,
} from "@/lib/map/geo";
import { getMapStyleUrl, MAP_ATTRIBUTION } from "@/lib/map/styles";

const INDIA_CENTER = {
  longitude: 78.9629,
  latitude: 20.5937,
  zoom: 4,
};

function checkWebGLSupport() {
  if (typeof document === "undefined") return true;
  try {
    const canvas = document.createElement("canvas");
    return Boolean(
      canvas.getContext("webgl2") || canvas.getContext("webgl")
    );
  } catch {
    return false;
  }
}

/**
 * Reusable interactive MapLibre + Geoapify trip map.
 *
 * @param {object} props
 * @param {Array<{id: string, name: string, lat: number, lon: number, day: number, order: number}>} [props.stops]
 * @param {Array<{day: number, coordinates: Array<[number, number]>}>} [props.routes]
 * @param {number|"all"|null} [props.selectedDay]
 * @param {boolean} [props.dimOtherDays]
 * @param {string|null} [props.highlightedStopId]
 * @param {(stop: object) => void} [props.onStopClick]
 * @param {(stopId: string|null) => void} [props.onStopHover]
 * @param {number|string} [props.height]
 * @param {string} [props.className]
 * @param {string} [props.ariaLabel]
 * @param {number} [props.fitPadding]
 * @param {number} [props.fitRequest]
 * @param {import("react").ReactNode} [props.children]
 */
export default function MapPanel({
  stops = [],
  routes = [],
  selectedDay = null,
  dimOtherDays = false,
  highlightedStopId = null,
  onStopClick,
  onStopHover,
  onMapClick,
  customMarker = null,
  height = 480,
  className,
  ariaLabel = "Trip map",
  fitPadding = 48,
  fitRequest = 0,
  children,
}) {
  const theme = useMapTheme();
  const mapRef = useRef(null);
  const mapLoadedRef = useRef(false);

  const [webglSupported] = useState(() => checkWebGLSupport());
  const [loadFailed, setLoadFailed] = useState(false);
  const [mapInstanceKey, setMapInstanceKey] = useState(0);

  const apiKey = (process.env.NEXT_PUBLIC_GEOAPIFY_MAP_KEY || "").trim();
  const mapStyle = getMapStyleUrl(theme, apiKey);

  const hasSelectedDay =
    selectedDay !== null && selectedDay !== undefined && selectedDay !== "all";

  const cleanedStops = useMemo(() => cleanStops(stops), [stops]);
  const focusStops = useMemo(
    () => filterByDay(cleanedStops, selectedDay),
    [cleanedStops, selectedDay]
  );
  const visibleStops = useMemo(
    () => (dimOtherDays && hasSelectedDay ? cleanedStops : focusStops),
    [dimOtherDays, hasSelectedDay, cleanedStops, focusStops]
  );
  const focusRouteCoords = useMemo(() => {
    if (!Array.isArray(routes)) return [];
    const targetDay = hasSelectedDay ? Number(selectedDay) : null;
    const coords = [];
    for (const r of routes) {
      if (!r || !Array.isArray(r.coordinates)) continue;
      if (hasSelectedDay && Number(r.day) !== targetDay) continue;
      coords.push(...r.coordinates);
    }
    return coords;
  }, [routes, hasSelectedDay, selectedDay]);

  const routesGeoJSON = useMemo(
    () => routesToGeoJSON(routes, selectedDay, dimOtherDays),
    [routes, selectedDay, dimOtherDays]
  );

  const hasOsrmRoute = useMemo(
    () => Array.isArray(routes) && routes.some((r) => r?.source === "osrm"),
    [routes]
  );
  const attributionText = hasOsrmRoute
    ? `${MAP_ATTRIBUTION} · Routes © OSRM`
    : MAP_ATTRIBUTION;

  const fitBoundsNow = useCallback(
    (animate = true) => {
      const map = mapRef.current;
      if (!map || !mapLoadedRef.current) return;
      const bounds = computeBounds(focusStops, focusRouteCoords);
      if (!bounds) return;

      const reducedMotion =
        typeof window !== "undefined" &&
        window.matchMedia("(prefers-reduced-motion: reduce)").matches;

      map.fitBounds(bounds, {
        padding: fitPadding,
        maxZoom: 14,
        duration: animate && !reducedMotion ? 800 : 0,
      });
    },
    [focusStops, focusRouteCoords, fitPadding]
  );

  useEffect(() => {
    if (!mapLoadedRef.current) return;
    fitBoundsNow(true);
  }, [fitBoundsNow, fitRequest]);

  const initialBounds = useMemo(
    () => computeBounds(focusStops, focusRouteCoords),
    // Computed for initial mount only; subsequent updates use fitBoundsNow.
    // eslint-disable-next-line react-hooks/exhaustive-deps
    [mapInstanceKey]
  );

  const initialViewState = useMemo(() => {
    if (initialBounds) {
      return {
        bounds: initialBounds,
        fitBoundsOptions: { padding: fitPadding, maxZoom: 14 },
      };
    }
    return INDIA_CENTER;
  }, [initialBounds, fitPadding]);

  function handleMapError(event) {
    const err = event?.error;
    const status = err?.status;
    const rawMsg = typeof err?.message === "string" ? err.message : "";
    const safeMsg = rawMsg.replace(/apiKey=[^&\s]+/gi, "apiKey=[redacted]");

    if (
      status === 401 ||
      status === 403 ||
      safeMsg.toLowerCase().includes("style") ||
      safeMsg.toLowerCase().includes("failed to fetch") ||
      safeMsg.toLowerCase().includes("network")
    ) {
      console.warn("Map failed to load:", status || safeMsg || "unknown error");
      setLoadFailed(true);
    }
  }

  function handleRetry() {
    mapLoadedRef.current = false;
    setLoadFailed(false);
    setMapInstanceKey((k) => k + 1);
  }

  if (!mapStyle) {
    return (
      <MapFallback
        reason="no-key"
        stops={visibleStops}
        height={height}
        className={className}
      />
    );
  }

  if (!webglSupported) {
    return (
      <MapFallback
        reason="no-webgl"
        stops={visibleStops}
        height={height}
        className={className}
      />
    );
  }

  if (loadFailed) {
    return (
      <MapFallback
        reason="load-failed"
        stops={visibleStops}
        onRetry={handleRetry}
        height={height}
        className={className}
      />
    );
  }

  const heightStyle = {
    height: typeof height === "number" ? `${height}px` : height,
  };

  return (
    <div
      role="region"
      aria-label={ariaLabel}
      style={heightStyle}
      className={cn(
        "relative w-full overflow-hidden rounded-card border border-border bg-surface",
        className
      )}
    >
      <Map
        key={mapInstanceKey}
        ref={mapRef}
        reuseMaps
        mapStyle={mapStyle}
        initialViewState={initialViewState}
        attributionControl={false}
        cursor={onMapClick ? "crosshair" : undefined}
        onClick={(event) => {
          if (onMapClick && event?.lngLat) {
            onMapClick({ lat: event.lngLat.lat, lon: event.lngLat.lng });
          }
        }}
        onLoad={() => {
          mapLoadedRef.current = true;
        }}
        onError={handleMapError}
        style={{ width: "100%", height: "100%" }}
      >
        <NavigationControl position="top-right" />
        <AttributionControl
          position="bottom-right"
          compact={false}
          customAttribution={attributionText}
        />

        <Source id="travio-routes" type="geojson" data={routesGeoJSON}>
          <Layer
            id="travio-routes-casing"
            type="line"
            layout={{ "line-cap": "round", "line-join": "round" }}
            paint={{
              "line-color":
                theme === "dark"
                  ? ROUTE_CASING_COLORS.dark
                  : ROUTE_CASING_COLORS.light,
              "line-width": 7,
              "line-opacity": ["case", ["boolean", ["get", "dimmed"], false], 0.2, 0.9],
            }}
          />
          <Layer
            id="travio-routes-road"
            type="line"
            filter={["==", ["get", "source"], "osrm"]}
            layout={{ "line-cap": "round", "line-join": "round" }}
            paint={{
              "line-color": ["get", "color"],
              "line-width": 4.5,
              "line-opacity": ["case", ["boolean", ["get", "dimmed"], false], 0.2, 0.92],
            }}
          />
          <Layer
            id="travio-routes-estimate"
            type="line"
            filter={["==", ["get", "source"], "estimate"]}
            layout={{ "line-cap": "round", "line-join": "round" }}
            paint={{
              "line-color": ["get", "color"],
              "line-width": 3,
              "line-dasharray": [1.5, 1.5],
              "line-opacity": ["case", ["boolean", ["get", "dimmed"], false], 0.2, 0.85],
            }}
          />
        </Source>

        {visibleStops.map((stop) => {
          const isHighlighted = highlightedStopId === stop.id;
          const isDimmed =
            dimOtherDays &&
            hasSelectedDay &&
            Number(stop.day) !== Number(selectedDay);
          const suppressTooltip = Boolean(highlightedStopId && !isHighlighted);

          return (
            <Marker
              key={stop.id}
              longitude={stop.lon}
              latitude={stop.lat}
              anchor="bottom"
              style={{ zIndex: isHighlighted ? 20 : isDimmed ? 0 : 1 }}
            >
              <StopMarker
                stop={stop}
                highlighted={isHighlighted}
                dimmed={isDimmed}
                suppressTooltip={suppressTooltip}
                onClick={onStopClick}
                onHover={onStopHover}
              />
            </Marker>
          );
        })}
        {customMarker &&
          typeof customMarker.lat === "number" &&
          typeof customMarker.lon === "number" && (
            <Marker
              longitude={customMarker.lon}
              latitude={customMarker.lat}
              anchor="bottom"
              style={{ zIndex: 30 }}
            >
              <div
                aria-label={customMarker.label || "Picked location"}
                className="flex h-7 w-7 items-center justify-center rounded-full border-2 border-white bg-accent font-heading text-xs font-bold text-text shadow-md"
              >
                +
              </div>
            </Marker>
          )}
      </Map>
      {children}
    </div>
  );
}
