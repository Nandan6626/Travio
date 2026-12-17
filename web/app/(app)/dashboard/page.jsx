import { Suspense } from "react";
import { cookies } from "next/headers";
import Link from "next/link";
import { redirect } from "next/navigation";
import { connection } from "next/server";
import ContinuePlanningCard from "@/components/dashboard/ContinuePlanningCard";
import DashboardOnboardingCard from "@/components/dashboard/DashboardOnboardingCard";
import UpNextCard from "@/components/dashboard/UpNextCard";
import ErrorState from "@/components/feedback/ErrorState";
import { Icon } from "@/components/icons/Icons";
import Badge from "@/components/ui/Badge";
import Card from "@/components/ui/Card";
import Spinner from "@/components/ui/Spinner";
import { ApiError, toFriendlyMessage } from "@/lib/api/errors";
import { getMeServer } from "@/lib/api/profile.server";
import { SKIP_COOKIE_NAME } from "@/lib/travelStyle";

export const metadata = {
  title: "Home",
};

const QUICK_LINKS = [
  {
    href: "/plan",
    icon: "sparkle",
    title: "New plan",
    description: "Chat with AI agents to build a custom itinerary.",
  },
  {
    href: "/trips",
    icon: "suitcase",
    title: "Trips",
    description: "Revisit your saved itineraries and trip chats.",
  },
  {
    href: "/explore",
    icon: "compass",
    title: "Explore",
    description: "Browse sights, cafés, and stays across India and beyond.",
  },
  {
    href: "/saved",
    icon: "heart",
    title: "Saved",
    description: "Review places you saved for upcoming journeys.",
  },
];

async function DashboardGreeting() {
  await connection();

  let profile = null;
  let loadError = null;
  const cookieStore = await cookies();
  const hasSkippedOnboarding =
    cookieStore.get(SKIP_COOKIE_NAME)?.value === "1";

  try {
    profile = await getMeServer();
  } catch (error) {
    if (error instanceof ApiError && error.status === 401) {
      redirect("/login?next=/dashboard");
    }
    loadError = error;
  }

  if (loadError) {
    return (
      <ErrorState
        title="Server connection issue"
        message={toFriendlyMessage(loadError)}
        retryHref="/dashboard"
      />
    );
  }

  const greetingName = profile?.display_name || profile?.email || "traveler";
  const showOnboardingCard =
    profile?.onboarding_done === false && !hasSkippedOnboarding;

  return (
    <div className="space-y-4">
      <Card className="space-y-3">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <p className="font-heading text-xl font-bold text-text">
            Welcome, {greetingName}
          </p>
          <Badge tone="verified">Connected to Travio server</Badge>
        </div>
        <p className="text-sm text-text-muted">
          Signed in as {profile?.email}. Ready to plan your next journey.
        </p>
      </Card>

      {showOnboardingCard && <DashboardOnboardingCard />}
    </div>
  );
}

export default function DashboardPage() {
  return (
    <div className="space-y-6">
      <h1 className="text-3xl font-extrabold tracking-tight text-text">Home</h1>

      <Suspense
        fallback={
          <Card className="flex justify-center py-8">
            <Spinner />
          </Card>
        }
      >
        <DashboardGreeting />
      </Suspense>

      <Suspense
        fallback={
          <div
            aria-busy="true"
            className="h-44 rounded-card border border-border bg-surface motion-safe:animate-pulse"
          />
        }
      >
        <UpNextCard />
      </Suspense>

      <Suspense
        fallback={
          <div
            aria-busy="true"
            className="h-24 rounded-card border border-border bg-surface motion-safe:animate-pulse"
          />
        }
      >
        <ContinuePlanningCard />
      </Suspense>

      <section aria-label="Quick actions" className="grid grid-cols-1 gap-4 sm:grid-cols-2">
        {QUICK_LINKS.map((item) => (
          <Link
            key={item.href}
            href={item.href}
            className="group block rounded-card transition-colors"
          >
            <Card className="flex h-full items-start gap-4 transition-colors group-hover:border-text-muted">
              <span className="flex h-10 w-10 shrink-0 items-center justify-center rounded-card border border-border bg-bg text-text">
                <Icon name={item.icon} className="h-5 w-5" />
              </span>
              <div className="min-w-0 space-y-1">
                <h2 className="font-heading text-base font-bold text-text">
                  {item.title}
                </h2>
                <p className="text-sm text-text-muted">{item.description}</p>
              </div>
            </Card>
          </Link>
        ))}
      </section>
    </div>
  );
}
