"use client";

import { useCallback } from "react";
import useSWR from "swr";
import { useToast } from "@/components/feedback/ToastProvider";
import { getSocialSummary, unvoteStop, voteStop } from "@/lib/api/social";

export function useTripSocial(tripId) {
  const { showToast } = useToast();
  const key = tripId ? ["trip-social", tripId] : null;

  const { data, error, mutate } = useSWR(
    key,
    () => getSocialSummary(tripId),
    {
      refreshInterval: 10000,
      revalidateOnFocus: true,
      revalidateOnReconnect: true,
    }
  );

  const toggleVote = useCallback(
    async (itemId) => {
      if (!tripId || !itemId) return;
      const prevSummary = data || {
        comment_counts: { general: 0 },
        votes: {},
        latest_activity_at: null,
      };
      const existing = prevSummary.votes?.[itemId] || {
        count: 0,
        mine: false,
        voters: [],
      };
      const nextMine = !existing.mine;
      const nextCount = Math.max(0, existing.count + (nextMine ? 1 : -1));
      const optimisticSummary = {
        ...prevSummary,
        votes: {
          ...(prevSummary.votes || {}),
          [itemId]: {
            ...existing,
            mine: nextMine,
            count: nextCount,
          },
        },
      };

      await mutate(optimisticSummary, { revalidate: false });
      try {
        const updatedVote = nextMine
          ? await voteStop(tripId, itemId)
          : await unvoteStop(tripId, itemId);

        await mutate(
          (current) => {
            const base = current || prevSummary;
            const nextVotes = { ...(base.votes || {}) };
            if (updatedVote.count > 0) {
              nextVotes[itemId] = {
                count: updatedVote.count,
                mine: updatedVote.mine,
                voters: updatedVote.voters,
              };
            } else {
              delete nextVotes[itemId];
            }
            return {
              ...base,
              votes: nextVotes,
            };
          },
          { revalidate: false }
        );
      } catch {
        await mutate(prevSummary, { revalidate: false });
        showToast({
          type: "error",
          message: "Couldn't save your like. Try again.",
        });
      }
    },
    [data, mutate, showToast, tripId]
  );

  return {
    summary: data || null,
    error,
    mutateSocial: mutate,
    toggleVote,
  };
}
