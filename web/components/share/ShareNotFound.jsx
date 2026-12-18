import Link from "next/link";
import ThemeToggle from "@/components/ThemeToggle";
import Card from "@/components/ui/Card";
import Logo from "@/components/ui/Logo";

export default function ShareNotFound({
  title = "This shared trip isn't available",
  message = "The owner may have turned off sharing, generated a new link, or the link might be incorrect.",
  actionLabel = "Plan your own trip with Travio",
  actionHref = "/plan",
}) {
  return (
    <div className="flex min-h-screen flex-col bg-bg text-text">
      <header className="h-16 border-b border-border bg-bg/95">
        <div className="mx-auto flex h-full max-w-5xl items-center justify-between px-4 md:px-6">
          <Link
            href="/"
            aria-label="Travio home"
            className="inline-flex min-h-[44px] items-center"
          >
            <Logo size="md" />
          </Link>
          <ThemeToggle />
        </div>
      </header>

      <main className="mx-auto flex w-full max-w-lg flex-1 items-center justify-center px-4 py-16">
        <Card className="w-full space-y-4 border-border bg-surface p-6 text-center md:p-8">
          <h1 className="font-heading text-xl font-extrabold tracking-tight text-text md:text-2xl">
            {title}
          </h1>
          <p className="text-sm leading-relaxed text-text-muted">{message}</p>
          <div className="flex flex-wrap items-center justify-center gap-3 pt-2">
            <Link
              href={actionHref}
              className="inline-flex min-h-[44px] items-center justify-center rounded-pill bg-primary px-5 font-heading text-sm font-semibold text-primary-text transition-colors hover:bg-primary/90 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent"
            >
              {actionLabel}
            </Link>
            <Link
              href="/"
              className="inline-flex min-h-[44px] items-center justify-center rounded-pill border border-border bg-bg px-5 font-heading text-sm font-semibold text-text transition-colors hover:bg-surface-alt focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent"
            >
              Back home
            </Link>
          </div>
        </Card>
      </main>
    </div>
  );
}
