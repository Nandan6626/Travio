import { cn } from "@/lib/cn";

export default function QuizProgress({ step, total }) {
  const pct = total > 0 ? Math.min(100, Math.round((step / total) * 100)) : 0;

  return (
    <div className="space-y-2">
      <div className="flex items-center justify-between text-xs font-semibold text-text-muted">
        <span>
          Step {step} of {total}
        </span>
        <span>{pct}%</span>
      </div>
      <div
        role="progressbar"
        aria-valuenow={step}
        aria-valuemin={1}
        aria-valuemax={total}
        aria-label={`Step ${step} of ${total}`}
        className="h-2 w-full overflow-hidden rounded-pill bg-border/40"
      >
        <div
          className={cn(
            "h-full rounded-pill bg-primary motion-safe:transition-[width] motion-safe:duration-300"
          )}
          style={{ width: `${pct}%` }}
        />
      </div>
    </div>
  );
}
