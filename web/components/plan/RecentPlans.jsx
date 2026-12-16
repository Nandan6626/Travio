"use client";

import { useEffect, useState } from "react";
import useSWR from "swr";
import ErrorState from "@/components/feedback/ErrorState";
import PlanSessionCard from "@/components/plan/PlanSessionCard";
import Card from "@/components/ui/Card";
import { planErrorMessage } from "@/lib/plan";

function RecentPlansSkeleton() {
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
          {sessions.map((session) => (
            <li key={session.id}>
              <PlanSessionCard session={session} nowMs={nowMs} />
            </li>
          ))}
        </ul>
      )}
    </section>
  );
}
