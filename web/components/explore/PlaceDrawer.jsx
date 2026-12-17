"use client";

import { useEffect, useRef, useState } from "react";
import {
  Clock,
  Close,
  ExternalLink,
  Globe,
  MapPin,
  Phone,
} from "@/components/icons/Icons";
import HeartButton from "@/components/saved/HeartButton";
import Badge from "@/components/ui/Badge";
import Button from "@/components/ui/Button";
import Spinner from "@/components/ui/Spinner";
import { getPlace } from "@/lib/api/places";
import { CATEGORIES, formatAddress, safeExternalUrl } from "@/lib/explore";

const CATEGORY_LABELS = Object.fromEntries(CATEGORIES.map((c) => [c.id, c.label]));

function hostnameOf(url) {
  try {
    return new URL(url).hostname;
  } catch {
    return url;
  }
}

export default function PlaceDrawer({ place, city = "", onClose }) {
  const dialogRef = useRef(null);
  const [detailState, setDetailState] = useState({
    placeId: null,
    detail: null,
    error: false,
  });

  const activePlace = place;
  const activePlaceId = activePlace?.place_id || activePlace?.id || null;

  useEffect(() => {
    const dialog = dialogRef.current;
    if (!dialog) return;

    if (activePlace) {
      if (!dialog.open) {
        dialog.showModal();
      }
    } else if (dialog.open) {
      dialog.close();
    }
  }, [activePlace]);

  useEffect(() => {
    if (!activePlaceId) return;

    const controller = new AbortController();
    getPlace(activePlaceId, { signal: controller.signal })
      .then((data) => {
        if (controller.signal.aborted) return;
        setDetailState({ placeId: activePlaceId, detail: data, error: false });
      })
      .catch((err) => {
        if (controller.signal.aborted || err?.name === "AbortError") return;
        setDetailState({ placeId: activePlaceId, detail: null, error: true });
      });

    return () => {
      controller.abort();
    };
  }, [activePlaceId]);

  const loadedForCurrent =
    Boolean(activePlaceId) && detailState.placeId === activePlaceId;
  const isLoadingDetails = Boolean(activePlaceId && !loadedForCurrent);
  const details = loadedForCurrent ? detailState.detail : null;
  const detailsError = loadedForCurrent ? detailState.error : false;

  const display = details || activePlace;
  const websiteUrl = safeExternalUrl(details?.website);
  const wikiUrl = safeExternalUrl(details?.wikipedia);
  const address = formatAddress(display);
  const categoryLabel =
    CATEGORY_LABELS[display?.category] || display?.category || "";
  const osmUrl =
    display && typeof display.lat === "number" && typeof display.lon === "number"
      ? `https://www.openstreetmap.org/?mlat=${display.lat}&mlon=${display.lon}#map=18/${display.lat}/${display.lon}`
      : null;

  function handleDialogClick(event) {
    if (event.target === dialogRef.current) {
      onClose?.();
    }
  }

  return (
    <dialog
      ref={dialogRef}
      aria-label={display?.name || "Place details"}
      onCancel={(e) => {
        e.preventDefault();
        onClose?.();
      }}
      onClick={handleDialogClick}
      className="fixed inset-0 z-50 m-0 mt-auto max-h-[85vh] w-full max-w-none rounded-t-card border border-border bg-surface p-0 text-text shadow-xl backdrop:bg-black/50 md:mt-0 md:ml-auto md:h-full md:max-h-none md:w-[420px] md:rounded-none md:rounded-l-card"
    >
      {display && (
        <div className="flex h-full max-h-[85vh] flex-col md:max-h-none">
          <div className="flex items-start justify-between gap-3 border-b border-border p-5">
            <div className="min-w-0 space-y-1.5">
              {categoryLabel && <Badge tone="info">{categoryLabel}</Badge>}
              <h2 className="font-heading text-xl font-extrabold tracking-tight text-text">
                {display.name}
              </h2>
              {address && (
                <p className="flex items-start gap-1.5 text-sm text-text-muted">
                  <MapPin className="mt-0.5 h-4 w-4 shrink-0" />
                  <span>{address}</span>
                </p>
              )}
            </div>

            <button
              type="button"
              aria-label="Close"
              onClick={onClose}
              className="flex min-h-[44px] min-w-[44px] shrink-0 cursor-pointer items-center justify-center rounded-card text-text-muted transition-colors hover:bg-bg hover:text-text"
            >
              <Close className="h-5 w-5" />
            </button>
          </div>

          <div className="flex-1 space-y-4 overflow-y-auto p-5">
            {isLoadingDetails && (
              <div className="flex items-center gap-2 text-sm text-text-muted">
                <Spinner size="sm" />
                <span>Loading place details...</span>
              </div>
            )}

            {detailsError && (
              <p className="text-sm text-text-muted">
                More details aren&apos;t available right now.
              </p>
            )}

            {details?.description && (
              <p className="text-sm leading-relaxed text-text">
                {details.description}
              </p>
            )}

            <div className="space-y-3 text-sm">
              {details?.opening_hours && (
                <div className="flex items-start gap-2.5 text-text">
                  <Clock className="mt-0.5 h-4 w-4 shrink-0 text-text-muted" />
                  <span>{details.opening_hours}</span>
                </div>
              )}

              {details?.phone && (
                <div className="flex items-center gap-2.5">
                  <Phone className="h-4 w-4 shrink-0 text-text-muted" />
                  <a
                    href={`tel:${details.phone}`}
                    className="font-medium text-[var(--success-text)] underline-offset-4 hover:underline"
                  >
                    {details.phone}
                  </a>
                </div>
              )}

              {websiteUrl && (
                <div className="flex items-center gap-2.5">
                  <Globe className="h-4 w-4 shrink-0 text-text-muted" />
                  <a
                    href={websiteUrl}
                    target="_blank"
                    rel="noopener noreferrer"
                    className="inline-flex items-center gap-1 font-medium text-[var(--success-text)] underline-offset-4 hover:underline"
                  >
                    <span>{hostnameOf(websiteUrl)}</span>
                    <ExternalLink className="h-3.5 w-3.5" />
                  </a>
                </div>
              )}

              {wikiUrl && (
                <div>
                  <a
                    href={wikiUrl}
                    target="_blank"
                    rel="noopener noreferrer"
                    className="inline-flex items-center gap-1 font-medium text-[var(--success-text)] underline-offset-4 hover:underline"
                  >
                    <span>Wikipedia</span>
                    <ExternalLink className="h-3.5 w-3.5" />
                  </a>
                </div>
              )}

              {(details?.wheelchair || details?.internet_access) && (
                <div className="flex flex-wrap gap-2 pt-1">
                  {details.wheelchair && (
                    <Badge tone="neutral">
                      Wheelchair: {details.wheelchair}
                    </Badge>
                  )}
                  {details.internet_access && (
                    <Badge tone="neutral">
                      Internet: {details.internet_access}
                    </Badge>
                  )}
                </div>
              )}
            </div>
          </div>

          <div className="space-y-3 border-t border-border p-5">
            {osmUrl && (
              <a
                href={osmUrl}
                target="_blank"
                rel="noopener noreferrer"
                className="inline-flex min-h-[44px] w-full items-center justify-center gap-2 rounded-card border border-border bg-bg px-4 py-2.5 font-heading text-sm font-medium text-text transition-colors hover:border-text-muted"
              >
                <span>Open in OpenStreetMap</span>
                <ExternalLink className="h-4 w-4" />
              </a>
            )}

            <div className="grid grid-cols-1 gap-2 sm:grid-cols-2">
              <HeartButton
                item={
                  place
                    ? {
                        id: place.id,
                        place_id: place.id,
                        name: details?.name || place.name,
                        category: details?.category || place.category,
                        lat: details?.lat ?? place.lat,
                        lon: details?.lon ?? place.lon,
                        address: details?.address || place.address,
                      }
                    : null
                }
                source="explore"
                city={city}
                variant="button"
              />
              <Button
                variant="secondary"
                size="md"
                disabled
                className="w-full [&>span]:inline-flex [&>span]:items-center [&>span]:gap-2"
              >
                <span>Add to plan</span>
                <Badge tone="neutral">Coming soon</Badge>
              </Button>
            </div>
          </div>
        </div>
      )}
    </dialog>
  );
}
