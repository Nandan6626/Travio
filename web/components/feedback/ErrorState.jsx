"use client";

import Button from "@/components/ui/Button";
import Card from "@/components/ui/Card";

export default function ErrorState({
  title = "Unable to load",
  message = "Something went wrong. Please try again.",
  onRetry,
  retryHref,
}) {
  return (
    <Card className="w-full space-y-4 border-danger/40">
      <div className="space-y-1">
        <h2 className="text-lg font-bold text-text">{title}</h2>
        <p role="alert" className="text-sm text-[var(--danger-text)]">
          {message}
        </p>
      </div>
      {onRetry && (
        <Button variant="secondary" size="md" onClick={onRetry}>
          Try again
        </Button>
      )}
      {!onRetry && retryHref && (
        <Button href={retryHref} variant="secondary" size="md">
          Try again
        </Button>
      )}
    </Card>
  );
}
