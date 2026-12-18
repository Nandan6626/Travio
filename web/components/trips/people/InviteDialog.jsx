"use client";

import { useEffect, useRef, useState } from "react";
import Button from "@/components/ui/Button";
import Input from "@/components/ui/Input";
import { createInvite } from "@/lib/api/invites";
import { inviteErrorMessage, inviteUrl } from "@/lib/invite";

function InviteDialogInner({ tripId, tripTitle, onCreated, onClose }) {
  const dialogRef = useRef(null);
  const linkInputRef = useRef(null);

  const [role, setRole] = useState("EDITOR");
  const [expiresInDays, setExpiresInDays] = useState("7");
  const [maxUses, setMaxUses] = useState("10");
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState("");
  const [createdInvite, setCreatedInvite] = useState(null);
  const [copyStatus, setCopyStatus] = useState("");
  const [origin] = useState(() =>
    typeof window !== "undefined" ? window.location.origin : ""
  );
  const canWebShare =
    typeof navigator !== "undefined" && typeof navigator.share === "function";

  useEffect(() => {
    const el = dialogRef.current;
    if (el && !el.open && typeof el.showModal === "function") {
      el.showModal();
    }
  }, []);

  async function handleCreate(e) {
    e.preventDefault();
    if (submitting) return;
    const parsedMax = Number(maxUses);
    if (!Number.isInteger(parsedMax) || parsedMax < 1 || parsedMax > 50) {
      setError("Max uses must be between 1 and 50.");
      return;
    }

    setSubmitting(true);
    setError("");
    try {
      const created = await createInvite(tripId, {
        role,
        expires_in_days: Number(expiresInDays),
        max_uses: parsedMax,
      });
      setCreatedInvite(created);
      onCreated?.();
    } catch (err) {
      setError(inviteErrorMessage(err));
    } finally {
      setSubmitting(false);
    }
  }

  const fullUrl = createdInvite
    ? inviteUrl(origin, createdInvite.url_path)
    : "";

  async function handleCopy() {
    if (!fullUrl) return;
    setCopyStatus("");
    try {
      if (navigator?.clipboard?.writeText) {
        await navigator.clipboard.writeText(fullUrl);
        setCopyStatus("Link copied!");
        return;
      }
      throw new Error("Clipboard unavailable");
    } catch {
      if (linkInputRef.current) {
        linkInputRef.current.focus();
        linkInputRef.current.select();
      }
      setCopyStatus("Press Ctrl+C to copy");
    }
  }

  async function handleShare() {
    if (!fullUrl || !canWebShare) return;
    try {
      await navigator.share({
        title: `Join "${tripTitle}" on Travio`,
        text: `You're invited to join "${tripTitle}" on Travio.`,
        url: fullUrl,
      });
    } catch {
      // User dismissed share sheet; ignore safely
    }
  }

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
      aria-labelledby="invite-dialog-title"
      className="m-auto w-full max-w-md rounded-card border border-border bg-surface p-0 text-text shadow-lg backdrop:bg-black/45"
    >
      <div className="space-y-4 p-5">
        <div className="flex items-start justify-between gap-3">
          <div>
            <h2
              id="invite-dialog-title"
              className="font-heading text-lg font-extrabold text-text"
            >
              {createdInvite ? "Invite link ready" : "Invite people"}
            </h2>
            <p className="mt-0.5 text-xs text-text-muted">{tripTitle}</p>
          </div>
          <button
            type="button"
            onClick={onClose}
            className="rounded-card px-2 py-1 text-xs font-medium text-text-muted hover:bg-border/30"
          >
            Close
          </button>
        </div>

        {error && (
          <div
            role="alert"
            className="rounded-card border border-danger/40 bg-danger/10 px-3 py-2 text-xs text-[var(--danger-text)]"
          >
            {error}
          </div>
        )}

        {!createdInvite ? (
          <form onSubmit={handleCreate} className="space-y-4">
            <fieldset className="space-y-2">
              <legend className="font-heading text-xs font-semibold text-text">
                Permission for anyone joining with this link
              </legend>
              <div className="grid grid-cols-1 gap-2 sm:grid-cols-2">
                <label
                  className={`flex min-h-[44px] cursor-pointer items-center gap-2 rounded-card border px-3 py-2 text-sm transition-colors ${
                    role === "EDITOR"
                      ? "border-accent bg-accent/10 font-semibold text-text"
                      : "border-border bg-bg text-text-muted"
                  }`}
                >
                  <input
                    type="radio"
                    name="invite-role"
                    value="EDITOR"
                    checked={role === "EDITOR"}
                    onChange={() => setRole("EDITOR")}
                    className="accent-accent"
                  />
                  <span>Can edit</span>
                </label>

                <label
                  className={`flex min-h-[44px] cursor-pointer items-center gap-2 rounded-card border px-3 py-2 text-sm transition-colors ${
                    role === "VIEWER"
                      ? "border-accent bg-accent/10 font-semibold text-text"
                      : "border-border bg-bg text-text-muted"
                  }`}
                >
                  <input
                    type="radio"
                    name="invite-role"
                    value="VIEWER"
                    checked={role === "VIEWER"}
                    onChange={() => setRole("VIEWER")}
                    className="accent-accent"
                  />
                  <span>View only</span>
                </label>
              </div>
            </fieldset>

            <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
              <div className="space-y-1.5">
                <label
                  htmlFor="invite-expiry"
                  className="block font-heading text-xs font-semibold text-text"
                >
                  Link expires after
                </label>
                <select
                  id="invite-expiry"
                  value={expiresInDays}
                  onChange={(e) => setExpiresInDays(e.target.value)}
                  className="min-h-[44px] w-full rounded-card border border-border bg-surface px-3 py-2 text-sm text-text focus:border-accent focus:outline-none"
                >
                  <option value="1">1 day</option>
                  <option value="7">7 days</option>
                  <option value="30">30 days</option>
                </select>
              </div>

              <Input
                id="invite-max-uses"
                label="Max uses (1–50)"
                type="number"
                min={1}
                max={50}
                value={maxUses}
                onChange={(e) => setMaxUses(e.target.value)}
              />
            </div>

            <div className="flex justify-end gap-2 pt-1">
              <Button
                type="button"
                variant="secondary"
                size="md"
                onClick={onClose}
              >
                Cancel
              </Button>
              <Button
                type="submit"
                variant="primary"
                size="md"
                loading={submitting}
              >
                Create invite link
              </Button>
            </div>
          </form>
        ) : (
          <div className="space-y-4">
            <div className="space-y-1.5">
              <label
                htmlFor="generated-invite-url"
                className="block font-heading text-xs font-semibold text-text"
              >
                Invite link
              </label>
              <input
                ref={linkInputRef}
                id="generated-invite-url"
                type="text"
                readOnly
                value={fullUrl}
                onFocus={(e) => e.target.select()}
                className="min-h-[44px] w-full rounded-card border border-border bg-bg px-3 py-2 font-mono text-xs text-text focus:border-accent focus:outline-none"
              />
            </div>

            <div className="flex flex-wrap items-center gap-2">
              <Button
                type="button"
                variant="primary"
                size="md"
                onClick={handleCopy}
              >
                Copy link
              </Button>
              {canWebShare && (
                <Button
                  type="button"
                  variant="secondary"
                  size="md"
                  onClick={handleShare}
                >
                  Share
                </Button>
              )}
              {copyStatus && (
                <span
                  role="status"
                  className="text-xs font-semibold text-[var(--success-text)]"
                >
                  {copyStatus}
                </span>
              )}
            </div>

            <p className="rounded-card border border-border/80 bg-bg px-3.5 py-2.5 text-xs leading-relaxed text-text-muted">
              Anyone with this link can join until it expires. For safety we
              show it only now — create a new link if you lose it.
            </p>

            <div className="flex justify-end">
              <Button type="button" variant="secondary" size="md" onClick={onClose}>
                Done
              </Button>
            </div>
          </div>
        )}
      </div>
    </dialog>
  );
}

export default function InviteDialog({ open, tripId, tripTitle, onCreated, onClose }) {
  if (!open) return null;
  return (
    <InviteDialogInner
      tripId={tripId}
      tripTitle={tripTitle}
      onCreated={onCreated}
      onClose={onClose}
    />
  );
}
