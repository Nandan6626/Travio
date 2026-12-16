"use client";

import { useEffect, useId, useRef, useState } from "react";
import { useRouter } from "next/navigation";
import { ArrowRight } from "@/components/icons/Icons";
import Button from "@/components/ui/Button";
import {
  buildPlanUrl,
  EXAMPLE_PROMPTS,
  MAX_PROMPT_LENGTH,
} from "@/lib/landing";

export default function PromptBox() {
  const router = useRouter();
  const textareaId = useId();
  const textareaRef = useRef(null);
  const resetTimerRef = useRef(null);

  const [text, setText] = useState("");
  const [submitting, setSubmitting] = useState(false);

  const hasText = text.trim().length > 0;
  const showCounter = text.length > 400;

  function resizeTextarea(element) {
    if (!element) return;
    element.style.height = "auto";
    const maxHeight = 168; // ~6 rows at 16px/1.5 line-height + vertical padding
    element.style.height = `${Math.min(element.scrollHeight, maxHeight)}px`;
  }

  useEffect(() => {
    function handlePageShow() {
      setSubmitting(false);
    }
    window.addEventListener("pageshow", handlePageShow);
    return () => {
      window.removeEventListener("pageshow", handlePageShow);
      if (resetTimerRef.current) {
        clearTimeout(resetTimerRef.current);
      }
    };
  }, []);

  function submitPrompt() {
    if (!hasText || submitting) return;
    setSubmitting(true);
    const targetUrl = buildPlanUrl(text);
    resetTimerRef.current = setTimeout(() => {
      setSubmitting(false);
    }, 5000);
    router.push(targetUrl);
  }

  function handleSubmit(event) {
    event.preventDefault();
    submitPrompt();
  }

  function handleKeyDown(event) {
    if (event.key === "Enter" && !event.shiftKey) {
      event.preventDefault();
      submitPrompt();
    }
  }

  function handleChipClick(prompt) {
    setText(prompt);
    requestAnimationFrame(() => {
      resizeTextarea(textareaRef.current);
      textareaRef.current?.focus();
    });
  }

  return (
    <div className="mx-auto w-full max-w-[720px] space-y-4">
      <form
        onSubmit={handleSubmit}
        className="rounded-card border border-border bg-surface p-3 shadow-sm transition-colors focus-within:border-accent"
      >
        <label htmlFor={textareaId} className="sr-only">
          Where do you want to go?
        </label>

        <textarea
          ref={textareaRef}
          id={textareaId}
          rows={2}
          maxLength={MAX_PROMPT_LENGTH}
          value={text}
          onChange={(e) => {
            setText(e.target.value);
            resizeTextarea(e.target);
          }}
          onKeyDown={handleKeyDown}
          placeholder="e.g. 3 relaxed days in Coorg with coffee estates and waterfalls"
          className="w-full resize-none bg-transparent px-2 py-1.5 text-base leading-relaxed text-text placeholder:text-text-muted/80 focus:outline-none"
        />

        <div className="mt-2 flex items-center justify-between gap-3 border-t border-border/70 pt-2.5">
          <div aria-live="polite" className="min-h-[20px] px-2 text-xs text-text-muted">
            {showCounter ? `${text.length} / ${MAX_PROMPT_LENGTH}` : ""}
          </div>

          <Button
            type="submit"
            variant="primary"
            size="md"
            loading={submitting}
            disabled={!hasText}
            aria-label="Plan my trip"
            className="[&>span]:inline-flex [&>span]:items-center [&>span]:gap-2"
          >
            <span>Go</span>
            <ArrowRight className="h-4 w-4" />
          </Button>
        </div>
      </form>

      <div className="flex flex-wrap items-center justify-center gap-2">
        {EXAMPLE_PROMPTS.map((chip) => (
          <button
            key={chip}
            type="button"
            onClick={() => handleChipClick(chip)}
            className="min-h-[36px] cursor-pointer rounded-pill border border-border bg-surface px-3.5 py-1.5 font-heading text-xs font-medium text-text-muted transition-colors hover:border-text-muted hover:text-text"
          >
            {chip}
          </button>
        ))}
      </div>
    </div>
  );
}
