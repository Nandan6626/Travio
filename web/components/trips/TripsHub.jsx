"use client";

import { useCallback, useState } from "react";
import { useRouter, useSearchParams } from "next/navigation";
import useSWR from "swr";
import ErrorState from "@/components/feedback/ErrorState";
import TripCard from "@/components/trips/TripCard";
import TripSearch from "@/components/trips/TripSearch";
import TripTabs from "@/components/trips/TripTabs";
import Button from "@/components/ui/Button";
import Card from "@/components/ui/Card";
import { toFriendlyMessage } from "@/lib/api/errors";
import { listTrips } from "@/lib/api/trips";
import { buildTripsUrl, parseTripsParams } from "@/lib/trips";

const PAGE_SIZE = 12;

function TripsSkeleton() {
  return (
    <div aria-busy="true" className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
      {[1, 2, 3].map((idx) => (
        <div
          key={idx}
          className="h-64 rounded-card border border-border bg-surface motion-safe:animate-pulse"
        />
      ))}
    </div>
  );
}

function emptyCopyFor(tab, q) {
  if (q) {
    return {
      text: `No trips match "${q}".`,
      clearSearch: true,
      cta: false,
    };
  }
  if (tab === "past") {
    return {
      text: "Trips you've finished will show here.",
      clearSearch: false,
      cta: false,
    };
  }
  if (tab === "undated") {
    return {
      text: "Trips without dates show here.",
      clearSearch: false,
      cta: false,
    };
  }
  return {
    text: "No upcoming trips. Plan one or add dates to a trip.",
    clearSearch: false,
    cta: true,
  };
}

export default function TripsHub() {
  const router = useRouter();
  const searchParams = useSearchParams();
  const { tab, q } = parseTripsParams(searchParams);
  const filterKey = `${tab}|${q}`;

  const swrKey = (() => {
    const params = new URLSearchParams({
      when: tab,
      limit: String(PAGE_SIZE),
      offset: "0",
    });
    if (q) params.set("q", q);
    return `/trips?${params.toString()}`;
  })();

  const { data, error, isLoading, mutate } = useSWR(swrKey);
  const [pagedData, setPagedData] = useState({ key: filterKey, pages: [] });
  const [loadingMore, setLoadingMore] = useState(false);
  const [loadMoreError, setLoadMoreError] = useState("");

  const extraPages = pagedData.key === filterKey ? pagedData.pages : [];
  const firstItems = Array.isArray(data?.items) ? data.items : [];
  const allItems = [...firstItems, ...extraPages.flatMap((p) => p.items || [])];
  const lastPage = extraPages[extraPages.length - 1] || data;
  const hasMore = Boolean(lastPage?.has_more);
  const counts = data?.counts || null;

  const updateUrl = useCallback(
    (nextTab, nextQ) => {
      setLoadMoreError("");
      router.replace(buildTripsUrl({ tab: nextTab, q: nextQ }), {
        scroll: false,
      });
    },
    [router]
  );

  const handleSelectTab = useCallback(
    (nextTab) => {
      updateUrl(nextTab, q);
    },
    [q, updateUrl]
  );

  const handleSearch = useCallback(
    (nextQ) => {
      updateUrl(tab, nextQ);
    },
    [tab, updateUrl]
  );

  async function handleLoadMore() {
    if (loadingMore || !hasMore) return;
    setLoadingMore(true);
    setLoadMoreError("");
    const activeKey = filterKey;
    try {
      const next = await listTrips({
        when: tab,
        q,
        limit: PAGE_SIZE,
        offset: allItems.length,
      });
      setPagedData((prev) => ({
        key: activeKey,
        pages: prev.key === activeKey ? [...prev.pages, next] : [next],
      }));
    } catch (err) {
      setLoadMoreError(toFriendlyMessage(err));
    } finally {
      setLoadingMore(false);
    }
  }

  const empty = emptyCopyFor(tab, q);

  return (
    <section aria-label="Your trips" className="space-y-5">
      <div className="flex flex-col gap-4 sm:flex-row sm:items-end sm:justify-between">
        <div className="min-w-0 flex-1">
          <TripTabs activeTab={tab} counts={counts} onSelectTab={handleSelectTab} />
        </div>
        <TripSearch value={q} onSearch={handleSearch} />
      </div>

      {isLoading && !data && <TripsSkeleton />}

      {error && !data && (
        <ErrorState
          title="Couldn't load your trips"
          message={toFriendlyMessage(error)}
          onRetry={() => mutate()}
        />
      )}

      {data && allItems.length === 0 && (
        <Card className="space-y-4 border-border bg-surface p-8 text-center">
          <p className="text-base text-text-muted">{empty.text}</p>
          {empty.clearSearch && (
            <div>
              <Button
                type="button"
                variant="secondary"
                size="md"
                onClick={() => handleSearch("")}
              >
                Clear search
              </Button>
            </div>
          )}
          {empty.cta && (
            <div>
              <Button href="/plan" variant="primary" size="md">
                Plan a trip
              </Button>
            </div>
          )}
        </Card>
      )}

      {allItems.length > 0 && (
        <div className="space-y-6">
          <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
            {allItems.map((trip) => (
              <TripCard key={trip.id} trip={trip} />
            ))}
          </div>

          {loadMoreError && (
            <p role="alert" className="text-sm text-[var(--danger-text)]">
              {loadMoreError}
            </p>
          )}

          {hasMore && (
            <div className="flex justify-center">
              <Button
                type="button"
                variant="secondary"
                size="md"
                loading={loadingMore}
                onClick={handleLoadMore}
              >
                Load more
              </Button>
            </div>
          )}
        </div>
      )}
    </section>
  );
}
