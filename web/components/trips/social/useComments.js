"use client";

import { useCallback, useMemo, useState } from "react";
import useSWR from "swr";
import { useToast } from "@/components/feedback/ToastProvider";
import { toFriendlyMessage } from "@/lib/api/errors";
import {
  addComment,
  deleteComment,
  editComment,
  listComments,
} from "@/lib/api/social";
import { mergeOptimistic } from "@/lib/social";

export function useComments(tripId, dayId = "general", { enabled = true, onAfterChange } = {}) {
  const { showToast } = useToast();
  const threadKey = dayId || "general";
  const swrKey = enabled && tripId ? ["trip-comments", tripId, threadKey] : null;

  const { data, error, isLoading, mutate } = useSWR(
    swrKey,
    () => listComments(tripId, { dayId: threadKey }),
    {
      refreshInterval: enabled ? 10000 : 0,
      revalidateOnFocus: enabled,
      revalidateOnReconnect: true,
    }
  );

  const [olderState, setOlderState] = useState({
    key: "",
    items: [],
    hasMore: null,
    loadingOlder: false,
  });
  const [pending, setPending] = useState([]);

  const scopeKey = `${tripId}:${threadKey}`;
  const olderItems = useMemo(
    () => (olderState.key === scopeKey ? olderState.items : []),
    [olderState.items, olderState.key, scopeKey]
  );

  const combinedServer = useMemo(() => {
    const serverItems = data?.items || [];
    if (olderItems.length === 0) return serverItems;
    const seen = new Set(serverItems.map((i) => i.id));
    const prefix = olderItems.filter((i) => !seen.has(i.id));
    return [...prefix, ...serverItems];
  }, [data?.items, olderItems]);

  const comments = useMemo(
    () => mergeOptimistic(combinedServer, pending),
    [combinedServer, pending]
  );

  const hasMore =
    olderState.key === scopeKey && olderState.hasMore !== null
      ? olderState.hasMore
      : Boolean(data?.has_more);

  const loadOlder = useCallback(async () => {
    const oldest = combinedServer[0]?.created_at;
    if (!oldest || olderState.loadingOlder) return;
    setOlderState((prev) => ({
      key: scopeKey,
      items: prev.key === scopeKey ? prev.items : [],
      hasMore: prev.key === scopeKey ? prev.hasMore : null,
      loadingOlder: true,
    }));
    try {
      const res = await listComments(tripId, {
        dayId: threadKey,
        before: oldest,
      });
      const prevOlder = olderState.key === scopeKey ? olderState.items : [];
      const seen = new Set(prevOlder.map((i) => i.id));
      const nextPrefix = (res.items || []).filter((i) => !seen.has(i.id));
      setOlderState({
        key: scopeKey,
        items: [...nextPrefix, ...prevOlder],
        hasMore: Boolean(res.has_more),
        loadingOlder: false,
      });
    } catch (err) {
      setOlderState((prev) => ({ ...prev, loadingOlder: false }));
      showToast({ type: "error", message: toFriendlyMessage(err) });
    }
  }, [combinedServer, olderState.items, olderState.key, olderState.loadingOlder, scopeKey, showToast, threadKey, tripId]);

  const postComment = useCallback(
    async (rawBody) => {
      const trimmed = rawBody.trim();
      const clientId = `tmp-${Date.now()}-${Math.random().toString(36).slice(2, 8)}`;
      const optimisticRow = {
        id: clientId,
        client_id: clientId,
        day_id: threadKey === "general" ? null : threadKey,
        author: { user_id: "me", display_name: "You", avatar_url: null },
        body: trimmed,
        created_at: new Date().toISOString(),
        edited_at: null,
        deleted: false,
        is_mine: true,
        can_edit: false,
        can_delete: false,
        pending: true,
      };
      setPending((prev) => [...prev, optimisticRow]);
      try {
        const created = await addComment(tripId, {
          dayId: threadKey,
          body: trimmed,
        });
        setPending((prev) => prev.filter((p) => p.client_id !== clientId));
        await mutate(
          (prev) => ({
            ...(prev || { has_more: false }),
            items: [...(prev?.items || []).filter((i) => i.id !== created.id), created],
          }),
          { revalidate: false }
        );
        onAfterChange?.();
        return created;
      } catch (err) {
        setPending((prev) => prev.filter((p) => p.client_id !== clientId));
        throw err;
      }
    },
    [mutate, onAfterChange, threadKey, tripId]
  );

  const patchComment = useCallback(
    async (commentId, body) => {
      const updated = await editComment(tripId, commentId, body);
      await mutate(
        (prev) => ({
          ...(prev || { has_more: false }),
          items: (prev?.items || []).map((c) => (c.id === commentId ? updated : c)),
        }),
        { revalidate: false }
      );
      onAfterChange?.();
      return updated;
    },
    [mutate, onAfterChange, tripId]
  );

  const removeComment = useCallback(
    async (commentId) => {
      await deleteComment(tripId, commentId);
      await mutate(
        (prev) => ({
          ...(prev || { has_more: false }),
          items: (prev?.items || []).map((c) =>
            c.id === commentId
              ? { ...c, body: "", deleted: true, can_edit: false, can_delete: false }
              : c
          ),
        }),
        { revalidate: false }
      );
      onAfterChange?.();
    },
    [mutate, onAfterChange, tripId]
  );

  return {
    comments,
    hasMore,
    loadingOlder: olderState.key === scopeKey && olderState.loadingOlder,
    isLoading,
    error,
    mutateComments: mutate,
    loadOlder,
    postComment,
    patchComment,
    removeComment,
  };
}
