import Link from "next/link";
import Logo from "@/components/ui/Logo";
import NavLink from "@/components/shell/NavLink";
import { NAV_ITEMS } from "@/lib/nav";

export default function Sidebar() {
  return (
    <aside
      data-print="hide"
      aria-label="Primary navigation"
      className="hidden md:flex md:w-[72px] lg:w-[240px] md:sticky md:top-0 md:h-screen shrink-0 flex-col border-r border-border bg-surface"
    >
      <div className="flex h-16 items-center justify-center border-b border-border px-2 lg:justify-start lg:px-5">
        <Link href="/dashboard" aria-label="Travio Home">
          <Logo size="sm" className="lg:hidden" />
          <Logo size="md" className="hidden lg:inline-flex" />
        </Link>
      </div>

      <nav className="flex-1 overflow-y-auto p-2 lg:p-3">
        <ul className="flex flex-col gap-1 lg:hidden">
          {NAV_ITEMS.map((item) => (
            <li key={item.href}>
              <NavLink item={item} variant="rail" />
            </li>
          ))}
        </ul>

        <ul className="hidden lg:flex lg:flex-col lg:gap-1">
          {NAV_ITEMS.map((item) => (
            <li key={item.href}>
              <NavLink item={item} variant="sidebar" />
            </li>
          ))}
        </ul>
      </nav>
    </aside>
  );
}
