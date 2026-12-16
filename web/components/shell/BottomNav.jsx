import NavLink from "@/components/shell/NavLink";
import { NAV_ITEMS } from "@/lib/nav";

const MOBILE_ITEMS = NAV_ITEMS.filter((item) => item.mobile);

export default function BottomNav() {
  return (
    <nav
      data-print="hide"
      aria-label="Mobile navigation"
      className="fixed inset-x-0 bottom-0 z-40 border-t border-border bg-surface pb-[env(safe-area-inset-bottom)] md:hidden"
    >
      <ul className="grid grid-cols-5 px-1">
        {MOBILE_ITEMS.map((item) => (
          <li key={item.href}>
            <NavLink item={item} variant="bottom" />
          </li>
        ))}
      </ul>
    </nav>
  );
}
