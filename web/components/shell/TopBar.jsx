import { Suspense } from "react";
import Link from "next/link";
import ThemeToggle from "@/components/ThemeToggle";
import { Sparkle } from "@/components/icons/Icons";
import AvatarSkeleton from "@/components/shell/AvatarSkeleton";
import UserMenu from "@/components/shell/UserMenu";
import Button from "@/components/ui/Button";
import Logo from "@/components/ui/Logo";

export default function TopBar() {
  return (
    <header
      data-print="hide"
      className="sticky top-0 z-30 flex h-16 items-center justify-between gap-3 border-b border-border bg-bg/90 px-4 backdrop-blur md:px-8"
    >
      <Link
        href="/dashboard"
        aria-label="Travio Home"
        className="inline-flex items-center md:hidden"
      >
        <Logo size="sm" />
      </Link>

      <div className="ml-auto flex items-center gap-3">
        <Button
          href="/plan"
          variant="primary"
          size="md"
          className="hidden md:inline-flex [&>span]:inline-flex [&>span]:items-center [&>span]:gap-2"
        >
          <Sparkle className="h-4 w-4" />
          <span>New plan</span>
        </Button>

        <ThemeToggle className="hidden md:inline-flex" />

        <Suspense fallback={<AvatarSkeleton />}>
          <UserMenu />
        </Suspense>
      </div>
    </header>
  );
}
