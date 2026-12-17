"use client";

import Badge from "@/components/ui/Badge";
import Button from "@/components/ui/Button";
import { optionLabel, QUESTIONS, summaryLabel } from "@/lib/travelStyle";

export default function QuizSummary({
  answers,
  saving = false,
  saveError = "",
  onEditStep,
  onSave,
  onBack,
}) {
  const headline = summaryLabel(answers);

  return (
    <div className="space-y-5">
      <div className="space-y-1.5">
        <h2 className="font-heading text-xl font-extrabold text-text sm:text-2xl">
          Review your travel style
        </h2>
        {headline && (
          <p className="text-sm font-medium text-[var(--success-text)]">
            {headline}
          </p>
        )}
      </div>

      <dl className="divide-y divide-border/70 rounded-card border border-border bg-bg/60">
        {QUESTIONS.map((q, index) => {
          const raw = answers[q.id];
          const display =
            q.type === "multi"
              ? Array.isArray(raw) && raw.length > 0
                ? raw.map((id) => optionLabel(q.id, id))
                : ["None"]
              : [optionLabel(q.id, raw)];

          return (
            <div
              key={q.id}
              className="flex flex-wrap items-center justify-between gap-3 px-4 py-3"
            >
              <div className="space-y-1">
                <dt className="font-heading text-xs font-semibold text-text-muted">
                  {q.title}
                </dt>
                <dd className="flex flex-wrap gap-1.5">
                  {display.map((lbl) => (
                    <Badge key={lbl} tone="neutral">
                      {lbl}
                    </Badge>
                  ))}
                </dd>
              </div>
              <Button
                type="button"
                variant="ghost"
                size="sm"
                onClick={() => onEditStep?.(index)}
              >
                Edit
              </Button>
            </div>
          );
        })}
      </dl>

      {saveError && (
        <p role="alert" className="text-sm font-medium text-[var(--danger-text)]">
          {saveError}
        </p>
      )}

      <div className="flex flex-wrap items-center justify-between gap-3 pt-1">
        <Button type="button" variant="secondary" disabled={saving} onClick={onBack}>
          Back
        </Button>
        <Button type="button" loading={saving} onClick={onSave}>
          Save my travel style
        </Button>
      </div>
    </div>
  );
}
