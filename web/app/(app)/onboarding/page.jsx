import { Suspense } from "react";
import { redirect } from "next/navigation";
import { connection } from "next/server";
import ErrorState from "@/components/feedback/ErrorState";
import QuizClient from "@/components/onboarding/QuizClient";
import Card from "@/components/ui/Card";
import Spinner from "@/components/ui/Spinner";
import { ApiError, toFriendlyMessage } from "@/lib/api/errors";
import { getTravelProfileServer } from "@/lib/api/travelProfile.server";
import { safeNext } from "@/lib/auth/safeNext";

export const metadata = {
  title: "Your travel style",
};

async function OnboardingContent({ searchParams }) {
  await connection();
  const resolvedParams = await searchParams;
  const rawNext =
    typeof resolvedParams?.next === "string" ? resolvedParams.next : "";
  const nextPath = safeNext(rawNext) || "";

  let initialProfile = null;
  try {
    initialProfile = await getTravelProfileServer();
  } catch (err) {
    if (err instanceof ApiError && err.status === 401) {
      redirect("/login?next=/onboarding");
    }
    return (
      <ErrorState
        title="Could not load your travel style"
        message={toFriendlyMessage(err)}
        retryHref="/onboarding"
      />
    );
  }

  return <QuizClient initialProfile={initialProfile} nextPath={nextPath} />;
}

export default function OnboardingPage({ searchParams }) {
  return (
    <div className="space-y-6">
      <div className="mx-auto max-w-2xl space-y-1">
        <h1 className="text-3xl font-extrabold tracking-tight text-text">
          Your travel style
        </h1>
        <p className="text-sm text-text-muted">
          Answer 6 quick questions so Travio matches your pace, budget, and tastes.
        </p>
      </div>

      <Suspense
        fallback={
          <Card className="mx-auto flex max-w-2xl justify-center py-12">
            <Spinner />
          </Card>
        }
      >
        <OnboardingContent searchParams={searchParams} />
      </Suspense>
    </div>
  );
}
