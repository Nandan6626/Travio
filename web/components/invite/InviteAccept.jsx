"use client";

import Link from "next/link";
import { useEffect, useState } from "react";
import { useRouter } from "next/navigation";
import { useToast } from "@/components/feedback/ToastProvider";
import Badge from "@/components/ui/Badge";
import Button from "@/components/ui/Button";
import Card from "@/components/ui/Card";
import Spinner from "@/components/ui/Spinner";
import { formatTripDates } from "@/lib/itinerary";
import { acceptInvite, previewInvite } from "@/lib/api/invites";
import { inviteErrorMessage } from "@/lib/invite";
import { roleLabel } from "@/lib/permissions";
import { peopleLabel } from "@/lib/trips";

function inviteActionPhrase(role) {
  return role === "EDITOR" ? "edit" : "view";
}

export default function InviteAccept({ token }) {
  const router = useRouter();
  const { showToast } = useToast();

  const [state, setState] = useState({
    loading: true,
    preview: null,
    error: null,
  });
  const [joining, setJoining] = useState(false);
  const [joinError, setJoinError] = useState(null);

  useEffect(() => {
    let cancelled = false;
    previewInvite(token)
      .then((preview) => {
        if (!cancelled) {
          setState({ loading: false, preview, error: null });
        }
      })
      .catch((err) => {
        if (!cancelled) {
          setState({ loading: false, preview: null, error: err });
        }
      });
    return () => {
      cancelled = true;
    };
  }, [token]);

  async function handleJoin() {
    if (joining || !state.preview) return;
    setJoining(true);
    setJoinError(null);
    try {
      const res = await acceptInvite(token);
      if (res.already_member) {
        router.replace(`/trips/${res.trip_id}`);
        return;
      }
      showToast({
        type: "success",
        message: `You joined ${state.preview.trip_title}`,
      });
      router.replace(`/trips/${res.trip_id}`);
    } catch (err) {
      setJoinError(err);
      setJoining(false);
    }
  }

  if (state.loading) {
    return (
      <div className="mx-auto flex max-w-md flex-col items-center gap-3 py-16 text-center">
        <Spinner size="lg" label="Checking invite link" />
        <p className="text-sm text-text-muted">Checking your invite link…</p>
      </div>
    );
  }

  const activeError = joinError || state.error;
  if (activeError || !state.preview) {
    return (
      <div className="mx-auto max-w-md py-12">
        <Card className="space-y-4 border-border bg-surface p-6 text-center">
          <h1 className="font-heading text-xl font-extrabold text-text">
            Invite unavailable
          </h1>
          <p className="text-sm leading-relaxed text-text-muted">
            {inviteErrorMessage(activeError)}
          </p>
          <div className="pt-1">
            <Link
              href="/trips"
              className="inline-flex min-h-[44px] items-center justify-center rounded-card border border-border bg-bg px-5 py-2.5 font-heading text-sm font-semibold text-text hover:border-accent"
            >
              Go to my trips
            </Link>
          </div>
        </Card>
      </div>
    );
  }

  const preview = state.preview;
  const dateText = formatTripDates(preview.start_date);
  const rolePhrase = inviteActionPhrase(preview.role);

  return (
    <div className="mx-auto max-w-md py-10">
      <Card className="space-y-5 border-border bg-surface p-6">
        <div className="space-y-2">
          <Badge tone={preview.role === "EDITOR" ? "info" : "neutral"}>
            {roleLabel(preview.role)}
          </Badge>
          <h1 className="font-heading text-xl font-extrabold leading-snug text-text">
            {preview.invited_by} invited you to {rolePhrase}{" "}
            &ldquo;{preview.trip_title}&rdquo;
          </h1>
        </div>

        <dl className="space-y-2 rounded-card border border-border/80 bg-bg p-4 text-sm">
          {preview.city && (
            <div className="flex items-center justify-between gap-2">
              <dt className="text-text-muted">Destination</dt>
              <dd className="font-semibold text-text">{preview.city}</dd>
            </div>
          )}
          <div className="flex items-center justify-between gap-2">
            <dt className="text-text-muted">Dates</dt>
            <dd className="font-medium text-text">{dateText}</dd>
          </div>
          <div className="flex items-center justify-between gap-2">
            <dt className="text-text-muted">Group size</dt>
            <dd className="font-medium text-text">
              {peopleLabel(preview.member_count)}
            </dd>
          </div>
        </dl>

        {preview.already_member && preview.trip_id ? (
          <div className="space-y-3">
            <p className="text-sm font-medium text-[var(--success-text)]">
              You&apos;re already in this trip ({roleLabel(preview.your_role)}).
            </p>
            <Link
              href={`/trips/${preview.trip_id}`}
              className="inline-flex min-h-[44px] w-full items-center justify-center rounded-card bg-accent px-5 py-2.5 font-heading text-sm font-semibold text-white hover:bg-accent-hover"
            >
              Open trip
            </Link>
          </div>
        ) : (
          <div className="space-y-2.5">
            <Button
              type="button"
              variant="primary"
              size="lg"
              loading={joining}
              onClick={handleJoin}
              className="w-full"
            >
              Join trip
            </Button>
            <div className="text-center">
              <Link
                href="/trips"
                className="inline-flex min-h-[36px] items-center text-xs font-medium text-text-muted hover:text-text"
              >
                Maybe later
              </Link>
            </div>
          </div>
        )}
      </Card>
    </div>
  );
}
