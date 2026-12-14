import { cn } from "@/lib/cn";

export default function Card({ title, className, children, ...props }) {
  return (
    <div
      className={cn(
        "rounded-card border border-border bg-surface p-5 sm:p-6",
        className
      )}
      {...props}
    >
      {title && (
        <h3 className="mb-2 text-lg font-bold tracking-tight text-text">
          {title}
        </h3>
      )}
      {children}
    </div>
  );
}
