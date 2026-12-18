import Link from "next/link";
import ThemeToggle from "@/components/ThemeToggle";
import Badge from "@/components/ui/Badge";
import Logo from "@/components/ui/Logo";

export default function SharedTripHeader({ planHref = "/plan" }) {
  return (
    <header
      data-print="hide"
      className="sticky top-0 z-30 h-16 border-b border-border bg-bg/95 backdrop-blur"
    >
      <div className="mx-auto flex h-full max-w-7xl items-center justify-between gap-3 px-4 md:px-6">
        <div className="flex min-w-0 items-center gap-3">
          <Link
            href="/"
            aria-label="Travio home"
            className="inline-flex min-h-[44px] items-center"
          >
            <Logo size="md" />
          </Link>
          <Badge tone="info" className="hidden sm:inline-flex">
            Shared itinerary · Read-only
          </Badge>
        </div>

        <div className="flex items-center gap-2 md:gap-3">
          <ThemeToggle />
          <Link
            href={planHref}
            className="inline-flex min-h-[40px] items-center justify-center rounded-pill bg-primary px-4 font-heading text-xs font-semibold text-primary-text shadow-xs transition-colors hover:bg-primary/90 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent sm:text-sm"
          >
            Plan your own trip
          </Link>
        </div>
      </div>
    </header>
  );
}
