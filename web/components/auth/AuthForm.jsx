"use client";

import { useState } from "react";
import Link from "next/link";
import { useRouter, useSearchParams } from "next/navigation";
import Button from "@/components/ui/Button";
import Input from "@/components/ui/Input";
import GoogleButton from "@/components/auth/GoogleButton";
import { createClient, isSupabaseConfigured } from "@/lib/supabase/client";
import { safeNext } from "@/lib/auth/safeNext";

function isValidEmail(email) {
  return /^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(email);
}

function mapAuthError(message) {
  const lower = (message || "").toLowerCase();
  if (lower.includes("invalid login credentials")) {
    return "Email or password is wrong";
  }
  if (lower.includes("email not confirmed")) {
    return "Please confirm your email before logging in";
  }
  if (lower.includes("user already registered")) {
    return "An account with this email already exists";
  }
  if (lower.includes("password")) {
    return "Password must be at least 8 characters";
  }
  return "Something went wrong. Please try again.";
}

export default function AuthForm({ mode = "login" }) {
  const isSignup = mode === "signup";
  const router = useRouter();
  const searchParams = useSearchParams();
  const nextTarget = safeNext(searchParams.get("next")) || "/dashboard";

  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [confirmPassword, setConfirmPassword] = useState("");
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const [loading, setLoading] = useState(false);

  if (!isSupabaseConfigured()) {
    return (
      <div className="space-y-4">
        <p role="alert" className="text-sm font-medium text-[var(--danger-text)]">
          Login is not configured yet
        </p>
        <Button href="/" variant="secondary" size="md" className="w-full">
          Back home
        </Button>
      </div>
    );
  }

  async function handleSubmit(event) {
    event.preventDefault();
    setError("");
    setNotice("");

    const trimmedEmail = email.trim();
    if (!isValidEmail(trimmedEmail)) {
      setError("Enter a valid email");
      return;
    }
    if (password.length < 8) {
      setError("Password must be at least 8 characters");
      return;
    }
    if (isSignup && password !== confirmPassword) {
      setError("Passwords do not match");
      return;
    }

    const supabase = createClient();
    if (!supabase) {
      setError("Login is not configured yet");
      return;
    }

    setLoading(true);
    try {
      if (isSignup) {
        const siteUrl =
          process.env.NEXT_PUBLIC_SITE_URL || window.location.origin;
        const { data, error: signUpError } = await supabase.auth.signUp({
          email: trimmedEmail,
          password,
          options: {
            emailRedirectTo: `${siteUrl}/auth/callback?next=${encodeURIComponent(
              "/onboarding?next=/dashboard"
            )}`,
          },
        });
        if (signUpError) {
          setError(mapAuthError(signUpError.message));
          return;
        }
        if (!data.session) {
          setNotice("Check your email to confirm your account");
          return;
        }
        router.replace(nextTarget);
        router.refresh();
        return;
      }

      const { error: signInError } = await supabase.auth.signInWithPassword({
        email: trimmedEmail,
        password,
      });
      if (signInError) {
        setError(mapAuthError(signInError.message));
        return;
      }

      router.replace(nextTarget);
      router.refresh();
    } finally {
      setLoading(false);
    }
  }

  return (
    <div className="space-y-5">
      {error && (
        <div
          role="alert"
          className="rounded-card border border-danger/40 bg-danger/10 px-3.5 py-2.5 text-sm font-medium text-[var(--danger-text)]"
        >
          {error}
        </div>
      )}

      {notice && (
        <div
          role="status"
          className="rounded-card border border-success/40 bg-success/10 px-3.5 py-2.5 text-sm font-medium text-[var(--success-text)]"
        >
          {notice}
        </div>
      )}

      <form onSubmit={handleSubmit} noValidate className="space-y-4">
        <Input
          label="Email"
          type="email"
          autoComplete="email"
          placeholder="you@example.com"
          value={email}
          onChange={(e) => setEmail(e.target.value)}
          required
        />

        <Input
          label="Password"
          type="password"
          autoComplete={isSignup ? "new-password" : "current-password"}
          placeholder="At least 8 characters"
          value={password}
          onChange={(e) => setPassword(e.target.value)}
          required
        />

        {isSignup && (
          <Input
            label="Confirm password"
            type="password"
            autoComplete="new-password"
            placeholder="Re-enter your password"
            value={confirmPassword}
            onChange={(e) => setConfirmPassword(e.target.value)}
            required
          />
        )}

        {!isSignup && (
          <div className="flex justify-end">
            <Link
              href="/forgot-password"
              className="text-sm font-medium text-[var(--success-text)] underline-offset-4 hover:underline"
            >
              Forgot password?
            </Link>
          </div>
        )}

        <Button
          type="submit"
          variant="primary"
          size="md"
          loading={loading}
          className="w-full"
        >
          {isSignup ? "Create account" : "Log in"}
        </Button>
      </form>

      <GoogleButton onError={setError} />

      <p className="text-center text-sm text-text-muted">
        {isSignup ? (
          <>
            Already have an account?{" "}
            <Link
              href="/login"
              className="font-medium text-[var(--success-text)] underline-offset-4 hover:underline"
            >
              Log in
            </Link>
          </>
        ) : (
          <>
            New to Travio?{" "}
            <Link
              href="/signup"
              className="font-medium text-[var(--success-text)] underline-offset-4 hover:underline"
            >
              Sign up
            </Link>
          </>
        )}
      </p>
    </div>
  );
}
