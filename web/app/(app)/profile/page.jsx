import { Suspense } from "react";
import { redirect } from "next/navigation";
import { connection } from "next/server";
import Card from "@/components/ui/Card";
import Logo from "@/components/ui/Logo";
import Spinner from "@/components/ui/Spinner";
import Button from "@/components/ui/Button";
import ErrorState from "@/components/feedback/ErrorState";
import ProfileForm from "@/components/profile/ProfileForm";
import { ApiError, toFriendlyMessage } from "@/lib/api/errors";
import { getMeServer } from "@/lib/api/profile.server";

export const metadata = {
  title: "Your profile",
};

async function ProfileContent() {
  await connection();

  let profile;
  try {
    profile = await getMeServer();
  } catch (error) {
    if (error instanceof ApiError && error.status === 401) {
      redirect("/login?next=/profile");
    }
    return (
      <div className="w-full space-y-4">
        <ErrorState
          title="Could not load your profile"
          message={toFriendlyMessage(error)}
          retryHref="/profile"
        />
        <Button href="/dashboard" variant="ghost" size="md">
          Back to dashboard
        </Button>
      </div>
    );
  }

  return (
    <Card title="Your profile" className="w-full">
      <ProfileForm profile={profile} />
    </Card>
  );
}

export default function ProfilePage() {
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
        <ProfileContent />
      </Suspense>
    </main>
  );
}
