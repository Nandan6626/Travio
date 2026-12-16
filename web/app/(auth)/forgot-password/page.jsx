"use client";

import { useState } from "react";
import Link from "next/link";
import Button from "@/components/ui/Button";
import Input from "@/components/ui/Input";
import { createClient, isSupabaseConfigured } from "@/lib/supabase/client";

function isValidEmail(email) {
  return /^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(email);
}

export default function ForgotPasswordPage() {
  const [email, setEmail] = useState("");
  const [error, setError] = useState("");
  const [sent, setSent] = useState(false);
  const [loading, setLoading] = useState(false);

  if (!isSupabaseConfigured()) {
    return (
      <div className="space-y-4">
        <h1 className="text-2xl font-extrabold tracking-tight text-text">
          Reset password
        </h1>
        <p role="alert" className="text-sm font-medium text-[var(--danger-text)]">
          Login is not configured yet
        </p>
        <Button href="/login" variant="secondary" size="md" className="w-full">
          Back to log in
        </Button>
      </div>
    );
  }

  async function handleSubmit(event) {
    event.preventDefault();
    setError("");

    const trimmedEmail = email.trim();
    if (!isValidEmail(trimmedEmail)) {
      setError("Enter a valid email");
      return;
    }

    const supabase = createClient();
    if (!supabase) {
      setError("Login is not configured yet");
      return;
    }

    setLoading(true);
    try {
      const siteUrl =
        process.env.NEXT_PUBLIC_SITE_URL || window.location.origin;
      await supabase.auth.resetPasswordForEmail(trimmedEmail, {
        redirectTo: `${siteUrl}/auth/callback?next=/auth/reset-password`,
      });
      // Always show the same confirmation message so account existence is never revealed.
      setSent(true);
    } finally {
      setLoading(false);
    }
  }

  return (
    <div className="space-y-5">
      <div className="space-y-1">
        <h1 className="text-2xl font-extrabold tracking-tight text-text">
          Forgot your password?
        </h1>
        <p className="text-sm text-text-muted">
          Enter your email and we will send a reset link.
        </p>
      </div>

      {error && (
        <div
          role="alert"
          className="rounded-card border border-danger/40 bg-danger/10 px-3.5 py-2.5 text-sm font-medium text-[var(--danger-text)]"
        >
          {error}
        </div>
      )}

      {sent ? (
        <div
          role="status"
          className="rounded-card border border-success/40 bg-success/10 px-3.5 py-2.5 text-sm font-medium text-[var(--success-text)]"
        >
          If that email exists, we sent a link
        </div>
      ) : (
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
          <Button
            type="submit"
            variant="primary"
            size="md"
            loading={loading}
            className="w-full"
          >
            Send reset link
          </Button>
        </form>
      )}

      <p className="text-center text-sm text-text-muted">
        <Link
          href="/login"
          className="font-medium text-[var(--success-text)] underline-offset-4 hover:underline"
        >
          Back to log in
        </Link>
      </p>
    </div>
  );
}
