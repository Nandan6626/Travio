"use client";

import { useEffect, useRef, useState } from "react";
import { useRouter } from "next/navigation";
import AnswerBox from "@/components/plan/AnswerBox";
import MessageBubble from "@/components/plan/MessageBubble";
import ProgressSteps from "@/components/plan/ProgressSteps";
import Button from "@/components/ui/Button";
import Card from "@/components/ui/Card";
import { generatePlan } from "@/lib/api/plan";
import { buildPlanUrl } from "@/lib/landing";
import { isActiveStatus, originalPrompt, planErrorMessage } from "@/lib/plan";

function buildRetryPrompt(messages) {
  const prompt = originalPrompt(messages);
  const answers = Array.isArray(messages)
    ? messages
        .filter((m) => m && m.role === "user" && m.kind === "answer" && m.content)
        .map((m) => m.content.trim())
    : [];
  const combined = [prompt, ...answers].filter(Boolean).join("\n");
  return combined.slice(0, 2000).trim();
}

export default function ChatPanel({
  session,
  pollTimedOut,
  sendingAnswer,
  onSendAnswer,
  onCheckAgain,
}) {
  const router = useRouter();
  const scrollRef = useRef(null);
  const shouldStickToBottomRef = useRef(true);
  const prevMessageCountRef = useRef(0);

  const [retrying, setRetrying] = useState(false);
  const [retryError, setRetryError] = useState("");

  const messages = Array.isArray(session?.messages) ? session.messages : [];
  const status = session?.status || "PENDING";
  const active = isActiveStatus(status);
  const isNeedsInput = status === "NEEDS_INPUT";
  const isReady = status === "READY";
  const isFailed = status === "FAILED";

  useEffect(() => {
    const el = scrollRef.current;
    if (!el) return;
    if (
      messages.length !== prevMessageCountRef.current &&
      shouldStickToBottomRef.current
    ) {
      const reducedMotion =
        typeof window !== "undefined" &&
        window.matchMedia("(prefers-reduced-motion: reduce)").matches;
      el.scrollTo({
        top: el.scrollHeight,
        behavior: reducedMotion ? "auto" : "smooth",
      });
    }
    prevMessageCountRef.current = messages.length;
  }, [messages.length]);

  function handleScroll() {
    const el = scrollRef.current;
    if (!el) return;
    const distanceFromBottom = el.scrollHeight - el.scrollTop - el.clientHeight;
    shouldStickToBottomRef.current = distanceFromBottom <= 80;
  }

  async function handleTryAgain() {
    if (retrying) return;
    const promptText = buildRetryPrompt(messages);
    if (!promptText) return;

    setRetrying(true);
    setRetryError("");
    try {
      const created = await generatePlan(promptText);
      router.push(`/plan/${created.session_id}`);
    } catch (err) {
      setRetryError(planErrorMessage(err));
      setRetrying(false);
    }
  }

  const editUrl = buildPlanUrl(originalPrompt(messages));

  return (
    <div className="flex h-full min-h-0 flex-col bg-bg">
      <div
        ref={scrollRef}
        onScroll={handleScroll}
        role="log"
        aria-label="Conversation with Travio"
        className="min-h-0 flex-1 space-y-4 overflow-y-auto p-4"
      >
        {messages.map((msg) => (
          <MessageBubble key={msg.id} message={msg} />
        ))}

        {active && <ProgressSteps session={session} />}

        {active && pollTimedOut && (
          <Card className="space-y-3 border-accent/45 bg-surface p-3.5">
            <p className="text-sm font-medium text-text">
              This is taking longer than usual.
            </p>
            <Button
              type="button"
              variant="secondary"
              size="sm"
              onClick={onCheckAgain}
            >
              Check again
            </Button>
          </Card>
        )}

        {isFailed && (
          <Card className="space-y-3 border-danger/40 bg-surface p-4">
            <div className="space-y-1">
              <p className="font-heading text-sm font-bold text-text">
                Couldn&apos;t finish this plan
              </p>
              <p className="text-sm text-[var(--danger-text)]">
                {session?.error_message || "Planning failed."}
              </p>
            </div>

            {retryError && (
              <p role="alert" className="text-xs text-[var(--danger-text)]">
                {retryError}
              </p>
            )}

            <div className="flex flex-wrap gap-2">
              <Button
                type="button"
                variant="primary"
                size="sm"
                loading={retrying}
                disabled={!originalPrompt(messages)}
                onClick={handleTryAgain}
              >
                Try again
              </Button>
              <Button href={editUrl} variant="secondary" size="sm">
                Edit and start over
              </Button>
            </div>
          </Card>
        )}
      </div>

      {(isNeedsInput || isReady) && (
        <AnswerBox
          enabled={isNeedsInput || isReady}
          showChips={isReady}
          placeholder={
            isReady
              ? "Ask Travio to change something… e.g. make day 2 more relaxed"
              : "Type your answer…"
          }
          sending={sendingAnswer}
          onSend={onSendAnswer}
        />
      )}
    </div>
  );
}
