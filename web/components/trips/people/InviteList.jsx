"use client";

import { useEffect, useRef, useState } from "react";
import Badge from "@/components/ui/Badge";
import Button from "@/components/ui/Button";
import Card from "@/components/ui/Card";
import { expiryLabel, inviteStatus } from "@/lib/invite";
import { roleLabel } from "@/lib/permissions";

const STATUS_META = {
  active: { label: "Active", tone: "verified" },
  expired: { label: "Expired", tone: "neutral" },
  revoked: { label: "Turned off", tone: "warning" },
  used_up: { label: "Full", tone: "neutral" },
};

function ConfirmRevokeDialog({ busy, onConfirm, onClose }) {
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
      aria-labelledby="revoke-invite-title"
      className="m-auto w-full max-w-sm rounded-card border border-border bg-surface p-0 text-text shadow-lg backdrop:bg-black/45"
    >
      <div className="space-y-4 p-5">
        <h3
          id="revoke-invite-title"
          className="font-heading text-base font-extrabold text-text"
        >
          Turn off this invite link?
        </h3>
        <p className="text-sm text-text-muted">
          Nobody else will be able to join using this link. Existing members
          stay in the trip.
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
            Revoke link
          </Button>
        </div>
      </div>
    </dialog>
  );
}

export default function InviteList({
  invites = [],
  nowMs = null,
  revokingId = "",
  onRevoke,
}) {
  const [confirmId, setConfirmId] = useState("");

  if (invites.length === 0) {
    return (
      <Card className="border-border bg-surface p-5 text-sm text-text-muted">
        No invite links yet.
      </Card>
    );
  }

  return (
    <div className="space-y-2.5">
      {invites.map((inv) => {
        const statusKey =
          nowMs !== null ? inviteStatus(inv, nowMs) : inv.status || "active";
        const meta = STATUS_META[statusKey] || STATUS_META.active;
        const expText =
          nowMs !== null ? expiryLabel(inv.expires_at, nowMs) : "";

        return (
          <div
            key={inv.id}
            className="flex flex-wrap items-center justify-between gap-3 rounded-card border border-border bg-surface px-4 py-3"
          >
            <div className="space-y-1">
              <div className="flex flex-wrap items-center gap-2">
                <span className="font-heading text-sm font-bold text-text">
                  {roleLabel(inv.role)}
                </span>
                <Badge tone={meta.tone}>{meta.label}</Badge>
              </div>
              <p className="text-xs text-text-muted">
                Used {inv.use_count} of {inv.max_uses}
                {expText ? ` · ${expText}` : ""}
              </p>
            </div>

            {statusKey === "active" && (
              <Button
                type="button"
                variant="ghost"
                size="sm"
                disabled={revokingId === inv.id}
                onClick={() => setConfirmId(inv.id)}
                className="min-h-[38px] text-xs text-[var(--danger-text)] hover:bg-danger/10"
              >
                Revoke
              </Button>
            )}
          </div>
        );
      })}

      {confirmId && (
        <ConfirmRevokeDialog
          busy={revokingId === confirmId}
          onClose={() => setConfirmId("")}
          onConfirm={async () => {
            await onRevoke?.(confirmId);
            setConfirmId("");
          }}
        />
      )}
    </div>
  );
}
