import { cn } from "@/lib/cn";

const SIZES = {
  sm: "text-xl",
  md: "text-3xl",
  lg: "text-5xl",
};

export default function Logo({ size = "md", className, ...props }) {
  return (
    <span
      aria-label="Travio"
      className={cn(
        "inline-flex items-baseline font-heading font-extrabold tracking-tight select-none text-[var(--logo-color)]",
        SIZES[size] || SIZES.md,
        className
      )}
      {...props}
    >
      <span aria-hidden="true" className="inline-flex items-baseline leading-none">
        <span>trav</span>
        <span className="relative inline-flex flex-col items-center mx-[0.03em]">
          <svg
            viewBox="0 0 16 20"
            className="mb-[0.06em] h-[0.34em] w-[0.28em] text-saffron"
            fill="currentColor"
            aria-hidden="true"
          >
            <path d="M8 0C3.86 0 0.5 3.36 0.5 7.5C0.5 12.64 8 20 8 20C8 20 15.5 12.64 15.5 7.5C15.5 3.36 12.14 0 8 0ZM8 10.25C6.48 10.25 5.25 9.02 5.25 7.5C5.25 5.98 6.48 4.75 8 4.75C9.52 4.75 10.75 5.98 10.75 7.5C10.75 9.02 9.52 10.25 8 10.25Z" />
          </svg>
          <span className="block h-[0.49em] w-[0.21em] rounded-[0.04em] bg-current" />
        </span>
        <span>o</span>
      </span>
    </span>
  );
}
