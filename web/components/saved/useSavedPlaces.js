"use client";

import { useMemo } from "react";
import useSWR, { useSWRConfig } from "swr";
import { useToast } from "@/components/feedback/ToastProvider";
import { toFriendlyMessage } from "@/lib/api/errors";
import {
  listSavedCollections,
  lookupSavedPlaces,
  removeSavedPlace,
  removeSavedPlaceByKey,
  savePlace,
  updateSavedPlace,
} from "@/lib/api/savedPlaces";
import { savedKey, toSavedPayload } from "@/lib/saved";

export function useSavedPlaces(items = []) {
  const { showToast } = useToast();
  const { mutate: globalMutate } = useSWRConfig();

  const sortedKeys = useMemo(() => {
    if (!Array.isArray(items) || items.length === 0) return [];
    const set = new Set();
    for (const item of items) {
      if (!item || typeof item.name !== "string" || !item.name.trim()) continue;
      if (typeof item.lat !== "number" || typeof item.lon !== "number") continue;
      set.add(savedKey(item));
    }
    return Array.from(set).sort();
  }, [items]);

  const swrKey = sortedKeys.length > 0 ? ["saved-lookup", ...sortedKeys] : null;

  const { data, mutate } = useSWR(
    swrKey,
    () => lookupSavedPlaces(sortedKeys),
    {
      revalidateOnFocus: false,
      dedupingInterval: 10000,
    }
  );

  const savedMap = useMemo(() => data?.saved ?? {}, [data]);

  function getSavedId(item) {
    if (!item) return null;
    const key = savedKey(item);
    return savedMap[key] || null;
  }

  function isSaved(item) {
    return Boolean(getSavedId(item));
  }

  function invalidateSavedCaches() {
    globalMutate((k) => Array.isArray(k) && (k[0] === "saved-lookup" || k[0] === "saved-list"));
    globalMutate("saved-collections");
  }

  async function toggleSave({ item, source = "explore", city = null, onSavedAction }) {
    if (!item) return { ok: false };
    const normalized =
      source === "explore" && !item.place_id && item.id
        ? { ...item, place_id: item.id }
        : item;
    const key = savedKey(normalized);
    const existingId = savedMap[key] || null;
    const wasSaved = Boolean(existingId);

    const optimisticMap = { ...savedMap };
    if (wasSaved) {
      delete optimisticMap[key];
    } else {
      optimisticMap[key] = existingId || "__optimistic__";
    }

    if (swrKey) {
      mutate({ saved: optimisticMap }, { revalidate: false });
    }

    try {
      if (wasSaved) {
        if (existingId && existingId !== "__optimistic__") {
          await removeSavedPlace(existingId);
        } else {
          await removeSavedPlaceByKey(key);
        }
        invalidateSavedCaches();
        showToast({
          type: "info",
          message: `Removed ${item.name} from saved places.`,
        });
        return { ok: true, saved: false, record: null };
      } else {
        const payload = toSavedPayload(normalized, source, city);
        const created = await savePlace(payload);
        if (swrKey) {
          mutate(
            (prev) => ({
              saved: { ...(prev?.saved ?? {}), [key]: created.id },
            }),
            { revalidate: false }
          );
        }
        invalidateSavedCaches();
        showToast({
          type: "success",
          message: `Saved ${created.name} to your places.`,
          action: onSavedAction
            ? {
                label: "Add to collection",
                onClick: () => onSavedAction(created),
              }
            : undefined,
        });
        return { ok: true, saved: true, record: created };
      }
    } catch (err) {
      if (swrKey) {
        mutate({ saved: savedMap }, { revalidate: false });
      }
      showToast({
        type: "error",
        message: toFriendlyMessage(err),
      });
      return { ok: false, error: err };
    }
  }

  async function assignCollection(savedId, collectionName) {
    const updated = await updateSavedPlace(savedId, {
      collection: collectionName ? collectionName.trim() : null,
    });
    invalidateSavedCaches();
    showToast({
      type: "success",
      message: updated.collection
        ? `Added to "${updated.collection}".`
        : "Cleared collection.",
    });
    return updated;
  }

  return {
    savedMap,
    isSaved,
    getSavedId,
    toggleSave,
    assignCollection,
    invalidateSavedCaches,
  };
}

export function useSavedCollections() {
  return useSWR("saved-collections", listSavedCollections, {
    revalidateOnFocus: false,
    dedupingInterval: 10000,
  });
}
