"use client";

import useSWR from "swr";
import PlanStatusBadge from "@/components/plan/PlanStatusBadge";
import Button from "@/components/ui/Button";
import Card from "@/components/ui/Card";
import { planCardSubtitle } from "@/lib/plan";

export default function ContinuePlanningCard() {
  const { data, error, isLoading } = useSWR("/plan/sessions?limit=5");

  if (isLoading && !data) {
    return (
      <div
        aria-busy="true"
        className="h-24 rounded-card border border-border bg-surface motion-safe:animate-pulse"
      />
    );
  }

  if (error && !data) {
    return (
      <p className="text-xs text-text-muted">
        Couldn&apos;t load recent planning chats right now.
      </p>
    );
  }

  const sessions = Array.isArray(data?.sessions) ? data.sessions : [];
  const candidate = sessions.find(
    (s) => s && !s.applied_trip_id && s.status !== "FAILED"
  );

  if (!candidate) {
    return null;
  }

  const subtitle = planCardSubtitle(candidate);

  return (
    <Card className="flex flex-wrap items-center justify-between gap-4 border-border bg-surface p-5">
      <div className="min-w-0 flex-1 space-y-1">
        <div className="flex flex-wrap items-center gap-2">
          <p className="font-heading text-xs font-bold uppercase tracking-wide text-text-muted">
            Continue planning
          </p>
          <PlanStatusBadge status={candidate.status} />
        </div>
        <h2 className="truncate font-heading text-base font-bold text-text">
          {candidate.title}
        </h2>
        {subtitle && <p className="text-sm text-text-muted">{subtitle}</p>}
      </div>

      <Button href={`/plan/${candidate.id}`} variant="secondary" size="md">
        Continue
      </Button>
    </Card>
  );
}
