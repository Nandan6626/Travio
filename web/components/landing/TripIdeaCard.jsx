import Link from "next/link";
import DestinationArt from "@/components/landing/DestinationArt";
import Badge from "@/components/ui/Badge";
import Card from "@/components/ui/Card";
import { buildPlanUrl } from "@/lib/landing";

export default function TripIdeaCard({ idea }) {
  return (
    <Link
      href={buildPlanUrl(idea.prompt)}
      className="group block rounded-card transition-transform motion-safe:hover:-translate-y-0.5"
    >
      <Card className="h-full overflow-hidden p-0 transition-colors group-hover:border-text-muted sm:p-0">
        <div className="aspect-[16/10] w-full overflow-hidden border-b border-border bg-bg">
          <DestinationArt type={idea.art} />
        </div>

        <div className="space-y-2.5 p-5">
          <div className="flex items-start justify-between gap-2">
            <h3 className="text-lg font-bold tracking-tight text-text">
              {idea.title}
            </h3>
            <Badge tone="info" className="shrink-0">
              {idea.tag}
            </Badge>
          </div>

          <p className="font-heading text-xs font-medium text-text-muted">
            {idea.days} days · {idea.place}
          </p>

          <p className="text-sm text-text-muted">{idea.blurb}</p>
        </div>
      </Card>
    </Link>
  );
}
