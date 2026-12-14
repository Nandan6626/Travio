import { cn } from "@/lib/cn";

const SIZES = {
  sm: "h-4 w-4 border-2",
  md: "h-6 w-6 border-[2.5px]",
};

export default function Spinner({ size = "md", className, ...props }) {
  return (
    <span
      role="status"
      className={cn("inline-flex items-center justify-center", className)}
      {...props}
    >
      <span
        aria-hidden="true"
        className={cn(
          "inline-block animate-spin rounded-full border-current border-t-transparent",
          SIZES[size] || SIZES.md
        )}
      />
      <span className="sr-only">Loading</span>
    </span>
  );
}
