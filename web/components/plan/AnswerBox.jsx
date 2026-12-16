"use client";

import { useEffect, useId, useRef, useState } from "react";
import { ArrowRight } from "@/components/icons/Icons";
import EditChips from "@/components/plan/EditChips";
import Button from "@/components/ui/Button";

export default function AnswerBox({
  enabled,
  disabledHint,
  placeholder,
  showChips = false,
  sending,
  onSend,
}) {
  const inputId = useId();
  const textareaRef = useRef(null);
  const [text, setText] = useState("");
  const wasEnabledRef = useRef(false);

  useEffect(() => {
    if (enabled && !wasEnabledRef.current) {
      const isDesktop =
        typeof window !== "undefined" &&
        window.matchMedia("(min-width: 768px)").matches;
      if (isDesktop) {
        textareaRef.current?.focus();
      }
    }
    wasEnabledRef.current = enabled;
  }, [enabled]);

  function handlePickChip(chipText) {
    setText(chipText);
    textareaRef.current?.focus();
  }

  async function handleSubmit(event) {
    event?.preventDefault();
    const cleaned = text.trim();
    if (!enabled || sending || !cleaned) return;
    const sent = await onSend?.(cleaned);
    if (sent) {
      setText("");
    }
  }

  function handleKeyDown(event) {
    if (event.key === "Enter" && !event.shiftKey) {
      event.preventDefault();
      handleSubmit();
    }
  }

  return (
    <div className="border-t border-border bg-surface p-3">
      {showChips && <EditChips onPick={handlePickChip} disabled={!enabled || sending} />}

      {!enabled && disabledHint && (
        <p className="mb-2 text-xs text-text-muted">{disabledHint}</p>
      )}

      <form onSubmit={handleSubmit} className="flex items-end gap-2">
        <label htmlFor={inputId} className="sr-only">
          Reply to Travio
        </label>
        <textarea
          ref={textareaRef}
          id={inputId}
          rows={2}
          maxLength={2000}
          value={text}
          disabled={!enabled || sending}
          onChange={(e) => setText(e.target.value)}
          onKeyDown={handleKeyDown}
          placeholder={
            enabled
              ? placeholder || "Type your answer…"
              : "Waiting…"
          }
          className="min-h-[44px] flex-1 resize-none rounded-card border border-border bg-bg px-3 py-2 text-base text-text placeholder:text-text-muted/80 focus:border-accent focus:outline-none disabled:cursor-not-allowed disabled:opacity-60"
        />

        <Button
          type="submit"
          variant="primary"
          size="md"
          loading={sending}
          disabled={!enabled || !text.trim()}
          aria-label="Send message"
          className="shrink-0 [&>span]:inline-flex [&>span]:items-center [&>span]:gap-1.5"
        >
          <span>Send</span>
          <ArrowRight className="h-4 w-4" />
        </Button>
      </form>
    </div>
  );
}
