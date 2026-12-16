import { Suspense } from "react";
import Link from "next/link";
import { Icon } from "@/components/icons/Icons";
import ActiveMarker from "@/components/shell/ActiveMarker";
import { cn } from "@/lib/cn";

const VARIANT_CLASSES = {
  sidebar: "min-h-[44px] w-full gap-3 px-3.5 py-2.5 text-sm font-heading",
  rail: "min-h-[44px] w-full justify-center px-2 py-2.5",
  bottom:
    "min-h-[48px] flex-col justify-center gap-1 px-1 py-1.5 text-center font-heading",
};

export default function NavLink({ item, variant = "sidebar" }) {
  return (
    <Link
      href={item.href}
      title={variant === "rail" ? item.label : undefined}
      className={cn(
        "relative flex items-center rounded-card text-text-muted transition-colors",
        "hover:bg-bg hover:text-text",
        "has-data-active:bg-bg has-data-active:text-text has-data-active:font-semibold",
        VARIANT_CLASSES[variant] || VARIANT_CLASSES.sidebar
      )}
    >
      <Suspense fallback={null}>
        <ActiveMarker href={item.href} variant={variant} />
      </Suspense>
      <Icon name={item.icon} className="h-5 w-5" />
      {variant === "rail" ? (
        <span className="sr-only">{item.label}</span>
      ) : variant === "bottom" ? (
        <span className="text-[11px] leading-tight">
          {item.shortLabel || item.label}
        </span>
      ) : (
        <span>{item.label}</span>
      )}
    </Link>
  );
}
