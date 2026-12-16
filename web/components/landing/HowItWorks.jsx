import Card from "@/components/ui/Card";
import { STEPS } from "@/lib/landing";

export default function HowItWorks() {
  return (
    <section
      id="how-it-works"
      className="border-y border-border/70 bg-surface/50 py-14 md:py-16"
    >
      <div className="mx-auto max-w-6xl space-y-6 px-4 md:px-8">
        <div className="space-y-1.5">
          <h2 className="text-2xl font-extrabold tracking-tight text-text md:text-3xl">
            How it works
          </h2>
          <p className="text-base text-text-muted">
            From a single sentence to a structured day-by-day plan.
          </p>
        </div>

        <div className="grid grid-cols-1 gap-5 md:grid-cols-3">
          {STEPS.map((step) => (
            <Card key={step.number} className="space-y-3">
              <p className="font-heading text-3xl font-extrabold text-accent">
                {step.number}
              </p>
              <h3 className="text-lg font-bold text-text">{step.title}</h3>
              <p className="text-sm text-text-muted">{step.description}</p>
            </Card>
          ))}
        </div>
      </div>
    </section>
  );
}
