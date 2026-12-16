"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import useSWR from "swr";
import ErrorState from "@/components/feedback/ErrorState";
import PlanStatusBadge from "@/components/plan/PlanStatusBadge";
import Card from "@/components/ui/Card";
import { formatRelativeTime, planErrorMessage } from "@/lib/plan";

function RecentPlansSkeleton() {
  return (
    <div aria-busy="true" className="space-y-3">
      {[1, 2, 3].map((idx) => (
        <div
          key={idx}
          className="h-[68px] rounded-card border border-border bg-surface motion-safe:animate-pulse"
        />
      ))}
    </div>
  );
}

export default function RecentPlans() {
  const { data, error, isLoading, mutate } = useSWR("/plan/sessions?limit=5");
  const [nowMs, setNowMs] = useState(null);

  useEffect(() => {
    const syncTimer = setTimeout(() => setNowMs(Date.now()), 0);
    const interval = setInterval(() => setNowMs(Date.now()), 30000);
    return () => {
      clearTimeout(syncTimer);
      clearInterval(interval);
    };
  }, []);

  const sessions = Array.isArray(data?.sessions) ? data.sessions : [];

  return (
    <section aria-labelledby="recent-plans-heading" className="max-w-3xl space-y-4">
      <h2
        id="recent-plans-heading"
        className="font-heading text-xl font-bold text-text"
      >
        Your recent plans
      </h2>

      {isLoading && <RecentPlansSkeleton />}

      {!isLoading && error && (
        <ErrorState
          title="Couldn't load your recent plans"
          message={planErrorMessage(error)}
          onRetry={() => mutate()}
        />
      )}

      {!isLoading && !error && sessions.length === 0 && (
        <Card className="py-8 text-center">
          <p className="text-sm text-text-muted">
            No plans yet. Your first one will show here.
          </p>
        </Card>
      )}

      {!isLoading && !error && sessions.length > 0 && (
        <ul className="space-y-2.5">
          {sessions.map((session) => {
            const rel =
              nowMs !== null
                ? formatRelativeTime(session.updated_at || session.created_at, nowMs)
                : "";
            return (
              <li key={session.id}>
                <Link
                  href={`/plan/${session.id}`}
                  className="flex min-h-[64px] items-center justify-between gap-4 rounded-card border border-border bg-surface px-4 py-3 transition-colors hover:border-text-muted/60 hover:bg-bg"
                >
                  <div className="min-w-0 space-y-1">
                    <p className="truncate font-heading text-sm font-semibold text-text">
                      {session.title}
                    </p>
                    {rel && (
                      <p className="text-xs text-text-muted">{rel}</p>
                    )}
                  </div>
                  <PlanStatusBadge status={session.status} className="shrink-0" />
                </Link>
              </li>
            );
          })}
        </ul>
      )}
    </section>
  );
}
