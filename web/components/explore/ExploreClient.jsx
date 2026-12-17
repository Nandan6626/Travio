"use client";

import { useEffect, useMemo, useRef, useState } from "react";
import { useRouter, useSearchParams } from "next/navigation";
import CategoryTabs from "@/components/explore/CategoryTabs";
import ExploreEmpty from "@/components/explore/ExploreEmpty";
import PlaceDrawer from "@/components/explore/PlaceDrawer";
import ResultsList from "@/components/explore/ResultsList";
import SearchBar from "@/components/explore/SearchBar";
import ErrorState from "@/components/feedback/ErrorState";
import MapPanelLazy from "@/components/map/MapPanelLazy";
import { ApiError, toFriendlyMessage } from "@/lib/api/errors";
import { searchPlaces } from "@/lib/api/places";
import { cn } from "@/lib/cn";
import {
  buildExploreUrl,
  parseExploreParams,
  placesToMarkers,
} from "@/lib/explore";

const PAGE_SIZE = 20;

export default function ExploreClient() {
  const router = useRouter();
  const searchParams = useSearchParams();
  const { city, category } = useMemo(
    () => parseExploreParams(searchParams),
    [searchParams]
  );

  const requestKey = city ? `${city}::${category}` : "";

  const [state, setState] = useState({
    resolvedKey: "",
    errorKey: "",
    cityInfo: null,
    results: [],
    hasMore: false,
    offset: 0,
    error: null,
    loadingMore: false,
  });
  const [retryCount, setRetryCount] = useState(0);
  const [fitRequest, setFitRequest] = useState(0);
  const [highlightedStopId, setHighlightedStopId] = useState(null);
  const [selectedPlace, setSelectedPlace] = useState(null);
  const [mobileView, setMobileView] = useState("list");

  const itemRefs = useRef(new Map());
  const returnFocusRef = useRef(null);

  useEffect(() => {
    if (!requestKey) return;

    const controller = new AbortController();
    searchPlaces({
      city,
      category,
      limit: PAGE_SIZE,
      offset: 0,
      signal: controller.signal,
    })
      .then((data) => {
        if (controller.signal.aborted) return;
        setState({
          resolvedKey: requestKey,
          errorKey: "",
          cityInfo: data?.city || null,
          results: Array.isArray(data?.results) ? data.results : [],
          hasMore: Boolean(data?.has_more),
          offset: 0,
          error: null,
          loadingMore: false,
        });
        setFitRequest((n) => n + 1);
      })
      .catch((err) => {
        if (controller.signal.aborted || err?.name === "AbortError") return;
        setState({
          resolvedKey: "",
          errorKey: requestKey,
          cityInfo: null,
          results: [],
          hasMore: false,
          offset: 0,
          error: err,
          loadingMore: false,
        });
      });

    return () => {
      controller.abort();
    };
  }, [requestKey, city, category, retryCount]);

  const isLoading = Boolean(
    requestKey &&
      state.resolvedKey !== requestKey &&
      state.errorKey !== requestKey
  );
  const hasError = Boolean(requestKey && state.errorKey === requestKey);
  const hasResults = Boolean(requestKey && state.resolvedKey === requestKey);

  const results = useMemo(
    () => (hasResults ? state.results : []),
    [hasResults, state.results]
  );
  const markers = useMemo(() => placesToMarkers(results, 0), [results]);

  function handleSearchCity(nextCity) {
    setHighlightedStopId(null);
    setSelectedPlace(null);
    router.push(buildExploreUrl({ city: nextCity, category }), {
      scroll: false,
    });
  }

  function handleCategoryChange(nextCategory) {
    setHighlightedStopId(null);
    setSelectedPlace(null);
    router.replace(buildExploreUrl({ city, category: nextCategory }), {
      scroll: false,
    });
  }

  async function handleLoadMore() {
    if (state.loadingMore || !state.hasMore || !city) return;
    const nextOffset = state.offset + PAGE_SIZE;
    setState((prev) => ({ ...prev, loadingMore: true }));

    try {
      const data = await searchPlaces({
        city,
        category,
        limit: PAGE_SIZE,
        offset: nextOffset,
      });
      const moreResults = Array.isArray(data?.results) ? data.results : [];
      setState((prev) => {
        const existingIds = new Set(prev.results.map((r) => r.id));
        const uniqueNew = moreResults.filter((r) => !existingIds.has(r.id));
        return {
          ...prev,
          results: [...prev.results, ...uniqueNew],
          hasMore: Boolean(data?.has_more),
          offset: nextOffset,
          loadingMore: false,
        };
      });
      setFitRequest((n) => n + 1);
    } catch {
      setState((prev) => ({ ...prev, loadingMore: false }));
    }
  }

  function openDrawerForPlace(place) {
    if (typeof document !== "undefined" && document.activeElement instanceof HTMLElement) {
      returnFocusRef.current = document.activeElement;
    }
    setHighlightedStopId(place.id);
    setSelectedPlace(place);
  }

  function handlePinClick(stop) {
    const matched = results.find((r) => r.id === stop.id);
    if (!matched) return;

    const listEl = itemRefs.current.get(matched.id);
    if (listEl) {
      const reducedMotion = window.matchMedia(
        "(prefers-reduced-motion: reduce)"
      ).matches;
      listEl.scrollIntoView({
        block: "nearest",
        behavior: reducedMotion ? "auto" : "smooth",
      });
    }
    openDrawerForPlace(matched);
  }

  function handleCloseDrawer() {
    setSelectedPlace(null);
    const el = returnFocusRef.current;
    returnFocusRef.current = null;
    if (el && typeof el.focus === "function") {
      requestAnimationFrame(() => el.focus());
    }
  }

  function renderError() {
    const err = state.error;
    if (err instanceof ApiError && err.status === 404) {
      return (
        <ErrorState
          title="City not found"
          message={`We couldn't find a city called "${city}". Check the spelling or try a nearby big city.`}
        />
      );
    }
    return (
      <ErrorState
        title="Could not load places"
        message={toFriendlyMessage(err)}
        onRetry={() => setRetryCount((c) => c + 1)}
      />
    );
  }

  return (
    <div className="space-y-5">
      <SearchBar
        key={city}
        initialCity={city}
        onSearch={handleSearchCity}
        loading={isLoading}
      />

      <CategoryTabs value={category} onChange={handleCategoryChange} />

      {!city ? (
        <ExploreEmpty onSelectCity={handleSearchCity} />
      ) : (
        <>
          <div className="flex items-center justify-between gap-3">
            <p className="text-sm font-medium text-text-muted">
              {isLoading
                ? `Searching ${city}...`
                : hasResults
                  ? `Showing ${results.length} ${results.length === 1 ? "place" : "places"} in ${state.cityInfo?.formatted || city}`
                  : ""}
            </p>

            <div
              role="tablist"
              aria-label="Results view"
              className="inline-flex rounded-card border border-border bg-surface p-1 lg:hidden"
            >
              <button
                type="button"
                role="tab"
                aria-selected={mobileView === "list"}
                onClick={() => setMobileView("list")}
                className={cn(
                  "min-h-[36px] cursor-pointer rounded-card px-3 font-heading text-xs font-medium transition-colors",
                  mobileView === "list"
                    ? "bg-primary text-primary-text"
                    : "text-text-muted hover:text-text"
                )}
              >
                List
              </button>
              <button
                type="button"
                role="tab"
                aria-selected={mobileView === "map"}
                onClick={() => setMobileView("map")}
                className={cn(
                  "min-h-[36px] cursor-pointer rounded-card px-3 font-heading text-xs font-medium transition-colors",
                  mobileView === "map"
                    ? "bg-primary text-primary-text"
                    : "text-text-muted hover:text-text"
                )}
              >
                Map
              </button>
            </div>
          </div>

          <div className="grid grid-cols-1 gap-6 lg:grid-cols-[minmax(0,420px)_minmax(0,1fr)]">
            <div
              className={cn(
                "space-y-4 lg:max-h-[calc(100vh-160px)] lg:overflow-y-auto lg:pr-1",
                mobileView === "list" ? "block" : "hidden lg:block"
              )}
            >
              {hasError ? (
                renderError()
              ) : (
                <ResultsList
                  results={results}
                  cityName={state.cityInfo?.name || city}
                  category={category}
                  loading={isLoading}
                  loadingMore={state.loadingMore}
                  hasMore={state.hasMore}
                  highlightedStopId={highlightedStopId}
                  itemRefs={itemRefs}
                  onSelectPlace={openDrawerForPlace}
                  onHoverPlace={setHighlightedStopId}
                  onLoadMore={handleLoadMore}
                />
              )}
            </div>

            <div
              className={cn(
                "h-[60vh] lg:sticky lg:top-20 lg:h-[calc(100vh-160px)]",
                mobileView === "map" ? "block" : "hidden lg:block"
              )}
            >
              <MapPanelLazy
                stops={markers}
                routes={[]}
                highlightedStopId={highlightedStopId}
                onStopClick={handlePinClick}
                onStopHover={setHighlightedStopId}
                fitRequest={fitRequest}
                height="100%"
                ariaLabel={`Map of ${state.cityInfo?.name || city}`}
              />
            </div>
          </div>
        </>
      )}

      <PlaceDrawer
        place={selectedPlace}
        city={state.cityInfo?.name || city}
        onClose={handleCloseDrawer}
      />
    </div>
  );
}
