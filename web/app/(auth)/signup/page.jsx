import { Suspense } from "react";
import AuthForm from "@/components/auth/AuthForm";
import Spinner from "@/components/ui/Spinner";

export const metadata = {
  title: "Sign up",
};

export default function SignupPage() {
  return (
    <div className="space-y-5">
      <div className="space-y-1">
        <h1 className="text-2xl font-extrabold tracking-tight text-text">
          Create your account
        </h1>
        <p className="text-sm text-text-muted">
          Start building itineraries with Travio.
        </p>
      </div>
      <Suspense
        fallback={
          <div className="flex justify-center py-6">
            <Spinner />
          </div>
        }
      >
        <AuthForm mode="signup" />
      </Suspense>
    </div>
  );
}
