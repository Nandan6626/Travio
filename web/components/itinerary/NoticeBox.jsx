import { AlertTriangle } from "@/components/icons/Icons";
import { cn } from "@/lib/cn";

export default function NoticeBox({ title, items, tone = "info" }) {
  if (!Array.isArray(items) || items.length === 0) return null;
  const isWarning = tone === "warning";

  return (
    <section
      aria-label={title}
      className={cn(
        "rounded-card border p-4",
        isWarning
          ? "border-danger/40 bg-danger/10"
          : "border-border bg-surface/75"
      )}
    >
      <div className="mb-1.5 flex items-center gap-2">
        {isWarning && (
          <AlertTriangle className="h-4 w-4 shrink-0 text-[var(--danger-text)]" />
        )}
        <h2
          className={cn(
            "font-heading text-xs font-bold uppercase tracking-wide",
            isWarning ? "text-[var(--danger-text)]" : "text-text-muted"
          )}
        >
          {title}
        </h2>
      </div>
      <ul
        className={cn(
          "list-disc space-y-1 pl-4",
          isWarning ? "text-sm text-text" : "text-xs text-text-muted"
        )}
      >
        {items.map((item, index) => (
          <li key={index}>{item}</li>
        ))}
      </ul>
    </section>
  );
}
