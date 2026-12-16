"use client";

import { useEffect, useState } from "react";
import useSWR from "swr";
import ErrorState from "@/components/feedback/ErrorState";
import PlanSessionCard from "@/components/plan/PlanSessionCard";
import Button from "@/components/ui/Button";
import Card from "@/components/ui/Card";
import { listPlans } from "@/lib/api/plan";
import { planErrorMessage } from "@/lib/plan";

const PAGE_SIZE = 10;

function SessionsSkeleton() {
  return (
    <div aria-busy="true" className="space-y-3">
      {[1, 2, 3].map((idx) => (
        <div
          key={idx}
          className="h-[74px] rounded-card border border-border bg-surface motion-safe:animate-pulse"
        />
      ))}
    </div>
  );
}

export default function PlanSessionList() {
  const { data, error, isLoading, mutate } = useSWR(
    `/plan/sessions?limit=${PAGE_SIZE}&offset=0`
  );
  const [extraPages, setExtraPages] = useState([]);
  const [loadingMore, setLoadingMore] = useState(false);
  const [loadMoreError, setLoadMoreError] = useState("");
  const [nowMs, setNowMs] = useState(null);

  useEffect(() => {
    const syncTimer = setTimeout(() => setNowMs(Date.now()), 0);
    const interval = setInterval(() => setNowMs(Date.now()), 30000);
    return () => {
      clearTimeout(syncTimer);
      clearInterval(interval);
    };
  }, []);

  const firstItems = Array.isArray(data?.sessions) ? data.sessions : [];
  const allItems = [...firstItems, ...extraPages.flatMap((p) => p.sessions || [])];
  const lastPage = extraPages[extraPages.length - 1] || data;
  const hasMore = Boolean(lastPage?.has_more);

  async function handleLoadMore() {
    if (loadingMore || !hasMore) return;
    setLoadingMore(true);
    setLoadMoreError("");
    try {
      const next = await listPlans({ limit: PAGE_SIZE, offset: allItems.length });
      setExtraPages((prev) => [...prev, next]);
    } catch (err) {
      setLoadMoreError(planErrorMessage(err));
    } finally {
      setLoadingMore(false);
    }
  }

  function handleMutated() {
    setExtraPages([]);
    mutate();
  }

  if (isLoading && !data) {
    return <SessionsSkeleton />;
  }

  if (error && !data) {
    return (
      <ErrorState
        title="Couldn't load your planning chats"
        message={planErrorMessage(error)}
        onRetry={() => mutate()}
      />
    );
  }

  if (allItems.length === 0) {
    return (
      <Card className="border-border bg-surface p-8 text-center">
        <p className="text-sm text-text-muted">No planning chats yet.</p>
      </Card>
    );
  }

  return (
    <div className="space-y-4">
      <ul className="space-y-3">
        {allItems.map((session) => (
          <li key={session.id}>
            <PlanSessionCard
              session={session}
              nowMs={nowMs}
              onMutated={handleMutated}
            />
          </li>
        ))}
      </ul>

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
