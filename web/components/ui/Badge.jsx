import { cn } from "@/lib/cn";

const TONES = {
  neutral: "bg-border/40 text-text border-border",
  verified:
    "bg-success/15 text-[var(--success-text)] border-success/35",
  estimated:
    "bg-accent/20 text-[var(--accent-text)] border-accent/45",
  warning:
    "bg-danger/15 text-[var(--danger-text)] border-danger/35",
  info: "bg-primary/12 text-text border-primary/30",
};

export default function Badge({
  tone = "neutral",
  className,
  children,
  ...props
}) {
  return (
    <span
      className={cn(
        "inline-flex items-center rounded-pill border px-2.5 py-0.5 font-heading text-xs font-medium",
        TONES[tone] || TONES.neutral,
        className
      )}
      {...props}
    >
      {children}
    </span>
  );
}
