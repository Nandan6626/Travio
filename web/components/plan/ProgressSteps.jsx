"use client";

import { useEffect, useState } from "react";
import { Check, Close } from "@/components/icons/Icons";
import Card from "@/components/ui/Card";
import Spinner from "@/components/ui/Spinner";
import { cn } from "@/lib/cn";
import { formatElapsed, isActiveStatus, stepStates } from "@/lib/plan";

export default function ProgressSteps({ session }) {
  const active = isActiveStatus(session?.status);
  const steps = stepStates(session);
  const [elapsedSec, setElapsedSec] = useState(0);

  useEffect(() => {
    if (!active) return;

    const anchorMs = session?.updated_at
      ? Math.min(Date.now(), Date.parse(session.created_at) || Date.now())
      : Date.now();

    const sync = () => {
      setElapsedSec(Math.max(0, Math.floor((Date.now() - anchorMs) / 1000)));
    };

    const startTimer = setTimeout(sync, 0);
    const interval = setInterval(sync, 1000);
    return () => {
      clearTimeout(startTimer);
      clearInterval(interval);
    };
  }, [active, session?.created_at, session?.updated_at]);

  return (
    <Card className="space-y-3 border-border bg-surface p-3.5">
      <div className="flex items-center justify-between gap-2">
        <p className="font-heading text-xs font-bold uppercase tracking-wide text-text-muted">
          Building your itinerary
        </p>
        <span className="font-heading text-xs font-semibold tabular-nums text-text-muted">
          {formatElapsed(elapsedSec)}
        </span>
      </div>

      <ol className="space-y-2">
        {steps.map((step) => (
          <li key={step.key} className="flex items-center gap-2.5 text-sm">
            {step.state === "done" && (
              <span className="flex h-5 w-5 shrink-0 items-center justify-center rounded-full bg-success/15 text-[var(--success-text)]">
                <Check className="h-3.5 w-3.5" />
              </span>
            )}
            {step.state === "active" && (
              <span className="flex h-5 w-5 shrink-0 items-center justify-center">
                <Spinner size="sm" />
              </span>
            )}
            {step.state === "waiting" && (
              <span
                aria-hidden="true"
                className="flex h-5 w-5 shrink-0 items-center justify-center"
              >
                <span className="h-3 w-3 rounded-full border border-border" />
              </span>
            )}
            {step.state === "failed" && (
              <span className="flex h-5 w-5 shrink-0 items-center justify-center rounded-full bg-danger/15 text-[var(--danger-text)]">
                <Close className="h-3.5 w-3.5" />
              </span>
            )}

            <span
              className={cn(
                step.state === "active" && "font-medium text-text",
                step.state === "done" && "text-text-muted",
                step.state === "waiting" && "text-text-muted/75",
                step.state === "failed" && "font-medium text-[var(--danger-text)]"
              )}
            >
              {step.label}
            </span>
          </li>
        ))}
      </ol>

      <p className="text-xs text-text-muted">
        Usually takes 20–90 seconds. You can leave this page; we&apos;ll keep working.
      </p>
    </Card>
  );
}
