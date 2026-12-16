import { Suspense } from "react";
import { redirect } from "next/navigation";
import { connection } from "next/server";
import ErrorState from "@/components/feedback/ErrorState";
import ProfileForm from "@/components/profile/ProfileForm";
import Card from "@/components/ui/Card";
import Spinner from "@/components/ui/Spinner";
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
      <ErrorState
        title="Could not load your profile"
        message={toFriendlyMessage(error)}
        retryHref="/profile"
      />
    );
  }

  return (
    <Card className="max-w-xl">
      <ProfileForm profile={profile} />
    </Card>
  );
}

export default function ProfilePage() {
  return (
    <div className="space-y-6">
      <h1 className="text-3xl font-extrabold tracking-tight text-text">
        Your profile
      </h1>

      <Suspense
        fallback={
          <Card className="flex max-w-xl justify-center py-8">
            <Spinner />
          </Card>
        }
      >
        <ProfileContent />
      </Suspense>
    </div>
  );
}
