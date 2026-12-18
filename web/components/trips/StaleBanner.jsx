"use client";

import Button from "@/components/ui/Button";

export default function StaleBanner({ onReload, onDismiss }) {
  return (
    <div
      data-print="hide"
      role="alert"
      className="flex flex-wrap items-center justify-between gap-3 rounded-card border border-danger/45 bg-danger/10 px-4 py-3 text-sm text-text"
    >
      <p className="font-medium text-[var(--danger-text)]">
        Someone else changed this trip. We loaded the latest version.
      </p>
      <div className="flex items-center gap-2">
        <Button type="button" variant="primary" size="sm" onClick={onReload}>
          Reload
        </Button>
        {onDismiss && (
          <Button type="button" variant="ghost" size="sm" onClick={onDismiss}>
            Dismiss
          </Button>
        )}
      </div>
    </div>
  );
}
