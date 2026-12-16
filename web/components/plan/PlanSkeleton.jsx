export default function PlanSkeleton() {
  return (
    <div
      data-full-bleed="true"
      aria-busy="true"
      className="flex min-h-[calc(100dvh-64px-60px)] flex-col bg-bg pb-[calc(60px+env(safe-area-inset-bottom))] md:h-[calc(100dvh-64px)] md:pb-0"
    >
      <div className="flex h-14 shrink-0 items-center justify-between border-b border-border bg-surface px-4 md:px-6">
        <div className="flex items-center gap-3">
          <div className="h-5 w-48 rounded-card bg-border/60 motion-safe:animate-pulse" />
          <div className="h-5 w-20 rounded-pill bg-border/60 motion-safe:animate-pulse" />
        </div>
        <div className="flex items-center gap-2">
          <div className="h-9 w-16 rounded-card bg-border/60 motion-safe:animate-pulse" />
          <div className="h-9 w-9 rounded-card bg-border/60 motion-safe:animate-pulse" />
        </div>
      </div>

      <div className="flex gap-2 border-b border-border bg-surface px-4 py-2 md:hidden">
        <div className="h-9 flex-1 rounded-card bg-border/60 motion-safe:animate-pulse" />
        <div className="h-9 flex-1 rounded-card bg-border/60 motion-safe:animate-pulse" />
        <div className="h-9 flex-1 rounded-card bg-border/60 motion-safe:animate-pulse" />
      </div>

      <div className="grid min-h-0 flex-1 md:grid-cols-[340px_minmax(0,1fr)] md:grid-rows-[320px_minmax(0,1fr)] lg:grid-cols-[360px_minmax(0,1fr)_40%] lg:grid-rows-1">
        <div className="border-r border-border bg-bg p-4 md:row-span-2 lg:row-span-1">
          <div className="space-y-3">
            <div className="ml-auto h-16 w-4/5 rounded-card bg-border/50 motion-safe:animate-pulse" />
            <div className="h-24 w-5/6 rounded-card bg-surface motion-safe:animate-pulse" />
          </div>
        </div>
        <div className="hidden border-b border-border bg-surface/60 p-4 md:block lg:col-start-3 lg:row-start-1 lg:border-b-0 lg:border-l">
          <div className="h-full w-full rounded-card bg-border/40 motion-safe:animate-pulse" />
        </div>
        <div className="hidden p-6 md:block lg:col-start-2 lg:row-start-1">
          <div className="space-y-4">
            <div className="h-24 rounded-card bg-surface motion-safe:animate-pulse" />
            <div className="h-36 rounded-card bg-surface motion-safe:animate-pulse" />
          </div>
        </div>
      </div>
    </div>
  );
}
