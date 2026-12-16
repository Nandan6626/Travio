import { Suspense } from "react";
import NewPlanForm from "@/components/plan/NewPlanForm";
import RecentPlans from "@/components/plan/RecentPlans";
import { MAX_PROMPT_LENGTH } from "@/lib/landing";

export const metadata = {
  title: "Plan a trip",
};

function NewPlanFormSkeleton() {
  return (
    <div
      aria-busy="true"
      className="h-[196px] w-full max-w-3xl rounded-card border border-border bg-surface motion-safe:animate-pulse"
    />
  );
}

async function PlanFormWithQuery({ searchParams }) {
  const resolved = await searchParams;
  const rawQuery = typeof resolved?.q === "string" ? resolved.q.trim() : "";
  const initialText = rawQuery.slice(0, MAX_PROMPT_LENGTH).trim();

  return <NewPlanForm key={initialText} initialText={initialText} />;
}

export default function PlanPage({ searchParams }) {
  return (
    <div className="space-y-10">
      <header className="max-w-3xl space-y-2">
        <h1 className="font-heading text-3xl font-extrabold tracking-tight text-text">
          Where do you want to go?
        </h1>
        <p className="text-base text-text-muted">
          Describe your trip like a message. Travio&apos;s AI agents will plan
          the days, places, weather and budget.
        </p>
      </header>

      <Suspense fallback={<NewPlanFormSkeleton />}>
        <PlanFormWithQuery searchParams={searchParams} />
      </Suspense>

      <RecentPlans />
    </div>
  );
}
