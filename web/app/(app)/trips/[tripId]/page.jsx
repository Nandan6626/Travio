import { Suspense } from "react";
import { notFound } from "next/navigation";
import Spinner from "@/components/ui/Spinner";
import TripClient from "@/components/trips/TripClient";
import { isUuid } from "@/lib/plan";

export const metadata = {
  title: "Trip",
};

function TripPageFallback() {
  return (
    <div
      data-full-bleed="true"
      aria-busy="true"
      className="flex min-h-[calc(100dvh-64px)] items-center justify-center bg-bg"
    >
      <Spinner size="md" />
    </div>
  );
}

async function TripLoader({ params }) {
  const resolved = await params;
  const tripId = typeof resolved?.tripId === "string" ? resolved.tripId : "";
  if (!isUuid(tripId)) {
    notFound();
  }
  return <TripClient tripId={tripId} />;
}

export default function TripDetailPage({ params }) {
  return (
    <Suspense fallback={<TripPageFallback />}>
      <TripLoader params={params} />
    </Suspense>
  );
}
