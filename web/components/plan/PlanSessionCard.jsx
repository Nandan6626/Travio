"use client";

import { useEffect, useRef, useState } from "react";
import Link from "next/link";
import { MoreHorizontal, Trash } from "@/components/icons/Icons";
import DeletePlanDialog from "@/components/plan/DeletePlanDialog";
import PlanStatusBadge from "@/components/plan/PlanStatusBadge";
import RenamePlanDialog from "@/components/plan/RenamePlanDialog";
import Card from "@/components/ui/Card";
import { formatRelativeTime, planCardSubtitle } from "@/lib/plan";

export default function PlanSessionCard({ session, nowMs, onMutated }) {
  const [menuOpen, setMenuOpen] = useState(false);
  const [renameOpen, setRenameOpen] = useState(false);
  const [deleteOpen, setDeleteOpen] = useState(false);

  const menuRef = useRef(null);
  const menuButtonRef = useRef(null);

  useEffect(() => {
    if (!menuOpen) return;
    function handleOutside(event) {
      if (menuRef.current && !menuRef.current.contains(event.target)) {
        setMenuOpen(false);
      }
    }
    function handleEscape(event) {
      if (event.key === "Escape") {
        setMenuOpen(false);
        menuButtonRef.current?.focus();
      }
    }
    document.addEventListener("mousedown", handleOutside);
    document.addEventListener("keydown", handleEscape);
    return () => {
      document.removeEventListener("mousedown", handleOutside);
      document.removeEventListener("keydown", handleEscape);
    };
  }, [menuOpen]);

  const subtitle = planCardSubtitle(session);
  const rel =
    nowMs !== null
      ? formatRelativeTime(session.updated_at || session.created_at, nowMs)
      : "";

  return (
    <>
      <Card className="flex flex-wrap items-center justify-between gap-3 border-border bg-surface p-4 transition-colors hover:border-text-muted/60">
        <div className="min-w-0 flex-1 space-y-1">
          <div className="flex flex-wrap items-center gap-2">
            <Link
              href={`/plan/${session.id}`}
              className="truncate font-heading text-base font-bold text-text underline-offset-4 hover:underline"
            >
              {session.title}
            </Link>
            <PlanStatusBadge status={session.status} className="shrink-0" />
          </div>

          <div className="flex flex-wrap items-center gap-x-2 gap-y-1 text-xs text-text-muted">
            {subtitle && <span>{subtitle}</span>}
            {subtitle && rel && <span aria-hidden="true">·</span>}
            {rel && <span>Updated {rel}</span>}
            {session.applied_trip_id && (
              <>
                <span aria-hidden="true">·</span>
                <Link
                  href={`/trips/${session.applied_trip_id}`}
                  className="font-semibold text-[var(--success-text)] underline-offset-4 hover:underline"
                >
                  Saved to {session.applied_trip_title || "trip"}
                </Link>
              </>
            )}
          </div>
        </div>

        <div ref={menuRef} className="relative shrink-0">
          <button
            ref={menuButtonRef}
            type="button"
            aria-label={`Actions for ${session.title}`}
            aria-haspopup="menu"
            aria-expanded={menuOpen}
            onClick={() => setMenuOpen((prev) => !prev)}
            className="inline-flex h-10 w-10 cursor-pointer items-center justify-center rounded-card border border-border bg-bg text-text transition-colors hover:border-text-muted"
          >
            <MoreHorizontal className="h-4 w-4" />
          </button>

          {menuOpen && (
            <div
              role="menu"
              aria-label="Plan chat actions"
              className="absolute right-0 z-30 mt-1.5 w-40 rounded-card border border-border bg-surface p-1 shadow-lg"
            >
              <button
                type="button"
                role="menuitem"
                onClick={() => {
                  setMenuOpen(false);
                  setRenameOpen(true);
                }}
                className="flex min-h-[38px] w-full cursor-pointer items-center rounded-card px-3 py-1.5 text-left text-sm font-medium text-text transition-colors hover:bg-bg"
              >
                Rename
              </button>
              <button
                type="button"
                role="menuitem"
                onClick={() => {
                  setMenuOpen(false);
                  setDeleteOpen(true);
                }}
                className="flex min-h-[38px] w-full cursor-pointer items-center gap-2 rounded-card px-3 py-1.5 text-left text-sm font-medium text-[var(--danger-text)] transition-colors hover:bg-danger/10"
              >
                <Trash className="h-4 w-4" />
                <span>Delete</span>
              </button>
            </div>
          )}
        </div>
      </Card>

      <RenamePlanDialog
        open={renameOpen}
        session={session}
        onRenamed={onMutated}
        onClose={() => setRenameOpen(false)}
        returnFocusRef={menuButtonRef}
      />

      <DeletePlanDialog
        open={deleteOpen}
        sessionId={session.id}
        redirectTo={null}
        onDeleted={onMutated}
        onClose={() => setDeleteOpen(false)}
        returnFocusRef={menuButtonRef}
      />
    </>
  );
}
