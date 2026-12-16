import { Suspense } from "react";
import { redirect } from "next/navigation";
import { connection } from "next/server";
import Badge from "@/components/ui/Badge";
import Button from "@/components/ui/Button";
import Card from "@/components/ui/Card";
import Logo from "@/components/ui/Logo";
import Spinner from "@/components/ui/Spinner";
import LogoutButton from "@/components/auth/LogoutButton";
import ErrorState from "@/components/feedback/ErrorState";
import { ApiError, toFriendlyMessage } from "@/lib/api/errors";
import { getMeServer } from "@/lib/api/profile.server";

export const metadata = {
  title: "Dashboard",
};

async function DashboardContent() {
  await connection();

  let profile = null;
  let loadError = null;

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
      <div className="w-full space-y-4">
        <ErrorState
          title="Server connection issue"
          message={toFriendlyMessage(loadError)}
          retryHref="/dashboard"
        />
        <LogoutButton />
      </div>
    );
  }

  const greetingName = profile?.display_name || profile?.email || "traveler";

  return (
    <div className="w-full space-y-4">
      <Card className="w-full space-y-5">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <h1 className="text-2xl font-extrabold tracking-tight text-text">
            Welcome, {greetingName}
          </h1>
          <Badge tone="verified">Connected to Travio server</Badge>
        </div>
        <p className="text-sm text-text-muted">
          You are signed in as {profile?.email}.
        </p>
        <div className="flex flex-wrap items-center gap-3">
          <Button href="/profile" variant="primary" size="md">
            Edit profile
          </Button>
          <LogoutButton />
        </div>
      </Card>
    </div>
  );
}

export default function DashboardPage() {
  return (
    <main className="mx-auto flex min-h-screen w-full max-w-xl flex-col items-start justify-center gap-6 px-6 py-16">
      <Logo size="md" />
      <Suspense
        fallback={
          <Card className="flex w-full justify-center py-8">
            <Spinner />
          </Card>
        }
      >
        <DashboardContent />
      </Suspense>
    </main>
  );
}
