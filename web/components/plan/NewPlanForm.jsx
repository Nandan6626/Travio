"use client";

import { useEffect, useId, useRef, useState } from "react";
import { useRouter } from "next/navigation";
import { ArrowRight } from "@/components/icons/Icons";
import { useSavedCollections } from "@/components/saved/useSavedPlaces";
import Button from "@/components/ui/Button";
import { generatePlan } from "@/lib/api/plan";
import { EXAMPLE_PROMPTS, MAX_PROMPT_LENGTH } from "@/lib/landing";
import { planErrorMessage } from "@/lib/plan";
import { promptMentionsSaved } from "@/lib/saved";

export default function NewPlanForm({ initialText = "" }) {
  const router = useRouter();
  const textareaId = useId();
  const textareaRef = useRef(null);

  const [text, setText] = useState(initialText);
  const [useSaved, setUseSaved] = useState(() => promptMentionsSaved(initialText));
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState("");
  const { data: collectionsData } = useSavedCollections();
  const savedTotal = collectionsData?.all ?? 0;
  const textRequestsSaved = promptMentionsSaved(text);
  const showSavedToggle = savedTotal > 0 || textRequestsSaved;

  const trimmed = text.trim();
  const canSubmit = trimmed.length >= 3 && !submitting;
  const showCounter = text.length > 400;

  function resizeTextarea(element) {
    if (!element) return;
    element.style.height = "auto";
    element.style.height = `${Math.min(element.scrollHeight, 180)}px`;
  }

  useEffect(() => {
    resizeTextarea(textareaRef.current);
  }, []);

  async function submitPlan() {
    if (!canSubmit) {
      if (trimmed.length > 0 && trimmed.length < 3) {
        setError("Tell us a bit more—enter at least 3 characters.");
      }
      return;
    }

    setSubmitting(true);
    setError("");
    try {
      const res = await generatePlan({
        prompt: trimmed,
        use_saved_places: useSaved || textRequestsSaved,
      });
      router.push(`/plan/${res.session_id}`);
    } catch (err) {
      setError(planErrorMessage(err));
      setSubmitting(false);
    }
  }

  function handleSubmit(event) {
    event.preventDefault();
    submitPlan();
  }

  function handleKeyDown(event) {
    if (event.key === "Enter" && !event.shiftKey) {
      event.preventDefault();
      submitPlan();
    }
  }

  function handleChipClick(prompt) {
    setText(prompt);
    setError("");
    requestAnimationFrame(() => {
      resizeTextarea(textareaRef.current);
      textareaRef.current?.focus();
    });
  }

  return (
    <div className="w-full max-w-3xl space-y-4">
      {initialText && (
        <p className="rounded-card border border-accent/40 bg-accent/10 px-3.5 py-2 text-sm text-text">
          We kept your trip idea. Press <strong className="font-semibold">Plan my trip</strong> to start.
        </p>
      )}

      {error && (
        <div
          role="alert"
          className="rounded-card border border-danger/40 bg-danger/10 px-3.5 py-2.5 text-sm text-[var(--danger-text)]"
        >
          {error}
        </div>
      )}

      <form
        onSubmit={handleSubmit}
        className="rounded-card border border-border bg-surface p-3.5 shadow-sm transition-colors focus-within:border-accent"
      >
        <label htmlFor={textareaId} className="sr-only">
          Describe your trip
        </label>

        <textarea
          ref={textareaRef}
          id={textareaId}
          rows={3}
          maxLength={MAX_PROMPT_LENGTH}
          value={text}
          disabled={submitting}
          onChange={(e) => {
            setText(e.target.value);
            if (error) setError("");
            resizeTextarea(e.target);
          }}
          onKeyDown={handleKeyDown}
          placeholder="e.g. 3 days in Goa for 2 friends, beaches and seafood on a mid-range budget"
          className="w-full resize-none bg-transparent px-2 py-1.5 text-base leading-relaxed text-text placeholder:text-text-muted/80 focus:outline-none disabled:opacity-70"
        />

        <div className="mt-2 flex flex-wrap items-center justify-between gap-3 border-t border-border/70 pt-3">
          <div className="flex flex-wrap items-center gap-3 px-2">
            {showSavedToggle && (
              <label className="inline-flex min-h-[36px] cursor-pointer items-center gap-2 text-xs font-medium text-text">
                <input
                  type="checkbox"
                  checked={useSaved || textRequestsSaved}
                  disabled={submitting || textRequestsSaved}
                  onChange={(e) => setUseSaved(e.target.checked)}
                  className="h-4 w-4 rounded border-border accent-accent"
                />
                <span>
                  Use my saved places
                  {savedTotal > 0 ? ` (${savedTotal})` : ""}
                </span>
              </label>
            )}
            <div aria-live="polite" className="min-h-[20px] text-xs text-text-muted">
              {showCounter ? `${text.length} / ${MAX_PROMPT_LENGTH}` : ""}
            </div>
          </div>

          <Button
            type="submit"
            variant="primary"
            size="md"
            loading={submitting}
            disabled={!canSubmit}
            className="[&>span]:inline-flex [&>span]:items-center [&>span]:gap-2"
          >
            <span>Plan my trip</span>
            <ArrowRight className="h-4 w-4" />
          </Button>
        </div>
      </form>

      <div className="flex flex-wrap items-center gap-2">
        {EXAMPLE_PROMPTS.map((chip) => (
          <button
            key={chip}
            type="button"
            disabled={submitting}
            onClick={() => handleChipClick(chip)}
            className="min-h-[38px] cursor-pointer rounded-pill border border-border bg-surface px-3.5 py-1.5 font-heading text-xs font-medium text-text-muted transition-colors hover:border-text-muted hover:text-text disabled:cursor-not-allowed disabled:opacity-50"
          >
            {chip}
          </button>
        ))}
      </div>
    </div>
  );
}
