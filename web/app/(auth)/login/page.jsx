import { Suspense } from "react";
import AuthForm from "@/components/auth/AuthForm";
import Spinner from "@/components/ui/Spinner";

export const metadata = {
  title: "Log in",
};

export default function LoginPage() {
  return (
    <div className="space-y-5">
      <div className="space-y-1">
        <h1 className="text-2xl font-extrabold tracking-tight text-text">
          Welcome back
        </h1>
        <p className="text-sm text-text-muted">
          Log in to continue planning your trips.
        </p>
      </div>
      <Suspense
        fallback={
          <div className="flex justify-center py-6">
            <Spinner />
          </div>
        }
      >
        <AuthForm mode="login" />
      </Suspense>
    </div>
  );
}
