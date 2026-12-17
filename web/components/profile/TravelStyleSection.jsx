"use client";

import { useId, useRef, useState } from "react";
import { useRouter } from "next/navigation";
import { useToast } from "@/components/feedback/ToastProvider";
import Badge from "@/components/ui/Badge";
import Button from "@/components/ui/Button";
import Card from "@/components/ui/Card";
import { toFriendlyMessage } from "@/lib/api/errors";
import { deleteTravelProfile } from "@/lib/api/travelProfile";
import { optionLabel, QUESTIONS, summaryLabel } from "@/lib/travelStyle";

export default function TravelStyleSection({ initialProfile = null }) {
  const router = useRouter();
  const { showToast } = useToast();
  const dialogRef = useRef(null);
  const dialogTitleId = useId();

  const [profile, setProfile] = useState(initialProfile);
  const [resetting, setResetting] = useState(false);

  async function handleConfirmReset() {
    setResetting(true);
    try {
      await deleteTravelProfile();
      dialogRef.current?.close();
      setProfile(null);
      showToast({ type: "success", message: "Travel style cleared" });
      router.refresh();
    } catch (err) {
      showToast({ type: "error", message: toFriendlyMessage(err) });
    } finally {
      setResetting(false);
    }
  }

  return (
    <Card className="max-w-xl space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div>
          <h2 className="font-heading text-lg font-bold text-text">
            Your travel style
          </h2>
          {profile ? (
            <p className="text-xs font-medium text-[var(--success-text)]">
              {summaryLabel(profile)}
            </p>
          ) : (
            <p className="text-xs text-text-muted">
              Not set yet — take our 1-minute quiz to personalize your plans.
            </p>
          )}
        </div>

        <div className="flex items-center gap-2">
          {profile ? (
            <>
              <Button href="/onboarding?next=/profile" size="sm" variant="secondary">
                Edit
              </Button>
              <Button
                type="button"
                size="sm"
                variant="ghost"
                onClick={() => dialogRef.current?.showModal()}
              >
                Reset
              </Button>
            </>
          ) : (
            <Button href="/onboarding?next=/profile" size="sm">
              Take the quiz
            </Button>
          )}
        </div>
      </div>

      {profile && (
        <dl className="grid grid-cols-1 gap-3 border-t border-border/70 pt-3 sm:grid-cols-2">
          {QUESTIONS.map((q) => {
            const raw = profile[q.id];
            const labels =
              q.type === "multi"
                ? Array.isArray(raw) && raw.length > 0
                  ? raw.map((id) => optionLabel(q.id, id))
                  : ["None"]
                : [optionLabel(q.id, raw)];

            return (
              <div key={q.id} className="space-y-1">
                <dt className="font-heading text-xs font-semibold text-text-muted">
                  {q.title}
                </dt>
                <dd className="flex flex-wrap gap-1.5">
                  {labels.map((lbl) => (
                    <Badge key={lbl} tone="neutral">
                      {lbl}
                    </Badge>
                  ))}
                </dd>
              </div>
            );
          })}
        </dl>
      )}

      <dialog
        ref={dialogRef}
        aria-labelledby={dialogTitleId}
        className="m-auto w-full max-w-sm rounded-card border border-border bg-surface p-5 text-text shadow-xl backdrop:bg-black/50"
      >
        <h3 id={dialogTitleId} className="font-heading text-base font-bold">
          Reset your travel style?
        </h3>
        <p className="mt-2 text-sm text-text-muted">
          This clears your saved preferences so you can take the quiz again later. Existing plans will not change.
        </p>
        <div className="mt-4 flex justify-end gap-2">
          <Button
            type="button"
            variant="ghost"
            size="sm"
            disabled={resetting}
            onClick={() => dialogRef.current?.close()}
          >
            Cancel
          </Button>
          <Button
            type="button"
            variant="danger"
            size="sm"
            loading={resetting}
            onClick={handleConfirmReset}
          >
            Reset travel style
          </Button>
        </div>
      </dialog>
    </Card>
  );
}
