"use client";

import { useState } from "react";
import { useRouter } from "next/navigation";
import { useToast } from "@/components/feedback/ToastProvider";
import QuizProgress from "@/components/onboarding/QuizProgress";
import QuizStep from "@/components/onboarding/QuizStep";
import QuizSummary from "@/components/onboarding/QuizSummary";
import Button from "@/components/ui/Button";
import Card from "@/components/ui/Card";
import { toFriendlyMessage } from "@/lib/api/errors";
import { putTravelProfile } from "@/lib/api/travelProfile";
import {
  buildPutBody,
  buildSkipCookieValue,
  profileToAnswers,
  QUESTIONS,
  validateAnswers,
} from "@/lib/travelStyle";

export default function QuizClient({ initialProfile = null, nextPath = "" }) {
  const router = useRouter();
  const { showToast } = useToast();

  const [stepIndex, setStepIndex] = useState(0);
  const [answers, setAnswers] = useState(() => profileToAnswers(initialProfile));
  const [limitMessage, setLimitMessage] = useState("");
  const [saving, setSaving] = useState(false);
  const [saveError, setSaveError] = useState("");

  const isReview = stepIndex >= QUESTIONS.length;
  const currentQuestion = QUESTIONS[stepIndex] || null;
  const stepCheck = currentQuestion
    ? validateAnswers(currentQuestion.id, answers)
    : { valid: true, error: "" };

  function handleSelectSingle(questionId, optionId) {
    setLimitMessage("");
    setAnswers((prev) => ({ ...prev, [questionId]: optionId }));
  }

  function handleToggleMulti(question, optionId) {
    setLimitMessage("");
    setAnswers((prev) => {
      const current = Array.isArray(prev[question.id]) ? prev[question.id] : [];
      if (current.includes(optionId)) {
        return {
          ...prev,
          [question.id]: current.filter((item) => item !== optionId),
        };
      }
      if (current.length >= question.max) {
        setLimitMessage(`You can pick up to ${question.max} options.`);
        return prev;
      }
      return { ...prev, [question.id]: [...current, optionId] };
    });
  }

  function handleSkip() {
    document.cookie = buildSkipCookieValue();
    router.replace(nextPath || "/dashboard");
    router.refresh();
  }

  async function handleSave() {
    setSaving(true);
    setSaveError("");
    try {
      await putTravelProfile(buildPutBody(answers));
      showToast({
        type: "success",
        message: "Saved. Your next plans will use this.",
      });
      router.replace(nextPath || "/plan");
      router.refresh();
    } catch (err) {
      const msg = toFriendlyMessage(err);
      setSaveError(msg);
      showToast({ type: "error", message: msg });
    } finally {
      setSaving(false);
    }
  }

  return (
    <Card className="mx-auto max-w-2xl space-y-6 p-5 sm:p-7">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <p className="font-heading text-xs font-bold uppercase tracking-wide text-primary">
          {initialProfile ? "Update travel style" : "Personalize Travio"}
        </p>
        <button
          type="button"
          onClick={handleSkip}
          className="cursor-pointer rounded-input px-2 py-1 font-heading text-xs font-semibold text-text-muted hover:text-text"
        >
          Skip for now
        </button>
      </div>

      {!isReview ? (
        <>
          <QuizProgress step={stepIndex + 1} total={QUESTIONS.length} />

          <QuizStep
            question={currentQuestion}
            value={answers[currentQuestion.id]}
            limitMessage={limitMessage}
            onSelectSingle={handleSelectSingle}
            onToggleMulti={handleToggleMulti}
          />

          <div className="flex items-center justify-between gap-3 border-t border-border pt-4">
            <Button
              type="button"
              variant="secondary"
              disabled={stepIndex === 0}
              onClick={() => {
                setLimitMessage("");
                setStepIndex((idx) => Math.max(0, idx - 1));
              }}
            >
              Back
            </Button>

            <Button
              type="button"
              disabled={!stepCheck.valid}
              onClick={() => {
                setLimitMessage("");
                setStepIndex((idx) => idx + 1);
              }}
            >
              {stepIndex === QUESTIONS.length - 1 ? "Review answers" : "Next"}
            </Button>
          </div>
        </>
      ) : (
        <QuizSummary
          answers={answers}
          saving={saving}
          saveError={saveError}
          onEditStep={(idx) => {
            setLimitMessage("");
            setStepIndex(idx);
          }}
          onBack={() => setStepIndex(QUESTIONS.length - 1)}
          onSave={handleSave}
        />
      )}
    </Card>
  );
}
