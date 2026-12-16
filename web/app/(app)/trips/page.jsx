import { Suspense } from "react";
import PlanSessionList from "@/components/plan/PlanSessionList";
import TripsHub from "@/components/trips/TripsHub";
import Button from "@/components/ui/Button";

export const metadata = {
  title: "Trips",
};

function TripsHubFallback() {
  return (
    <div aria-busy="true" className="space-y-4">
      <div className="h-12 rounded-card bg-surface motion-safe:animate-pulse" />
      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
        {[1, 2, 3].map((idx) => (
          <div
            key={idx}
            className="h-64 rounded-card border border-border bg-surface motion-safe:animate-pulse"
          />
        ))}
      </div>
    </div>
  );
}

function PlanningChatsFallback() {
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

export default function TripsPage() {
  return (
    <div className="space-y-10">
      <header className="flex flex-wrap items-center justify-between gap-4">
        <div className="space-y-1">
          <h1 className="font-heading text-3xl font-extrabold tracking-tight text-text">
            Your trips
          </h1>
          <p className="text-base text-text-muted">
            Upcoming journeys, past memories, and ideas in progress.
          </p>
        </div>

        <Button href="/plan" variant="primary" size="md">
          Plan a new trip
        </Button>
      </header>

      <Suspense fallback={<TripsHubFallback />}>
        <TripsHub />
      </Suspense>

      <section aria-labelledby="planning-chats-heading" className="space-y-4">
        <div className="space-y-1">
          <h2
            id="planning-chats-heading"
            className="font-heading text-2xl font-extrabold tracking-tight text-text"
          >
            Your planning chats
          </h2>
          <p className="text-sm text-text-muted">
            Continue editing an AI plan or save it into a trip.
          </p>
        </div>

        <Suspense fallback={<PlanningChatsFallback />}>
          <PlanSessionList />
        </Suspense>
      </section>
    </div>
  );
}
