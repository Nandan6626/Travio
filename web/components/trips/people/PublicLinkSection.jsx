"use client";

import { useEffect, useRef, useState } from "react";
import useSWR from "swr";
import ErrorState from "@/components/feedback/ErrorState";
import { useToast } from "@/components/feedback/ToastProvider";
import { Copy, ExternalLink } from "@/components/icons/Icons";
import ResetLinkDialog from "@/components/trips/people/ResetLinkDialog";
import Badge from "@/components/ui/Badge";
import Button from "@/components/ui/Button";
import Card from "@/components/ui/Card";
import Spinner from "@/components/ui/Spinner";
import {
  getSharing,
  resetShareLink,
  updateSharing,
} from "@/lib/api/sharing";
import { cn } from "@/lib/cn";
import { shareErrorMessage, shareUrl } from "@/lib/share";

function ConfirmDisableDialog({ busy, onConfirm, onClose }) {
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
        if (!busy) onClose?.();
      }}
      onClick={(e) => {
        if (e.target === dialogRef.current && !busy) onClose?.();
      }}
      aria-labelledby="disable-share-link-title"
      className="m-auto w-full max-w-sm rounded-card border border-border bg-surface p-0 text-text shadow-lg backdrop:bg-black/45"
    >
      <div className="space-y-4 p-5">
        <h3
          id="disable-share-link-title"
          className="font-heading text-base font-extrabold text-text"
        >
          Turn off public link?
        </h3>
        <p className="text-sm text-text-muted">
          Anyone who tries to open the existing share link will see a not-found
          page straight away.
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
            Turn off link
          </Button>
        </div>
      </div>
    </dialog>
  );
}

export default function PublicLinkSection({ tripId, isOwner }) {
  const { showToast } = useToast();
  const inputRef = useRef(null);
  const [saving, setSaving] = useState(false);
  const [disableConfirmOpen, setDisableConfirmOpen] = useState(false);
  const [resetOpen, setResetOpen] = useState(false);

  const { data, error, isLoading, mutate } = useSWR(
    tripId ? `/trips/${tripId}/sharing` : null,
    () => getSharing(tripId)
  );

  const fullUrl = data?.enabled && data?.url_path ? shareUrl(data.url_path) : "";
  const canManage = Boolean(data?.can_manage ?? isOwner);

  async function handleCopy() {
    if (!fullUrl) return;
    try {
      if (navigator?.clipboard?.writeText) {
        await navigator.clipboard.writeText(fullUrl);
        showToast({ type: "success", message: "Public link copied" });
        return;
      }
    } catch {
      // Fall through to selecting the input
    }
    if (inputRef.current) {
      inputRef.current.focus();
      inputRef.current.select();
      showToast({
        type: "info",
        message: "Link selected — press Ctrl+C to copy",
      });
    }
  }

  async function handleSaveToggle(nextEnabled, nextShowBudget) {
    setSaving(true);
    try {
      const updated = await updateSharing(tripId, {
        enabled: nextEnabled,
        show_budget: nextShowBudget,
      });
      await mutate(updated, { revalidate: false });
      showToast({
        type: nextEnabled ? "success" : "info",
        message: nextEnabled
          ? "Public share link updated"
          : "Public share link turned off",
      });
    } catch (err) {
      showToast({ type: "error", message: shareErrorMessage(err) });
    } finally {
      setSaving(false);
      setDisableConfirmOpen(false);
    }
  }

  async function handleReset() {
    setSaving(true);
    try {
      const updated = await resetShareLink(tripId);
      await mutate(updated, { revalidate: false });
      setResetOpen(false);
      showToast({ type: "success", message: "Generated a new public link" });
    } catch (err) {
      showToast({ type: "error", message: shareErrorMessage(err) });
    } finally {
      setSaving(false);
    }
  }

  return (
    <section aria-labelledby="public-link-heading" className="space-y-3">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div>
          <h3
            id="public-link-heading"
            className="font-heading text-base font-extrabold text-text"
          >
            Public link
          </h3>
          <p className="text-sm text-text-muted">
            Read-only itinerary anyone can view without signing in. Comments,
            votes, member names, private notes, bookings, and expenses are
            always hidden.
          </p>
        </div>
        {data && (
          <Badge tone={data.enabled ? "verified" : "neutral"}>
            {data.enabled ? "Sharing on" : "Sharing off"}
          </Badge>
        )}
      </div>

      {isLoading ? (
        <div className="flex items-center gap-2 py-3 text-sm text-text-muted">
          <Spinner size="sm" label="Loading sharing settings" />
          <span>Loading public link settings…</span>
        </div>
      ) : error ? (
        <ErrorState error={error} onRetry={() => mutate()} />
      ) : (
        <Card className="space-y-4 border-border bg-surface p-5">
          {canManage ? (
            <div className="flex flex-wrap items-center justify-between gap-3">
              <div className="space-y-0.5">
                <span className="font-heading text-sm font-bold text-text">
                  Allow anyone with the link to view
                </span>
                <p className="text-xs text-text-muted">
                  Only the trip owner can turn sharing on or off.
                </p>
              </div>
              <button
                type="button"
                role="switch"
                aria-checked={Boolean(data?.enabled)}
                aria-label="Allow anyone with the link to view"
                disabled={saving}
                onClick={() => {
                  if (data?.enabled) {
                    setDisableConfirmOpen(true);
                  } else {
                    handleSaveToggle(true, Boolean(data?.show_budget));
                  }
                }}
                className={cn(
                  "relative inline-flex h-7 w-12 shrink-0 cursor-pointer items-center rounded-pill border border-border transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent disabled:cursor-not-allowed disabled:opacity-60",
                  data?.enabled ? "bg-primary border-primary" : "bg-bg"
                )}
              >
                <span
                  aria-hidden="true"
                  className={cn(
                    "inline-block h-5 w-5 transform rounded-full bg-white shadow transition-transform",
                    data?.enabled ? "translate-x-6" : "translate-x-1"
                  )}
                />
              </button>
            </div>
          ) : (
            <p className="text-sm text-text-muted">
              {data?.enabled
                ? "Anyone with this link can view a read-only copy of the itinerary."
                : "Public link sharing is turned off. Only the trip owner can enable it."}
            </p>
          )}

          {data?.enabled && fullUrl && (
            <div className="space-y-3 border-t border-border/70 pt-3">
              <div className="flex flex-wrap items-center gap-2">
                <input
                  ref={inputRef}
                  type="text"
                  readOnly
                  value={fullUrl}
                  aria-label="Public share link URL"
                  onFocus={(e) => e.currentTarget.select()}
                  className="min-w-0 flex-1 rounded-input border border-border bg-bg px-3 py-2 text-xs font-medium text-text focus:outline-none focus:ring-2 focus:ring-accent"
                />
                <Button
                  type="button"
                  variant="secondary"
                  size="sm"
                  onClick={handleCopy}
                  className="[&>span]:inline-flex [&>span]:items-center [&>span]:gap-1.5"
                >
                  <Copy className="h-3.5 w-3.5" />
                  <span>Copy</span>
                </Button>
                <a
                  href={data.url_path}
                  target="_blank"
                  rel="noopener noreferrer"
                  className="inline-flex min-h-[36px] items-center gap-1.5 rounded-pill border border-border bg-bg px-3 text-xs font-semibold text-text transition-colors hover:bg-surface-alt"
                >
                  <span>Preview</span>
                  <ExternalLink className="h-3.5 w-3.5" />
                </a>
                {canManage && (
                  <Button
                    type="button"
                    variant="ghost"
                    size="sm"
                    disabled={saving}
                    onClick={() => setResetOpen(true)}
                  >
                    Reset link
                  </Button>
                )}
              </div>

              {canManage && (
                <label className="flex cursor-pointer items-start gap-2.5 text-sm text-text">
                  <input
                    type="checkbox"
                    checked={Boolean(data?.show_budget)}
                    disabled={saving}
                    onChange={(e) =>
                      handleSaveToggle(true, e.target.checked)
                    }
                    className="mt-0.5 h-4 w-4 rounded border-border accent-primary"
                  />
                  <span>
                    <span className="font-medium">
                      Include planned budget totals
                    </span>
                    <span className="block text-xs text-text-muted">
                      Shows high-level planned estimate &amp; per-person total
                      only. Real bookings and personal expenses stay hidden.
                    </span>
                  </span>
                </label>
              )}
            </div>
          )}
        </Card>
      )}

      {disableConfirmOpen && (
        <ConfirmDisableDialog
          busy={saving}
          onConfirm={() =>
            handleSaveToggle(false, Boolean(data?.show_budget))
          }
          onClose={() => setDisableConfirmOpen(false)}
        />
      )}

      <ResetLinkDialog
        open={resetOpen}
        busy={saving}
        onConfirm={handleReset}
        onClose={() => setResetOpen(false)}
      />
    </section>
  );
}
