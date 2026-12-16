import Link from "next/link";
import Logo from "@/components/ui/Logo";

export default function SiteFooter() {
  return (
    <footer className="border-t border-border bg-surface py-10">
      <div className="mx-auto flex max-w-6xl flex-col gap-6 px-4 md:flex-row md:items-center md:justify-between md:px-8">
        <div className="space-y-2">
          <Logo size="sm" />
          <p className="text-sm text-text-muted">
            Travio is an AI travel planner built as a final-year engineering
            project.
          </p>
        </div>

        <div className="flex flex-col gap-3 md:items-end">
          <nav aria-label="Footer navigation" className="flex flex-wrap gap-4 text-sm">
            <a
              href="#how-it-works"
              className="font-medium text-text-muted hover:text-text"
            >
              How it works
            </a>
            <Link
              href="/login"
              className="font-medium text-text-muted hover:text-text"
            >
              Log in
            </Link>
            <Link
              href="/signup"
              className="font-medium text-text-muted hover:text-text"
            >
              Sign up
            </Link>
            <Link
              href="/styleguide"
              className="font-medium text-text-muted hover:text-text"
            >
              Style guide
            </Link>
          </nav>
          <p className="text-xs text-text-muted">© 2026 Travio</p>
        </div>
      </div>
    </footer>
  );
}
