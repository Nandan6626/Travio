"use client";

import ChoiceChip from "@/components/onboarding/ChoiceChip";

export default function QuizStep({
  question,
  value,
  limitMessage = "",
  onSelectSingle,
  onToggleMulti,
}) {
  if (!question) return null;
  const isMulti = question.type === "multi";
  const selectedList = isMulti && Array.isArray(value) ? value : [];

  return (
    <div className="space-y-4">
      <div className="space-y-1">
        <h2 className="font-heading text-xl font-extrabold text-text sm:text-2xl">
          {question.title}
        </h2>
        <p className="text-sm text-text-muted">{question.subtitle}</p>
      </div>

      <div
        className={
          question.options.length > 5
            ? "grid grid-cols-1 gap-2.5 sm:grid-cols-2"
            : "grid grid-cols-1 gap-2.5"
        }
      >
        {question.options.map((opt) => {
          const selected = isMulti
            ? selectedList.includes(opt.id)
            : value === opt.id;
          return (
            <ChoiceChip
              key={opt.id}
              label={opt.label}
              description={opt.description || ""}
              selected={selected}
              onClick={() =>
                isMulti
                  ? onToggleMulti?.(question, opt.id)
                  : onSelectSingle?.(question.id, opt.id)
              }
            />
          );
        })}
      </div>

      {limitMessage && (
        <p role="status" className="text-xs font-medium text-[var(--accent-text)]">
          {limitMessage}
        </p>
      )}
    </div>
  );
}
