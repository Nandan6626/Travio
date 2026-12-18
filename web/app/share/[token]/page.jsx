import { Suspense } from "react";
import ShareNotFound from "@/components/share/ShareNotFound";
import SharedTripView from "@/components/share/SharedTripView";
import Spinner from "@/components/ui/Spinner";
import { getPublicTrip } from "@/lib/share.server";

export async function generateMetadata({ params }) {
  const resolved = await params;
  const token = typeof resolved?.token === "string" ? resolved.token.trim() : "";
  const result = token ? await getPublicTrip(token) : { status: "not_found" };

  if (result.status !== "ok" || !result.trip) {
    return {
      title: "Shared trip",
      description: "Read-only shared itinerary on Travio.",
      robots: { index: false, follow: false },
      referrer: "strict-origin-when-cross-origin",
    };
  }

  const trip = result.trip;
  const place = trip.destination_name ? `${trip.destination_name} · ` : "";
  const days = trip.num_days
    ? `${trip.num_days} ${trip.num_days === 1 ? "day" : "days"}`
    : "Day-by-day itinerary";

  return {
    title: `${trip.title} · Shared trip`,
    description: `${place}${days} planned with Travio.`,
    robots: { index: false, follow: false },
    referrer: "strict-origin-when-cross-origin",
  };
}

async function SharedTripLoader({ params }) {
  const resolved = await params;
  const token = typeof resolved?.token === "string" ? resolved.token.trim() : "";
  const result = await getPublicTrip(token);

  if (result.status === "rate_limited") {
    return (
      <ShareNotFound
        title="Too many requests right now"
        message={result.message}
        actionLabel="Try again later"
        actionHref="/"
      />
    );
  }

  if (result.status === "unavailable") {
    return (
      <ShareNotFound
        title="Could not load shared trip"
        message={result.message}
        actionLabel="Try again"
        actionHref={`/share/${encodeURIComponent(token)}`}
      />
    );
  }

  if (result.status !== "ok" || !result.trip) {
    return <ShareNotFound />;
  }

  return <SharedTripView publicTrip={result.trip} />;
}

export default function SharePage({ params }) {
  return (
    <Suspense
      fallback={
        <div className="flex min-h-screen items-center justify-center bg-bg">
          <Spinner size="lg" label="Loading shared trip" />
        </div>
      }
    >
      <SharedTripLoader params={params} />
    </Suspense>
  );
}
