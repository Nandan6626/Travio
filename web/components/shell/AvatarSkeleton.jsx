export default function AvatarSkeleton() {
  return (
    <div
      aria-hidden="true"
      className="flex min-h-[44px] items-center gap-2 px-1"
    >
      <span className="h-9 w-9 animate-pulse rounded-full bg-border/60" />
      <span className="hidden h-4 w-4 animate-pulse rounded bg-border/40 md:block" />
    </div>
  );
}
