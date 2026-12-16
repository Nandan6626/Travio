"use client";

import { useState } from "react";
import Button from "@/components/ui/Button";
import { createClient } from "@/lib/supabase/client";

export default function GoogleButton({ onError }) {
  const [loading, setLoading] = useState(false);

  if (process.env.NEXT_PUBLIC_ENABLE_GOOGLE !== "true") {
    return null;
  }

  async function handleGoogleSignIn() {
    const supabase = createClient();
    if (!supabase) {
      onError?.("Login is not configured yet");
      return;
    }

    setLoading(true);
    const siteUrl =
      process.env.NEXT_PUBLIC_SITE_URL || window.location.origin;

    const { error } = await supabase.auth.signInWithOAuth({
      provider: "google",
      options: {
        redirectTo: `${siteUrl}/auth/callback?next=/dashboard`,
      },
    });

    if (error) {
      setLoading(false);
      onError?.("Could not start Google sign-in. Please try again.");
    }
  }

  return (
    <Button
      variant="secondary"
      size="md"
      loading={loading}
      onClick={handleGoogleSignIn}
      className="w-full"
    >
      Continue with Google
    </Button>
  );
}
