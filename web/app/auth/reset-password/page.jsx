"use client";

import { useState } from "react";
import { useRouter } from "next/navigation";
import Button from "@/components/ui/Button";
import Card from "@/components/ui/Card";
import Input from "@/components/ui/Input";
import Logo from "@/components/ui/Logo";
import { createClient, isSupabaseConfigured } from "@/lib/supabase/client";

export default function ResetPasswordPage() {
  const router = useRouter();
  const [password, setPassword] = useState("");
  const [confirmPassword, setConfirmPassword] = useState("");
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(false);

  async function handleSubmit(event) {
    event.preventDefault();
    setError("");

    if (password.length < 8) {
      setError("Password must be at least 8 characters");
      return;
    }
    if (password !== confirmPassword) {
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
      const { error: updateError } = await supabase.auth.updateUser({
        password,
      });
      if (updateError) {
        setError("Could not update your password. Your link may have expired.");
        return;
      }
      router.replace("/dashboard");
      router.refresh();
    } finally {
      setLoading(false);
    }
  }

  return (
    <main className="mx-auto flex min-h-screen w-full max-w-md flex-col items-center justify-center gap-6 px-4 py-12">
      <Logo size="md" />
      <Card className="w-full space-y-5">
        <div className="space-y-1">
          <h1 className="text-2xl font-extrabold tracking-tight text-text">
            Set a new password
          </h1>
          <p className="text-sm text-text-muted">
            Choose a strong password for your Travio account.
          </p>
        </div>

        {!isSupabaseConfigured() ? (
          <p role="alert" className="text-sm font-medium text-[var(--danger-text)]">
            Login is not configured yet
          </p>
        ) : (
          <>
            {error && (
              <div
                role="alert"
                className="rounded-card border border-danger/40 bg-danger/10 px-3.5 py-2.5 text-sm font-medium text-[var(--danger-text)]"
              >
                {error}
              </div>
            )}
            <form onSubmit={handleSubmit} noValidate className="space-y-4">
              <Input
                label="New password"
                type="password"
                autoComplete="new-password"
                placeholder="At least 8 characters"
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                required
              />
              <Input
                label="Confirm password"
                type="password"
                autoComplete="new-password"
                placeholder="Re-enter your password"
                value={confirmPassword}
                onChange={(e) => setConfirmPassword(e.target.value)}
                required
              />
              <Button
                type="submit"
                variant="primary"
                size="md"
                loading={loading}
                className="w-full"
              >
                Update password
              </Button>
            </form>
          </>
        )}
      </Card>
    </main>
  );
}
