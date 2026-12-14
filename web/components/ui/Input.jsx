import { useId } from "react";
import { cn } from "@/lib/cn";

export default function Input({
  label,
  id,
  hint,
  error,
  className,
  ...props
}) {
  const generatedId = useId();
  const inputId = id || generatedId;
  const hintId = hint ? `${inputId}-hint` : undefined;
  const errorId = error ? `${inputId}-error` : undefined;
  const describedBy =
    [errorId, hintId].filter(Boolean).join(" ") || undefined;

  return (
    <div className="flex flex-col gap-1.5">
      <label
        htmlFor={inputId}
        className="font-heading text-sm font-medium text-text"
      >
        {label}
      </label>
      <input
        id={inputId}
        aria-invalid={error ? "true" : undefined}
        aria-describedby={describedBy}
        className={cn(
          "min-h-[44px] w-full rounded-card border bg-surface px-3.5 py-2.5 text-base text-text placeholder:text-text-muted/80 transition-colors",
          error ? "border-danger" : "border-border hover:border-text-muted",
          className
        )}
        {...props}
      />
      {hint && (
        <p id={hintId} className="text-sm text-text-muted">
          {hint}
        </p>
      )}
      {error && (
        <p
          id={errorId}
          role="alert"
          className="text-sm font-medium text-[var(--danger-text)]"
        >
          {error}
        </p>
      )}
    </div>
  );
}
