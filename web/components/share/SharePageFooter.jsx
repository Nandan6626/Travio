import Link from "next/link";
import { Sparkle } from "@/components/icons/Icons";
import Card from "@/components/ui/Card";

export default function SharePageFooter({ planHref = "/plan" }) {
  return (
    <Card
      data-print="hide"
      className="border-primary/20 bg-primary/5 p-5"
    >
      <div className="flex flex-col items-start justify-between gap-4 sm:flex-row sm:items-center">
        <div className="space-y-1">
          <p className="inline-flex items-center gap-1.5 font-heading text-sm font-bold text-text">
            <Sparkle className="h-4 w-4 text-primary" />
            <span>Inspired by this itinerary?</span>
          </p>
          <p className="text-xs text-text-muted">
            Tailor dates, pace, stops, and road routes in minutes with Travio.
          </p>
        </div>

        <Link
          href={planHref}
          className="inline-flex min-h-[44px] shrink-0 items-center justify-center rounded-pill bg-primary px-5 font-heading text-sm font-semibold text-primary-text shadow-xs transition-colors hover:bg-primary/90 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent"
        >
          Plan your own trip with Travio
        </Link>
      </div>
    </Card>
  );
}
