"use client";

import { useId, useState } from "react";
import Button from "@/components/ui/Button";
import { toFriendlyMessage } from "@/lib/api/errors";
import { cn } from "@/lib/cn";
import { COMMENT_MAX } from "@/lib/social";

export default function CommentComposer({ onSubmit }) {
  const inputId = useId();
  const [text, setText] = useState("");
  const [sending, setSending] = useState(false);
  const [errorMsg, setErrorMsg] = useState("");

  const trimmedLen = text.trim().length;
  const tooLong = trimmedLen > COMMENT_MAX;
  const canSend = trimmedLen >= 1 && !tooLong && !sending;

  async function submitComment() {
    if (!canSend) return;
    setSending(true);
    setErrorMsg("");
    try {
      await onSubmit?.(text);
      setText("");
    } catch (err) {
      if (err?.status === 429 || err?.code === "rate_limited") {
        setErrorMsg("You're sending comments too fast. Wait a moment.");
      } else {
        setErrorMsg(toFriendlyMessage(err));
      }
    } finally {
      setSending(false);
    }
  }

  function handleFormSubmit(e) {
    e.preventDefault();
    submitComment();
  }

  function handleKeyDown(e) {
    if ((e.ctrlKey || e.metaKey) && e.key === "Enter") {
      e.preventDefault();
      submitComment();
    }
  }

  return (
    <form onSubmit={handleFormSubmit} className="space-y-2 border-t border-border pt-3">
      <label
        htmlFor={inputId}
        className="block font-heading text-xs font-semibold text-text"
      >
        Write a comment
      </label>

      {errorMsg && (
        <p
          role="alert"
          className="rounded-card border border-danger/40 bg-danger/10 px-3 py-1.5 text-xs text-[var(--danger-text)]"
        >
          {errorMsg}
        </p>
      )}

      <textarea
        id={inputId}
        rows={2}
        value={text}
        disabled={sending}
        onChange={(e) => {
          setText(e.target.value);
          if (errorMsg) setErrorMsg("");
        }}
        onKeyDown={handleKeyDown}
        placeholder="Share an idea, timing tweak, or spot suggestion..."
        className={cn(
          "w-full rounded-card border bg-surface px-3 py-2 text-sm text-text placeholder:text-text-muted/75 focus:outline-none disabled:opacity-60",
          tooLong ? "border-danger focus:border-danger" : "border-border focus:border-accent"
        )}
      />

      <div className="flex items-center justify-between gap-2">
        <span
          className={cn(
            "text-xs tabular-nums",
            tooLong ? "font-semibold text-[var(--danger-text)]" : "text-text-muted"
          )}
        >
          {trimmedLen} / {COMMENT_MAX}
        </span>

        <Button
          type="submit"
          variant="primary"
          size="sm"
          loading={sending}
          disabled={!canSend}
        >
          Send
        </Button>
      </div>
    </form>
  );
}
