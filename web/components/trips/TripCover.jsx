"use client";

import DestinationArt from "@/components/landing/DestinationArt";
import { cn } from "@/lib/cn";
import { coverArtFor } from "@/lib/trips";

export default function TripCover({ destination, title, className }) {
  const artType = coverArtFor(destination || title || "");
  const label = destination || title || "Trip";

  return (
    <div
      className={cn(
        "relative aspect-[16/9] w-full overflow-hidden border-b border-border bg-bg",
        className
      )}
    >
      <DestinationArt type={artType} />
      <div
        aria-hidden="true"
        className="pointer-events-none absolute inset-x-0 bottom-0 h-20 bg-gradient-to-t from-black/75 via-black/35 to-transparent"
      />
      <p className="absolute bottom-2.5 left-3.5 right-3.5 truncate font-heading text-sm font-bold text-white drop-shadow-xs">
        {label}
      </p>
    </div>
  );
}
