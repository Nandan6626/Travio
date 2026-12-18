"use client";

import { useState } from "react";
import Button from "@/components/ui/Button";
import { toFriendlyMessage } from "@/lib/api/errors";
import { COMMENT_MAX, relativeTime } from "@/lib/social";

function initialsOf(name) {
  if (typeof name !== "string" || !name.trim()) return "T";
  const parts = name.trim().split(/\s+/);
  if (parts.length === 1) return parts[0].slice(0, 2).toUpperCase();
  return `${parts[0][0]}${parts[parts.length - 1][0]}`.toUpperCase();
}

export default function CommentItem({
  comment,
  now = null,
  onEdit,
  onDelete,
}) {
  const [editing, setEditing] = useState(false);
  const [draft, setDraft] = useState(comment.body || "");
  const [savingEdit, setSavingEdit] = useState(false);
  const [editError, setEditError] = useState("");
  const [confirmDelete, setConfirmDelete] = useState(false);
  const [deleting, setDeleting] = useState(false);

  const authorName = comment.author?.display_name || "Travio traveller";
  const relTime = now !== null ? relativeTime(comment.created_at, now) : "";

  async function handleSaveEdit(e) {
    e.preventDefault();
    const cleaned = draft.trim();
    if (!cleaned || cleaned.length > COMMENT_MAX || savingEdit) return;
    setSavingEdit(true);
    setEditError("");
    try {
      await onEdit?.(comment.id, cleaned);
      setEditing(false);
    } catch (err) {
      if (err?.code === "comment_deleted") {
        setEditing(false);
      } else {
        setEditError(toFriendlyMessage(err));
      }
    } finally {
      setSavingEdit(false);
    }
  }

  async function handleConfirmDelete() {
    if (deleting) return;
    setDeleting(true);
    try {
      await onDelete?.(comment.id);
    } finally {
      setDeleting(false);
      setConfirmDelete(false);
    }
  }

  return (
    <div className="rounded-card border border-border/80 bg-surface px-3.5 py-3">
      <div className="flex items-start gap-2.5">
        {comment.author?.avatar_url ? (
          // eslint-disable-next-line @next/next/no-img-element
          <img
            src={comment.author.avatar_url}
            alt=""
            className="mt-0.5 h-8 w-8 shrink-0 rounded-full object-cover"
          />
        ) : (
          <span
            aria-hidden="true"
            className="mt-0.5 flex h-8 w-8 shrink-0 items-center justify-center rounded-full bg-primary/15 font-heading text-xs font-bold text-primary"
          >
            {initialsOf(authorName)}
          </span>
        )}

        <div className="min-w-0 flex-1 space-y-1">
          <div className="flex flex-wrap items-baseline justify-between gap-x-2 gap-y-0.5">
            <p className="font-heading text-xs font-bold text-text">
              {authorName}
              {comment.is_mine && (
                <span className="ml-1 font-normal text-text-muted">(you)</span>
              )}
            </p>

            <div className="flex items-center gap-1.5 text-[11px] text-text-muted">
              {relTime && <span>{relTime}</span>}
              {comment.edited_at && !comment.deleted && <span>· edited</span>}
            </div>
          </div>

          {comment.deleted ? (
            <p className="text-xs italic text-text-muted">
              This comment was deleted.
            </p>
          ) : editing ? (
            <form onSubmit={handleSaveEdit} className="space-y-2 pt-1">
              {editError && (
                <p className="text-xs text-[var(--danger-text)]">{editError}</p>
              )}
              <textarea
                rows={2}
                value={draft}
                disabled={savingEdit}
                onChange={(e) => setDraft(e.target.value)}
                className="w-full rounded-card border border-border bg-bg px-2.5 py-1.5 text-sm text-text focus:border-accent focus:outline-none"
              />
              <div className="flex items-center gap-2">
                <Button
                  type="submit"
                  variant="primary"
                  size="sm"
                  loading={savingEdit}
                  disabled={!draft.trim() || draft.trim().length > COMMENT_MAX}
                >
                  Save
                </Button>
                <Button
                  type="button"
                  variant="secondary"
                  size="sm"
                  disabled={savingEdit}
                  onClick={() => {
                    setEditing(false);
                    setDraft(comment.body || "");
                    setEditError("");
                  }}
                >
                  Cancel
                </Button>
              </div>
            </form>
          ) : (
            <p className="whitespace-pre-wrap [overflow-wrap:anywhere] text-sm leading-relaxed text-text">
              {comment.body}
            </p>
          )}

          {!comment.deleted && !editing && (comment.can_edit || comment.can_delete) && (
            <div className="flex flex-wrap items-center gap-2 pt-0.5 text-xs">
              {comment.can_edit && (
                <button
                  type="button"
                  onClick={() => {
                    setDraft(comment.body || "");
                    setEditing(true);
                  }}
                  className="cursor-pointer font-medium text-text-muted hover:text-text"
                >
                  Edit
                </button>
              )}

              {comment.can_delete && !confirmDelete && (
                <button
                  type="button"
                  onClick={() => setConfirmDelete(true)}
                  className="cursor-pointer font-medium text-[var(--danger-text)] hover:underline"
                >
                  Delete
                </button>
              )}

              {confirmDelete && (
                <span className="inline-flex items-center gap-2">
                  <span className="text-[var(--danger-text)]">Delete?</span>
                  <button
                    type="button"
                    disabled={deleting}
                    onClick={handleConfirmDelete}
                    className="cursor-pointer font-semibold text-[var(--danger-text)] underline"
                  >
                    Yes
                  </button>
                  <button
                    type="button"
                    disabled={deleting}
                    onClick={() => setConfirmDelete(false)}
                    className="cursor-pointer text-text-muted hover:text-text"
                  >
                    No
                  </button>
                </span>
              )}
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
