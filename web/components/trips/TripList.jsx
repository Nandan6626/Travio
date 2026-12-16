"use client";

import { useEffect, useState } from "react";
import useSWR from "swr";
import ErrorState from "@/components/feedback/ErrorState";
import TripCard from "@/components/trips/TripCard";
import Button from "@/components/ui/Button";
import Card from "@/components/ui/Card";
import { toFriendlyMessage } from "@/lib/api/errors";
import { listTrips } from "@/lib/api/trips";

function TripsSkeleton() {
  return (
    <div aria-busy="true" className="grid gap-4 md:grid-cols-2">
      {[1, 2, 3, 4].map((idx) => (
        <div
          key={idx}
          className="h-32 rounded-card border border-border bg-surface motion-safe:animate-pulse"
        />
      ))}
    </div>
  );
}

export default function TripList() {
  const { data, error, isLoading, mutate } = useSWR("/trips?limit=20&offset=0");
  const [extraPages, setExtraPages] = useState([]);
  const [loadingMore, setLoadingMore] = useState(false);
  const [loadMoreError, setLoadMoreError] = useState("");
  const [nowMs, setNowMs] = useState(null);

  useEffect(() => {
    const t = setTimeout(() => setNowMs(Date.now()), 0);
    const interval = setInterval(() => setNowMs(Date.now()), 30000);
    return () => {
      clearTimeout(t);
      clearInterval(interval);
    };
  }, []);

  if (isLoading && !data) {
    return <TripsSkeleton />;
  }

  if (error && !data) {
    return (
      <ErrorState
        title="Couldn't load your trips"
        message={toFriendlyMessage(error)}
        onRetry={() => mutate()}
      />
    );
  }

  const firstItems = Array.isArray(data?.items) ? data.items : [];
  const allItems = [...firstItems, ...extraPages.flatMap((p) => p.items || [])];
  const lastPage = extraPages[extraPages.length - 1] || data;
  const hasMore = Boolean(lastPage?.has_more);

  if (allItems.length === 0) {
    return (
      <Card className="space-y-4 border-border bg-surface p-8 text-center">
        <p className="text-base text-text-muted">
          No trips yet. Plan a trip and save it here.
        </p>
        <div>
          <Button href="/plan" variant="primary" size="md">
            Plan a trip
          </Button>
        </div>
      </Card>
    );
  }

  async function handleLoadMore() {
    if (loadingMore || !hasMore) return;
    setLoadingMore(true);
    setLoadMoreError("");
    try {
      const next = await listTrips({ limit: 20, offset: allItems.length });
      setExtraPages((prev) => [...prev, next]);
    } catch (err) {
      setLoadMoreError(toFriendlyMessage(err));
    } finally {
      setLoadingMore(false);
    }
  }

  return (
    <div className="space-y-6">
      <div className="grid gap-4 md:grid-cols-2">
        {allItems.map((trip) => (
          <TripCard key={trip.id} trip={trip} nowMs={nowMs} />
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
  );
}
