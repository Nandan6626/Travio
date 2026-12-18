"use client";

import { useEffect, useState } from "react";
import useSWR from "swr";
import ErrorState from "@/components/feedback/ErrorState";
import { useToast } from "@/components/feedback/ToastProvider";
import InviteDialog from "@/components/trips/people/InviteDialog";
import InviteList from "@/components/trips/people/InviteList";
import LeaveTripDialog from "@/components/trips/people/LeaveTripDialog";
import MemberRow from "@/components/trips/people/MemberRow";
import PublicLinkSection from "@/components/trips/people/PublicLinkSection";
import CommentThread from "@/components/trips/social/CommentThread";
import Button from "@/components/ui/Button";
import Spinner from "@/components/ui/Spinner";
import { listInvites, revokeInvite } from "@/lib/api/invites";
import {
  changeMemberRole,
  listMembers,
  removeOrLeaveMember,
} from "@/lib/api/members";
import { inviteErrorMessage } from "@/lib/invite";
import { canManage } from "@/lib/permissions";

export default function PeopleTab({
  trip,
  socialSummary = null,
  onTripMutated,
  onSocialChanged,
}) {
  const { showToast } = useToast();
  const isOwner = canManage(trip?.my_role);

  const [nowMs, setNowMs] = useState(null);
  useEffect(() => {
    const t = setTimeout(() => setNowMs(Date.now()), 0);
    const interval = setInterval(() => setNowMs(Date.now()), 60000);
    return () => {
      clearTimeout(t);
      clearInterval(interval);
    };
  }, []);

  const {
    data: membersData,
    error: membersError,
    isLoading: membersLoading,
    mutate: mutateMembers,
  } = useSWR(trip?.id ? `/trips/${trip.id}/members` : null, () =>
    listMembers(trip.id)
  );

  const {
    data: invitesData,
    error: invitesError,
    isLoading: invitesLoading,
    mutate: mutateInvites,
  } = useSWR(
    trip?.id && isOwner ? `/trips/${trip.id}/invites` : null,
    () => listInvites(trip.id)
  );

  const [inviteDialogOpen, setInviteDialogOpen] = useState(false);
  const [busyMemberId, setBusyMemberId] = useState("");
  const [revokingId, setRevokingId] = useState("");
  const [leaveMember, setLeaveMember] = useState(null);

  const members = membersData?.items || [];
  const invites = invitesData?.items || [];

  async function handleChangeRole(userId, nextRole) {
    setBusyMemberId(userId);
    try {
      await changeMemberRole(trip.id, userId, nextRole);
      await Promise.all([mutateMembers(), onTripMutated?.()]);
      showToast({ type: "success", message: "Member role updated." });
    } catch (err) {
      showToast({ type: "error", message: inviteErrorMessage(err) });
    } finally {
      setBusyMemberId("");
    }
  }

  async function handleRemoveMember(userId) {
    setBusyMemberId(userId);
    try {
      await removeOrLeaveMember(trip.id, userId);
      await Promise.all([mutateMembers(), onTripMutated?.()]);
      showToast({ type: "info", message: "Removed member from trip." });
    } catch (err) {
      showToast({ type: "error", message: inviteErrorMessage(err) });
    } finally {
      setBusyMemberId("");
    }
  }

  async function handleRevokeInvite(inviteId) {
    setRevokingId(inviteId);
    try {
      await revokeInvite(trip.id, inviteId);
      await mutateInvites();
      showToast({ type: "info", message: "Invite link turned off." });
    } catch (err) {
      showToast({ type: "error", message: inviteErrorMessage(err) });
    } finally {
      setRevokingId("");
    }
  }

  return (
    <div className="mx-auto max-w-2xl space-y-8 p-4 md:p-6">
      <section aria-labelledby="people-heading" className="space-y-4">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div>
            <h2
              id="people-heading"
              className="font-heading text-xl font-extrabold text-text"
            >
              People on this trip
            </h2>
            <p className="mt-0.5 text-sm text-text-muted">
              {isOwner
                ? "Invite friends with a link or adjust what each person can change."
                : "Everyone collaborating on or viewing this itinerary."}
            </p>
          </div>

          {isOwner && (
            <Button
              type="button"
              variant="primary"
              size="md"
              onClick={() => setInviteDialogOpen(true)}
            >
              Invite people
            </Button>
          )}
        </div>

        {membersLoading && members.length === 0 ? (
          <div className="flex items-center gap-2 py-6 text-sm text-text-muted">
            <Spinner size="sm" label="Loading members" />
            <span>Loading members…</span>
          </div>
        ) : membersError ? (
          <ErrorState
            title="Could not load members"
            message={inviteErrorMessage(membersError)}
            onRetry={() => mutateMembers()}
          />
        ) : (
          <div className="space-y-2.5">
            {members.map((member) => (
              <MemberRow
                key={member.user_id}
                member={member}
                myRole={trip?.my_role}
                busy={busyMemberId === member.user_id}
                onChangeRole={handleChangeRole}
                onRemove={handleRemoveMember}
                onRequestLeave={(m) => setLeaveMember(m)}
              />
            ))}
          </div>
        )}
      </section>

      {isOwner && (
        <section aria-labelledby="invites-heading" className="space-y-3">
          <h3
            id="invites-heading"
            className="font-heading text-base font-extrabold text-text"
          >
            Invite links
          </h3>

          {invitesLoading && invites.length === 0 ? (
            <div className="flex items-center gap-2 py-4 text-sm text-text-muted">
              <Spinner size="sm" label="Loading invites" />
              <span>Loading invites…</span>
            </div>
          ) : invitesError ? (
            <ErrorState
              title="Could not load invites"
              message={inviteErrorMessage(invitesError)}
              onRetry={() => mutateInvites()}
            />
          ) : (
            <InviteList
              invites={invites}
              nowMs={nowMs}
              revokingId={revokingId}
              onRevoke={handleRevokeInvite}
            />
          )}
        </section>
      )}

      <PublicLinkSection tripId={trip.id} isOwner={isOwner} />

      <section aria-labelledby="trip-chat-heading" className="space-y-3">
        <div className="flex items-baseline justify-between gap-2">
          <h3
            id="trip-chat-heading"
            className="font-heading text-base font-extrabold text-text"
          >
            Trip chat
            {Number(socialSummary?.comment_counts?.general) > 0 && (
              <span className="ml-2 text-xs font-semibold text-text-muted">
                ({socialSummary.comment_counts.general})
              </span>
            )}
          </h3>
          <span className="text-xs text-text-muted">
            Updates every 10 seconds
          </span>
        </div>

        <CommentThread
          tripId={trip.id}
          dayId="general"
          pollEnabled={true}
          maxHeightClass="max-h-[360px]"
          emptyText="No messages in trip chat yet. Say hi or share travel notes."
          onAfterChange={onSocialChanged}
        />
      </section>

      <InviteDialog
        open={inviteDialogOpen}
        tripId={trip.id}
        tripTitle={trip.title}
        onCreated={() => mutateInvites()}
        onClose={() => setInviteDialogOpen(false)}
      />

      <LeaveTripDialog
        open={Boolean(leaveMember)}
        tripId={trip.id}
        userId={leaveMember?.user_id}
        tripTitle={trip.title}
        onClose={() => setLeaveMember(null)}
      />
    </div>
  );
}
