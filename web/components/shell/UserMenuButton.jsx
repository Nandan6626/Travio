"use client";

import { useEffect, useId, useRef, useState } from "react";
import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import { ChevronDown, LogOut, User } from "@/components/icons/Icons";
import { useToast } from "@/components/feedback/ToastProvider";
import { getInitials } from "@/lib/nav";
import { signOutAndRedirect } from "@/lib/auth/signOut";

export default function UserMenuButton({ name, email }) {
  const pathname = usePathname();
  const router = useRouter();
  const menuId = useId();
  const { showToast } = useToast();

  const [openedOnPath, setOpenedOnPath] = useState(null);
  const [signingOut, setSigningOut] = useState(false);

  const containerRef = useRef(null);
  const triggerRef = useRef(null);
  const menuRef = useRef(null);

  const isOpen = openedOnPath === pathname;
  const initials = getInitials(name, email);
  const displayName = (name || "").trim() || email || "Account";

  useEffect(() => {
    if (!isOpen) return;

    const frame = requestAnimationFrame(() => {
      const firstItem = menuRef.current?.querySelector('[role="menuitem"]');
      firstItem?.focus();
    });

    function handleMouseDown(event) {
      if (
        containerRef.current &&
        !containerRef.current.contains(event.target)
      ) {
        setOpenedOnPath(null);
      }
    }

    function handleKeyDown(event) {
      if (event.key === "Escape") {
        event.preventDefault();
        setOpenedOnPath(null);
        triggerRef.current?.focus();
        return;
      }
      if (event.key === "Tab") {
        setOpenedOnPath(null);
        return;
      }
      if (event.key === "ArrowDown" || event.key === "ArrowUp") {
        const items = Array.from(
          menuRef.current?.querySelectorAll('[role="menuitem"]') || []
        );
        if (items.length === 0) return;
        event.preventDefault();
        const currentIndex = items.indexOf(document.activeElement);
        const delta = event.key === "ArrowDown" ? 1 : -1;
        const nextIndex =
          currentIndex === -1
            ? 0
            : (currentIndex + delta + items.length) % items.length;
        items[nextIndex]?.focus();
      }
    }

    document.addEventListener("mousedown", handleMouseDown);
    document.addEventListener("keydown", handleKeyDown);
    return () => {
      cancelAnimationFrame(frame);
      document.removeEventListener("mousedown", handleMouseDown);
      document.removeEventListener("keydown", handleKeyDown);
    };
  }, [isOpen]);

  function toggleMenu() {
    setOpenedOnPath((prev) => (prev === pathname ? null : pathname));
  }

  async function handleSignOut() {
    setSigningOut(true);
    const { error } = await signOutAndRedirect(router);
    if (error) {
      setSigningOut(false);
      showToast({
        type: "error",
        message: "Couldn't sign out. Please try again.",
      });
    } else {
      setOpenedOnPath(null);
    }
  }

  return (
    <div ref={containerRef} className="relative">
      <button
        ref={triggerRef}
        type="button"
        onClick={toggleMenu}
        aria-haspopup="menu"
        aria-expanded={isOpen}
        aria-controls={menuId}
        aria-label="User menu"
        className="flex min-h-[44px] cursor-pointer items-center gap-1.5 rounded-pill px-1 py-1 transition-colors hover:bg-border/30"
      >
        <span className="flex h-9 w-9 items-center justify-center rounded-full bg-primary font-heading text-sm font-bold text-primary-text">
          {initials}
        </span>
        <ChevronDown className="hidden h-4 w-4 text-text-muted md:block" />
      </button>

      {isOpen && (
        <div
          ref={menuRef}
          id={menuId}
          role="menu"
          aria-label="Account options"
          className="absolute right-0 z-50 mt-2 min-w-[240px] rounded-card border border-border bg-surface p-1.5 shadow-lg"
        >
          <div className="px-3 py-2">
            <p className="truncate font-heading text-sm font-bold text-text">
              {displayName}
            </p>
            {email && (
              <p className="truncate text-xs text-text-muted">{email}</p>
            )}
          </div>

          <div className="my-1 border-t border-border" />

          <Link
            href="/profile"
            role="menuitem"
            onClick={() => setOpenedOnPath(null)}
            className="flex min-h-[44px] w-full items-center gap-2.5 rounded-card px-3 py-2 font-heading text-sm font-medium text-text transition-colors hover:bg-bg"
          >
            <User className="h-4 w-4 text-text-muted" />
            <span>Profile</span>
          </Link>

          <button
            type="button"
            role="menuitem"
            disabled={signingOut}
            onClick={handleSignOut}
            className="flex min-h-[44px] w-full cursor-pointer items-center gap-2.5 rounded-card px-3 py-2 text-left font-heading text-sm font-medium text-[var(--danger-text)] transition-colors hover:bg-bg disabled:opacity-50"
          >
            <LogOut className="h-4 w-4" />
            <span>{signingOut ? "Signing out..." : "Sign out"}</span>
          </button>
        </div>
      )}
    </div>
  );
}
