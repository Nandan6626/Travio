"use client";

import Link from "next/link";
import { useEffect, useRef, useState } from "react";
import CommentComposer from "@/components/trips/social/CommentComposer";
import CommentItem from "@/components/trips/social/CommentItem";
import { useComments } from "@/components/trips/social/useComments";
import Button from "@/components/ui/Button";
import Spinner from "@/components/ui/Spinner";
import { useNow } from "@/components/ui/useNow";
import { toFriendlyMessage } from "@/lib/api/errors";

export default function CommentThread({
  tripId,
  dayId = "general",
  pollEnabled = true,
  emptyText = "No comments yet. Start the conversation below.",
  maxHeightClass = "max-h-[52vh]",
  onAfterChange,
}) {
  const now = useNow(60000);
  const {
    comments,
    hasMore,
    loadingOlder,
    isLoading,
    error,
    mutateComments,
    loadOlder,
    postComment,
    patchComment,
    removeComment,
  } = useComments(tripId, dayId, { enabled: pollEnabled, onAfterChange });

  const listRef = useRef(null);
  const nearBottomRef = useRef(true);
  const forceScrollRef = useRef(true);
  const prevCountRef = useRef(0);
  const [hasNewBelow, setHasNewBelow] = useState(false);

  function scrollToBottom() {
    const el = listRef.current;
    if (!el) return;
    el.scrollTop = el.scrollHeight;
    nearBottomRef.current = true;
    setHasNewBelow(false);
  }

  function handleScroll() {
    const el = listRef.current;
    if (!el) return;
    const isNear = el.scrollHeight - el.scrollTop - el.clientHeight < 64;
    nearBottomRef.current = isNear;
    if (isNear) {
      setHasNewBelow(false);
    }
  }

  useEffect(() => {
    const prevCount = prevCountRef.current;
    const currCount = comments.length;
    prevCountRef.current = currCount;
    if (currCount > prevCount) {
      const t = setTimeout(() => {
        if (forceScrollRef.current || nearBottomRef.current) {
          scrollToBottom();
          forceScrollRef.current = false;
        } else {
          setHasNewBelow(true);
        }
      }, 0);
      return () => clearTimeout(t);
    }
  }, [comments.length]);

  if (error?.status === 404) {
    return (
      <div className="space-y-3 rounded-card border border-border bg-bg p-4 text-sm">
        <p className="font-semibold text-text">
          You no longer have access to this trip.
        </p>
        <Link
          href="/trips"
          className="inline-flex font-heading text-xs font-semibold text-accent underline underline-offset-4"
        >
          Back to trips
        </Link>
      </div>
    );
  }

  return (
    <div className="flex min-h-0 flex-1 flex-col gap-3">
      {error && comments.length > 0 && (
        <div
          role="status"
          className="flex items-center justify-between gap-2 rounded-card border border-border bg-bg px-3 py-1.5 text-xs text-text-muted"
        >
          <span>Can&apos;t refresh right now</span>
          <button
            type="button"
            onClick={() => mutateComments()}
            className="cursor-pointer font-semibold text-accent hover:underline"
          >
            Retry
          </button>
        </div>
      )}

      <div className="relative min-h-0 flex-1">
        <div
          ref={listRef}
          onScroll={handleScroll}
          className={`space-y-2.5 overflow-y-auto pr-1 ${maxHeightClass}`}
        >
          {isLoading && comments.length === 0 ? (
            <div className="flex items-center justify-center py-8">
              <Spinner size="md" label="Loading comments" />
            </div>
          ) : error && comments.length === 0 ? (
            <div className="space-y-2 rounded-card border border-danger/40 bg-danger/10 p-4 text-xs text-[var(--danger-text)]">
              <p>{toFriendlyMessage(error)}</p>
              <Button
                type="button"
                variant="secondary"
                size="sm"
                onClick={() => mutateComments()}
              >
                Try again
              </Button>
            </div>
          ) : (
            <>
              {hasMore && (
                <div className="flex justify-center pb-1">
                  <Button
                    type="button"
                    variant="secondary"
                    size="sm"
                    loading={loadingOlder}
                    onClick={() => {
                      forceScrollRef.current = false;
                      loadOlder();
                    }}
                  >
                    Load older
                  </Button>
                </div>
              )}

              {comments.length === 0 ? (
                <p className="rounded-card border border-dashed border-border p-4 text-center text-xs text-text-muted">
                  {emptyText}
                </p>
              ) : (
                comments.map((c) => (
                  <CommentItem
                    key={c.id}
                    comment={c}
                    now={now}
                    onEdit={patchComment}
                    onDelete={removeComment}
                  />
                ))
              )}
            </>
          )}
        </div>

        {hasNewBelow && (
          <div className="pointer-events-none absolute inset-x-0 bottom-2 flex justify-center">
            <button
              type="button"
              onClick={scrollToBottom}
              className="pointer-events-auto cursor-pointer rounded-pill bg-accent px-3 py-1 font-heading text-xs font-semibold text-white shadow-md hover:bg-accent-hover"
            >
              New comments ↓
            </button>
          </div>
        )}
      </div>

      <CommentComposer
        onSubmit={async (body) => {
          forceScrollRef.current = true;
          await postComment(body);
        }}
      />
    </div>
  );
}
