"use client";

import { useEffect, useRef } from "react";
import { usePathname } from "next/navigation";
import { isActive } from "@/lib/nav";

export default function ActiveMarker({ href, variant = "sidebar" }) {
  const pathname = usePathname();
  const ref = useRef(null);
  const active = isActive(pathname, href);

  useEffect(() => {
    const link = ref.current?.closest("a");
    if (!link) return;

    if (active) {
      link.setAttribute("aria-current", "page");
    } else {
      link.removeAttribute("aria-current");
    }

    return () => {
      link.removeAttribute("aria-current");
    };
  }, [active]);

  if (!active) {
    return <span ref={ref} aria-hidden="true" className="hidden" />;
  }

  return (
    <span
      ref={ref}
      data-active="true"
      aria-hidden="true"
      className={
        variant === "bottom"
          ? "absolute top-0 left-3 right-3 h-[3px] rounded-full bg-accent"
          : "absolute left-0 top-1.5 bottom-1.5 w-[3px] rounded-full bg-accent"
      }
    />
  );
}
