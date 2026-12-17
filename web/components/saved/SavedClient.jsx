"use client";

import Link from "next/link";
import { useRouter, useSearchParams } from "next/navigation";
import { useMemo, useRef, useState } from "react";
import useSWR, { useSWRConfig } from "swr";
import ErrorState from "@/components/feedback/ErrorState";
import { useToast } from "@/components/feedback/ToastProvider";
import MapPanelLazy from "@/components/map/MapPanelLazy";
import AddToTripDialog from "@/components/saved/AddToTripDialog";
import CollectionChips from "@/components/saved/CollectionChips";
import SavedEditDialog from "@/components/saved/SavedEditDialog";
import SavedPlaceCard from "@/components/saved/SavedPlaceCard";
import { useSavedCollections } from "@/components/saved/useSavedPlaces";
import Button from "@/components/ui/Button";
import Card from "@/components/ui/Card";
import Input from "@/components/ui/Input";
import Spinner from "@/components/ui/Spinner";
import { toFriendlyMessage } from "@/lib/api/errors";
import {
  listSavedPlaces,
  removeSavedPlace,
  updateSavedPlace,
} from "@/lib/api/savedPlaces";
import { cn } from "@/lib/cn";
import { CATEGORIES } from "@/lib/explore";
import { filterSaved, groupByCity, savedToMarkers } from "@/lib/saved";

export default function SavedClient() {
  const router = useRouter();
  const searchParams = useSearchParams();
  const { showToast } = useToast();
  const { mutate: globalMutate } = useSWRConfig();

  const selectedCollection = searchParams.get("collection") || "";
  const selectedCity = searchParams.get("city") || "";
  const searchQuery = searchParams.get("q") || "";
  const [selectedCategory, setSelectedCategory] = useState("");
  const [mobileView, setMobileView] = useState("list");
  const [highlightedId, setHighlightedId] = useState(null);
  const [editingItem, setEditingItem] = useState(null);
  const [savingEdit, setSavingEdit] = useState(false);
  const [tripTarget, setTripTarget] = useState(null);
  const [removingId, setRemovingId] = useState(null);
  const [fitRequest, setFitRequest] = useState(1);

  const itemRefs = useRef(new Map());

  const {
    data: listData,
    error: listError,
    isLoading,
    mutate: mutateList,
  } = useSWR(["saved-list"], () => listSavedPlaces({ limit: 200 }), {
    revalidateOnFocus: false,
  });

  const { data: collectionsData, mutate: mutateCollections } =
    useSavedCollections();

  const allItems = useMemo(() => listData?.items || [], [listData]);

  const distinctCities = useMemo(() => {
    const map = new Map();
    for (const item of allItems) {
      const c = typeof item?.city === "string" ? item.city.trim() : "";
      if (c && !map.has(c.toLowerCase())) {
        map.set(c.toLowerCase(), c);
      }
    }
    return Array.from(map.values()).sort((a, b) => a.localeCompare(b));
  }, [allItems]);

  const filteredItems = useMemo(
    () =>
      filterSaved(allItems, {
        collection: selectedCollection,
        category: selectedCategory,
        city: selectedCity,
        q: searchQuery,
      }),
    [allItems, selectedCollection, selectedCategory, selectedCity, searchQuery]
  );

  const cityGroups = useMemo(() => groupByCity(filteredItems), [filteredItems]);
  const orderedForNumbers = useMemo(
    () => cityGroups.flatMap((g) => g.items),
    [cityGroups]
  );

  const itemNumberMap = useMemo(() => {
    const map = new Map();
    orderedForNumbers.forEach((item, idx) => {
      map.set(item.id, idx + 1);
    });
    return map;
  }, [orderedForNumbers]);

  const markers = useMemo(
    () => savedToMarkers(orderedForNumbers),
    [orderedForNumbers]
  );

  function updateParams(patch) {
    const next = new URLSearchParams(searchParams.toString());
    for (const [k, v] of Object.entries(patch)) {
      if (v && String(v).trim()) {
        next.set(k, String(v).trim());
      } else {
        next.delete(k);
      }
    }
    const qs = next.toString();
    router.replace(qs ? `/saved?${qs}` : "/saved", { scroll: false });
  }

  function invalidateAllSaved() {
    globalMutate((k) => Array.isArray(k) && k[0] === "saved-lookup");
    mutateCollections();
  }

  async function handleEditSave(id, patch) {
    setSavingEdit(true);
    try {
      const updated = await updateSavedPlace(id, patch);
      mutateList(
        (prev) => ({
          ...(prev || {}),
          items: (prev?.items || []).map((it) => (it.id === id ? updated : it)),
        }),
        { revalidate: false }
      );
      invalidateAllSaved();
      setEditingItem(null);
      showToast({ type: "success", message: "Saved place updated." });
    } catch (err) {
      showToast({ type: "error", message: toFriendlyMessage(err) });
    } finally {
      setSavingEdit(false);
    }
  }

  async function handleRemove(item) {
    const prevSnapshot = listData;
    setRemovingId(item.id);
    mutateList(
      (prev) => ({
        ...(prev || {}),
        items: (prev?.items || []).filter((it) => it.id !== item.id),
      }),
      { revalidate: false }
    );
    try {
      await removeSavedPlace(item.id);
      invalidateAllSaved();
      showToast({
        type: "info",
        message: `Removed ${item.name} from saved places.`,
      });
    } catch (err) {
      mutateList(prevSnapshot, { revalidate: false });
      showToast({ type: "error", message: toFriendlyMessage(err) });
    } finally {
      setRemovingId(null);
    }
  }

  function handlePinClick(stop) {
    setHighlightedId(stop.id);
    const el = itemRefs.current.get(stop.id);
    if (el) {
      const reducedMotion =
        typeof window !== "undefined" &&
        window.matchMedia("(prefers-reduced-motion: reduce)").matches;
      el.scrollIntoView({
        block: "nearest",
        behavior: reducedMotion ? "auto" : "smooth",
      });
    }
  }

  function handleSelectCard(item) {
    setHighlightedId(item.id);
    setFitRequest((n) => n + 1);
  }

  const collections = collectionsData?.collections || [];
  const totalCount = collectionsData?.all ?? allItems.length;

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="font-heading text-2xl font-extrabold tracking-tight text-text sm:text-3xl">
            Saved places
          </h1>
          <p className="mt-1 text-sm text-text-muted">
            Your favourite stops across cities, ready to drop into trips or AI
            plans.
          </p>
        </div>

        <Link
          href="/explore"
          className="inline-flex min-h-[42px] items-center justify-center rounded-card border border-border bg-surface px-4 py-2 font-heading text-sm font-semibold text-text transition-colors hover:border-accent"
        >
          Explore more places
        </Link>
      </div>

      {isLoading ? (
        <div className="flex items-center justify-center py-16">
          <Spinner size="lg" label="Loading saved places" />
        </div>
      ) : listError ? (
        <ErrorState
          title="Could not load saved places"
          message={toFriendlyMessage(listError)}
          onRetry={() => mutateList()}
        />
      ) : allItems.length === 0 ? (
        <Card className="mx-auto max-w-xl space-y-3 p-6 text-center sm:p-8">
          <h2 className="font-heading text-xl font-bold text-text">
            No saved places yet
          </h2>
          <p className="text-sm leading-relaxed text-text-muted">
            Tap the heart icon on any place in Explore, a generated plan, or a
            trip to bookmark it here.
          </p>
          <div className="flex flex-wrap justify-center gap-3 pt-2">
            <Link
              href="/explore"
              className="inline-flex min-h-[44px] items-center justify-center rounded-card bg-accent px-5 py-2.5 font-heading text-sm font-semibold text-white hover:bg-accent-hover"
            >
              Explore places
            </Link>
            <Link
              href="/plan"
              className="inline-flex min-h-[44px] items-center justify-center rounded-card border border-border bg-surface px-5 py-2.5 font-heading text-sm font-semibold text-text hover:border-text-muted"
            >
              Plan a trip
            </Link>
          </div>
        </Card>
      ) : (
        <>
          <div className="space-y-3">
            <CollectionChips
              collections={collections}
              total={totalCount}
              selected={selectedCollection}
              onSelect={(col) => updateParams({ collection: col })}
            />

            <div className="grid grid-cols-1 gap-3 sm:grid-cols-[minmax(0,1fr)_auto]">
              <Input
                id="saved-search"
                aria-label="Filter saved places"
                placeholder="Search saved places by name, city, or note..."
                value={searchQuery}
                onChange={(e) => updateParams({ q: e.target.value })}
              />

              {distinctCities.length > 1 && (
                <select
                  aria-label="Filter by city"
                  value={selectedCity}
                  onChange={(e) => updateParams({ city: e.target.value })}
                  className="min-h-[44px] rounded-card border border-border bg-surface px-3.5 py-2 text-sm text-text focus:border-accent focus:outline-none"
                >
                  <option value="">All cities</option>
                  {distinctCities.map((c) => (
                    <option key={c} value={c}>
                      {c}
                    </option>
                  ))}
                </select>
              )}
            </div>

            <div className="flex flex-wrap items-center gap-2">
              <button
                type="button"
                onClick={() => setSelectedCategory("")}
                className={cn(
                  "rounded-pill border px-3 py-1 text-xs font-medium transition-colors",
                  !selectedCategory
                    ? "border-primary bg-primary text-white"
                    : "border-border bg-surface text-text-muted hover:text-text"
                )}
              >
                All types
              </button>
              {CATEGORIES.map((cat) => {
                const active = selectedCategory === cat.id;
                return (
                  <button
                    key={cat.id}
                    type="button"
                    onClick={() =>
                      setSelectedCategory(active ? "" : cat.id)
                    }
                    className={cn(
                      "rounded-pill border px-3 py-1 text-xs font-medium transition-colors",
                      active
                        ? "border-primary bg-primary text-white"
                        : "border-border bg-surface text-text-muted hover:text-text"
                    )}
                  >
                    {cat.label}
                  </button>
                );
              })}
            </div>
          </div>

          <div className="flex items-center gap-2 lg:hidden">
            <Button
              type="button"
              variant={mobileView === "list" ? "primary" : "secondary"}
              size="sm"
              onClick={() => setMobileView("list")}
            >
              List ({filteredItems.length})
            </Button>
            <Button
              type="button"
              variant={mobileView === "map" ? "primary" : "secondary"}
              size="sm"
              onClick={() => setMobileView("map")}
            >
              Map
            </Button>
          </div>

          {filteredItems.length === 0 ? (
            <Card className="space-y-2 p-6 text-center">
              <p className="font-heading text-base font-bold text-text">
                No saved places match these filters
              </p>
              <Button
                type="button"
                variant="secondary"
                size="sm"
                onClick={() => {
                  setSelectedCategory("");
                  updateParams({ collection: "", city: "", q: "" });
                }}
              >
                Clear filters
              </Button>
            </Card>
          ) : (
            <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
              <div
                className={cn(
                  "space-y-6",
                  mobileView === "list" ? "block" : "hidden lg:block"
                )}
              >
                {cityGroups.map((group) => (
                  <section key={group.city} className="space-y-3">
                    <div className="flex flex-wrap items-center justify-between gap-2 border-b border-border pb-2">
                      <h2 className="font-heading text-lg font-extrabold text-text">
                        {group.city}{" "}
                        <span className="text-sm font-medium text-text-muted">
                          ({group.items.length})
                        </span>
                      </h2>
                      {group.city !== "Other places" && (
                        <Link
                          href={`/plan?q=${encodeURIComponent(
                            `2 days in ${group.city} with my saved places`
                          )}`}
                          className="inline-flex min-h-[36px] items-center rounded-card border border-accent/40 bg-accent/10 px-3 py-1.5 font-heading text-xs font-semibold text-accent transition-colors hover:bg-accent hover:text-white"
                        >
                          Plan a trip with these
                        </Link>
                      )}
                    </div>

                    <div className="space-y-2.5">
                      {group.items.map((item) => (
                        <div
                          key={item.id}
                          ref={(node) => {
                            if (node) itemRefs.current.set(item.id, node);
                            else itemRefs.current.delete(item.id);
                          }}
                        >
                          <SavedPlaceCard
                            item={item}
                            number={itemNumberMap.get(item.id) || 1}
                            highlighted={highlightedId === item.id}
                            removing={removingId === item.id}
                            onHover={setHighlightedId}
                            onSelect={handleSelectCard}
                            onEdit={setEditingItem}
                            onAddToTrip={setTripTarget}
                            onRemove={handleRemove}
                          />
                        </div>
                      ))}
                    </div>
                  </section>
                ))}
              </div>

              <div
                className={cn(
                  "h-[60vh] lg:sticky lg:top-20 lg:h-[calc(100vh-180px)]",
                  mobileView === "map" ? "block" : "hidden lg:block"
                )}
              >
                <MapPanelLazy
                  stops={markers}
                  routes={[]}
                  highlightedStopId={highlightedId}
                  onStopClick={handlePinClick}
                  onStopHover={setHighlightedId}
                  fitRequest={fitRequest}
                  height="100%"
                  ariaLabel="Map of saved places"
                />
              </div>
            </div>
          )}
        </>
      )}

      <SavedEditDialog
        open={Boolean(editingItem)}
        item={editingItem}
        collections={collections}
        saving={savingEdit}
        onSave={handleEditSave}
        onClose={() => setEditingItem(null)}
      />

      <AddToTripDialog
        open={Boolean(tripTarget)}
        item={tripTarget}
        onClose={() => setTripTarget(null)}
      />
    </div>
  );
}
