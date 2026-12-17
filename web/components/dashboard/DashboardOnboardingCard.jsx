"use client";

import { useState } from "react";
import { Sparkle } from "@/components/icons/Icons";
import Button from "@/components/ui/Button";
import Card from "@/components/ui/Card";
import { buildSkipCookieValue } from "@/lib/travelStyle";

export default function DashboardOnboardingCard() {
  const [dismissed, setDismissed] = useState(false);

  if (dismissed) return null;

  function handleSkip() {
    document.cookie = buildSkipCookieValue();
    setDismissed(true);
  }

  return (
    <Card className="flex flex-wrap items-center justify-between gap-4 border-primary/35 bg-primary/8 p-5">
      <div className="min-w-0 space-y-1">
        <div className="flex items-center gap-2">
          <Sparkle className="h-4 w-4 text-primary" />
          <h2 className="font-heading text-base font-bold text-text">
            Tell us your travel style (1 minute)
          </h2>
        </div>
        <p className="text-sm text-text-muted">
          Pick your pace, favourite experiences, budget range, and food preferences to personalize every itinerary.
        </p>
      </div>

      <div className="flex flex-wrap items-center gap-2">
        <Button type="button" variant="ghost" size="sm" onClick={handleSkip}>
          Skip for now
        </Button>
        <Button href="/onboarding?next=/dashboard" size="sm">
          Take quick quiz
        </Button>
      </div>
    </Card>
  );
}
