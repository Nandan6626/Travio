"use client";

import dynamic from "next/dynamic";
import Spinner from "@/components/ui/Spinner";
import { cn } from "@/lib/cn";

function MapSkeleton() {
  return (
    <div
      aria-busy="true"
      className="flex h-full min-h-[360px] w-full flex-col items-center justify-center gap-3 rounded-card border border-border bg-surface motion-safe:animate-pulse"
    >
      <Spinner size="md" />
      <p className="font-heading text-sm font-medium text-text-muted">
        Loading map
      </p>
    </div>
  );
}

const MapPanel = dynamic(() => import("@/components/map/MapPanel"), {
  ssr: false,
  loading: () => <MapSkeleton />,
});

export default function MapPanelLazy({ height = 480, className, ...props }) {
  const heightStyle = {
    height: typeof height === "number" ? `${height}px` : height,
  };

  return (
    <div style={heightStyle} className={cn("w-full", className)}>
      <MapPanel height="100%" {...props} />
    </div>
  );
}
