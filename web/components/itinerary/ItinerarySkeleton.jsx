export default function ItinerarySkeleton() {
  return (
    <div aria-busy="true" className="mx-auto max-w-2xl space-y-5 p-4 md:p-6">
      <div className="space-y-3 rounded-card border border-border bg-surface p-5 motion-safe:animate-pulse">
        <div className="h-6 w-2/3 rounded-card bg-border/60" />
        <div className="h-4 w-1/2 rounded-card bg-border/45" />
        <div className="flex gap-2 pt-1">
          <div className="h-9 w-28 rounded-card bg-border/50" />
          <div className="h-9 w-20 rounded-card bg-border/50" />
        </div>
      </div>

      <div className="flex gap-2">
        <div className="h-9 w-20 rounded-pill bg-surface motion-safe:animate-pulse" />
        <div className="h-9 w-20 rounded-pill bg-surface motion-safe:animate-pulse" />
        <div className="h-9 w-20 rounded-pill bg-surface motion-safe:animate-pulse" />
      </div>

      {[1, 2].map((dayNum) => (
        <div
          key={dayNum}
          className="space-y-3 rounded-card border border-border bg-surface p-5 motion-safe:animate-pulse"
        >
          <div className="h-5 w-48 rounded-card bg-border/60" />
          <div className="h-4 w-3/4 rounded-card bg-border/45" />
          <div className="h-16 rounded-card bg-bg" />
          <div className="h-16 rounded-card bg-bg" />
        </div>
      ))}
    </div>
  );
}
