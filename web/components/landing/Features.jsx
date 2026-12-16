import { Icon } from "@/components/icons/Icons";
import Badge from "@/components/ui/Badge";
import Card from "@/components/ui/Card";
import { FEATURES } from "@/lib/landing";

export default function Features() {
  return (
    <section className="mx-auto max-w-6xl space-y-6 px-4 py-14 md:px-8 md:py-16">
      <div className="space-y-1.5">
        <h2 className="text-2xl font-extrabold tracking-tight text-text md:text-3xl">
          Built for real trip planning
        </h2>
        <p className="text-base text-text-muted">
          Everything you need side by side without juggling ten browser tabs.
        </p>
      </div>

      <div className="grid grid-cols-1 gap-5 sm:grid-cols-2 lg:grid-cols-4">
        {FEATURES.map((feature) => (
          <Card key={feature.title} className="space-y-3">
            <div className="flex items-center justify-between gap-2">
              <span className="flex h-10 w-10 items-center justify-center rounded-card border border-border bg-bg text-text">
                <Icon name={feature.icon} className="h-5 w-5" />
              </span>
              {feature.comingSoon && (
                <Badge tone="estimated">Coming soon</Badge>
              )}
            </div>
            <h3 className="text-lg font-bold text-text">{feature.title}</h3>
            <p className="text-sm text-text-muted">{feature.description}</p>
          </Card>
        ))}
      </div>
    </section>
  );
}
