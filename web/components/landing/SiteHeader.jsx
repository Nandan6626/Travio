import Link from "next/link";
import ThemeToggle from "@/components/ThemeToggle";
import Button from "@/components/ui/Button";
import Logo from "@/components/ui/Logo";

export default function SiteHeader() {
  return (
    <header className="sticky top-0 z-30 h-16 border-b border-border bg-bg/90 backdrop-blur">
      <div className="mx-auto flex h-full max-w-6xl items-center justify-between gap-3 px-4 md:px-8">
        <Link
          href="/"
          aria-label="Travio home"
          className="inline-flex min-h-[44px] items-center"
        >
          <Logo size="md" />
        </Link>

        <nav aria-label="Public navigation" className="flex items-center gap-2 md:gap-3">
          <a
            href="#how-it-works"
            className="hidden min-h-[44px] items-center rounded-card px-2.5 font-heading text-sm font-medium text-text-muted transition-colors hover:text-text md:inline-flex"
          >
            How it works
          </a>

          <ThemeToggle className="hidden md:inline-flex" />

          <Button
            href="/login"
            variant="ghost"
            size="sm"
            className="min-h-[44px] md:hidden"
          >
            Log in
          </Button>
          <Button
            href="/signup"
            variant="primary"
            size="sm"
            className="min-h-[44px] md:hidden"
          >
            Get started
          </Button>

          <Button
            href="/login"
            variant="ghost"
            size="md"
            className="hidden md:inline-flex"
          >
            Log in
          </Button>
          <Button
            href="/signup"
            variant="primary"
            size="md"
            className="hidden md:inline-flex"
          >
            Get started
          </Button>
        </nav>
      </div>
    </header>
  );
}
