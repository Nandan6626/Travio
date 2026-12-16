"use client";

export const EDIT_EXAMPLES = [
  "Make day 2 more relaxed",
  "Add a vegetarian lunch",
  "Swap day 1 and day 2",
  "Remove the last stop on day 1",
];

export default function EditChips({ onPick, disabled = false }) {
  return (
    <div className="mb-2.5 space-y-1.5">
      <p className="font-heading text-xs font-semibold text-text-muted">
        Try asking Travio:
      </p>
      <div className="flex flex-wrap gap-1.5">
        {EDIT_EXAMPLES.map((example) => (
          <button
            key={example}
            type="button"
            disabled={disabled}
            onClick={() => onPick?.(example)}
            className="min-h-[34px] cursor-pointer rounded-pill border border-border bg-bg px-3 py-1 text-left text-xs font-medium text-text transition-colors hover:border-accent hover:bg-surface disabled:cursor-not-allowed disabled:opacity-60"
          >
            {example}
          </button>
        ))}
      </div>
    </div>
  );
}
