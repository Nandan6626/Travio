import Link from "next/link";
import { cn } from "@/lib/cn";
import Spinner from "@/components/ui/Spinner";

const VARIANTS = {
  primary:
    "bg-primary text-primary-text border border-transparent hover:opacity-90",
  secondary:
    "bg-surface text-text border border-border hover:bg-bg",
  ghost:
    "bg-transparent text-text border border-transparent hover:bg-border/35",
  danger:
    "bg-danger text-white border border-transparent hover:opacity-90",
};

const SIZES = {
  sm: "min-h-9 px-3 py-1.5 text-sm",
  md: "min-h-[44px] px-4 py-2.5 text-base",
  lg: "min-h-[48px] px-6 py-3 text-base",
};

export default function Button({
  variant = "primary",
  size = "md",
  loading = false,
  disabled = false,
  type = "button",
  href,
  className,
  children,
  ...props
}) {
  const isDisabled = disabled || loading;

  const classes = cn(
    "inline-flex items-center justify-center gap-2 rounded-card font-heading font-medium transition-colors cursor-pointer select-none",
    "disabled:opacity-50 disabled:cursor-not-allowed",
    VARIANTS[variant] || VARIANTS.primary,
    SIZES[size] || SIZES.md,
    className
  );

  if (href && !isDisabled) {
    return (
      <Link href={href} className={classes} {...props}>
        {loading && <Spinner size="sm" />}
        <span>{children}</span>
      </Link>
    );
  }

  return (
    <button
      type={type}
      disabled={isDisabled}
      aria-busy={loading || undefined}
      className={classes}
      {...props}
    >
      {loading && <Spinner size="sm" />}
      <span>{children}</span>
    </button>
  );
}
