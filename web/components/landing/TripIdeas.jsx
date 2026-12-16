import TripIdeaCard from "@/components/landing/TripIdeaCard";
import { TRIP_IDEAS } from "@/lib/landing";

export default function TripIdeas() {
  return (
    <section className="mx-auto max-w-6xl space-y-6 px-4 py-14 md:px-8 md:py-16">
      <div className="space-y-1.5">
        <h2 className="text-2xl font-extrabold tracking-tight text-text md:text-3xl">
          Trip ideas to get you started
        </h2>
        <p className="text-base text-text-muted">
          Pick a starting prompt and customize every stop to match your pace.
        </p>
      </div>

      <div className="grid grid-cols-1 gap-5 md:grid-cols-2 lg:grid-cols-3">
        {TRIP_IDEAS.map((idea) => (
          <TripIdeaCard key={idea.slug} idea={idea} />
        ))}
      </div>
    </section>
  );
}
