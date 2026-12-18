"use client";

import { useEffect, useRef, useState } from "react";
import Badge from "@/components/ui/Badge";
import Button from "@/components/ui/Button";
import { canManage, roleLabel } from "@/lib/permissions";

function initialsOf(name) {
  if (typeof name !== "string" || !name.trim()) return "T";
  const parts = name.trim().split(/\s+/);
  if (parts.length === 1) return parts[0].slice(0, 2).toUpperCase();
  return `${parts[0][0]}${parts[parts.length - 1][0]}`.toUpperCase();
}

function ConfirmRemoveDialog({ member, busy, onConfirm, onClose }) {
  const dialogRef = useRef(null);
  useEffect(() => {
    const el = dialogRef.current;
    if (el && !el.open && typeof el.showModal === "function") {
      el.showModal();
    }
  }, []);

  return (
    <dialog
      ref={dialogRef}
      onCancel={(e) => {
        e.preventDefault();
        onClose?.();
      }}
      onClick={(e) => {
        if (e.target === dialogRef.current) onClose?.();
      }}
      aria-labelledby="remove-member-title"
      className="m-auto w-full max-w-sm rounded-card border border-border bg-surface p-0 text-text shadow-lg backdrop:bg-black/45"
    >
      <div className="space-y-4 p-5">
        <h3
          id="remove-member-title"
          className="font-heading text-base font-extrabold text-text"
        >
          Remove {member.display_name}?
        </h3>
        <p className="text-sm text-text-muted">
          Remove {member.display_name} from this trip? They will lose access
          straight away.
        </p>
        <div className="flex justify-end gap-2">
          <Button
            type="button"
            variant="secondary"
            size="sm"
            disabled={busy}
            onClick={onClose}
          >
            Cancel
          </Button>
          <Button
            type="button"
            variant="danger"
            size="sm"
            loading={busy}
            onClick={onConfirm}
          >
            Remove
          </Button>
        </div>
      </div>
    </dialog>
  );
}

export default function MemberRow({
  member,
  myRole,
  busy = false,
  onChangeRole,
  onRemove,
  onRequestLeave,
}) {
  const [confirmOpen, setConfirmOpen] = useState(false);
  const isOwnerViewer = canManage(myRole);
  const canEditThisMember = isOwnerViewer && member.role !== "OWNER";
  const showLeave = !isOwnerViewer && member.is_you && member.role !== "OWNER";

  const roleTone =
    member.role === "OWNER"
      ? "verified"
      : member.role === "EDITOR"
        ? "info"
        : "neutral";

  return (
    <div className="flex flex-wrap items-center justify-between gap-3 rounded-card border border-border bg-surface px-4 py-3">
      <div className="flex min-w-0 items-center gap-3">
        {member.avatar_url ? (
          // eslint-disable-next-line @next/next/no-img-element
          <img
            src={member.avatar_url}
            alt=""
            className="h-10 w-10 shrink-0 rounded-full object-cover"
          />
        ) : (
          <span
            aria-hidden="true"
            className="flex h-10 w-10 shrink-0 items-center justify-center rounded-full bg-primary/15 font-heading text-xs font-bold text-primary"
          >
            {initialsOf(member.display_name)}
          </span>
        )}

        <div className="min-w-0">
          <p className="truncate font-heading text-sm font-bold text-text">
            {member.display_name}
            {member.is_you && (
              <span className="ml-1.5 font-normal text-text-muted">(you)</span>
            )}
          </p>
          <div className="mt-0.5">
            <Badge tone={roleTone}>{roleLabel(member.role)}</Badge>
          </div>
        </div>
      </div>

      <div className="flex shrink-0 flex-wrap items-center gap-2">
        {canEditThisMember && (
          <>
            <select
              aria-label={`Change role for ${member.display_name}`}
              disabled={busy}
              value={member.role}
              onChange={(e) => onChangeRole?.(member.user_id, e.target.value)}
              className="min-h-[38px] rounded-card border border-border bg-bg px-2.5 py-1.5 text-xs font-medium text-text focus:border-accent focus:outline-none disabled:opacity-60"
            >
              <option value="EDITOR">Can edit</option>
              <option value="VIEWER">View only</option>
            </select>

            <Button
              type="button"
              variant="ghost"
              size="sm"
              disabled={busy}
              onClick={() => setConfirmOpen(true)}
              className="min-h-[38px] px-2.5 text-xs text-[var(--danger-text)] hover:bg-danger/10"
            >
              Remove
            </Button>
          </>
        )}

        {showLeave && (
          <Button
            type="button"
            variant="secondary"
            size="sm"
            disabled={busy}
            onClick={() => onRequestLeave?.(member)}
            className="min-h-[38px] text-xs text-[var(--danger-text)]"
          >
            Leave trip
          </Button>
        )}
      </div>

      {confirmOpen && (
        <ConfirmRemoveDialog
          member={member}
          busy={busy}
          onClose={() => setConfirmOpen(false)}
          onConfirm={async () => {
            await onRemove?.(member.user_id);
            setConfirmOpen(false);
          }}
        />
      )}
    </div>
  );
}
