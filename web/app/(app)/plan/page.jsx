import { Suspense } from "react";
import ComingSoon from "@/components/shell/ComingSoon";
import Card from "@/components/ui/Card";
import { MAX_PROMPT_LENGTH } from "@/lib/landing";

export const metadata = {
  title: "New plan",
};

async function TripIdeaBanner({ searchParams }) {
  const resolved = await searchParams;
  const rawQuery = typeof resolved?.q === "string" ? resolved.q.trim() : "";
  const idea = rawQuery.slice(0, MAX_PROMPT_LENGTH).trim();

  if (!idea) {
    return null;
  }

  return (
    <Card className="max-w-xl space-y-2 border-accent/50">
      <p className="font-heading text-sm font-bold text-text">Your trip idea</p>
      <p className="text-base text-text">{idea}</p>
      <p className="text-sm text-text-muted">
        The planner arrives in W9. We&apos;ll use this text to start your plan.
      </p>
    </Card>
  );
}

export default function PlanPage({ searchParams }) {
  return (
    <div className="space-y-6">
      <Suspense fallback={null}>
        <TripIdeaBanner searchParams={searchParams} />
      </Suspense>

      <ComingSoon
        icon="sparkle"
        title="Plan a trip by chatting"
        description="Tell Travio where you want to go—like Mysuru, Goa, or Jaipur—and the AI agents will build a day-by-day plan with a map."
        badge="Coming in W9"
      />
    </div>
  );
}
