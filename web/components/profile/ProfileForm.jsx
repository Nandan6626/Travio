"use client";

import { useId, useState } from "react";
import { useRouter } from "next/navigation";
import Button from "@/components/ui/Button";
import Input from "@/components/ui/Input";
import { useToast } from "@/components/feedback/ToastProvider";
import { ApiError, toFriendlyMessage } from "@/lib/api/errors";
import { updateMe } from "@/lib/api/profile";

const CURRENCIES = [
  { code: "INR", label: "INR — Indian rupee" },
  { code: "USD", label: "USD — US dollar" },
  { code: "EUR", label: "EUR — Euro" },
  { code: "GBP", label: "GBP — British pound" },
  { code: "AED", label: "AED — UAE dirham" },
  { code: "SGD", label: "SGD — Singapore dollar" },
  { code: "AUD", label: "AUD — Australian dollar" },
  { code: "CAD", label: "CAD — Canadian dollar" },
  { code: "JPY", label: "JPY — Japanese yen" },
];

export default function ProfileForm({ profile }) {
  const router = useRouter();
  const currencyId = useId();
  const { showToast } = useToast();

  const [savedValues, setSavedValues] = useState({
    display_name: profile?.display_name || "",
    home_city: profile?.home_city || "",
    currency: profile?.currency || "INR",
  });

  const [displayName, setDisplayName] = useState(savedValues.display_name);
  const [homeCity, setHomeCity] = useState(savedValues.home_city);
  const [currency, setCurrency] = useState(savedValues.currency);
  const [fieldErrors, setFieldErrors] = useState({});
  const [loading, setLoading] = useState(false);

  const hasChanges =
    displayName !== savedValues.display_name ||
    homeCity !== savedValues.home_city ||
    currency !== savedValues.currency;

  async function handleSubmit(event) {
    event.preventDefault();
    if (!hasChanges) return;

    setFieldErrors({});
    const updates = {};
    if (displayName !== savedValues.display_name) {
      updates.display_name = displayName;
    }
    if (homeCity !== savedValues.home_city) {
      updates.home_city = homeCity;
    }
    if (currency !== savedValues.currency) {
      updates.currency = currency;
    }

    setLoading(true);
    try {
      const updated = await updateMe(updates);
      const nextSaved = {
        display_name: updated?.display_name || "",
        home_city: updated?.home_city || "",
        currency: updated?.currency || "INR",
      };
      setSavedValues(nextSaved);
      setDisplayName(nextSaved.display_name);
      setHomeCity(nextSaved.home_city);
      setCurrency(nextSaved.currency);
      showToast({ type: "success", message: "Profile saved" });
      router.refresh();
    } catch (error) {
      if (error instanceof ApiError && error.status === 422 && Array.isArray(error.details)) {
        const mapped = {};
        for (const item of error.details) {
          if (item?.field && item?.message && !mapped[item.field]) {
            mapped[item.field] = item.message;
          }
        }
        if (Object.keys(mapped).length > 0) {
          setFieldErrors(mapped);
          return;
        }
      }
      showToast({ type: "error", message: toFriendlyMessage(error) });
    } finally {
      setLoading(false);
    }
  }

  return (
    <form onSubmit={handleSubmit} noValidate className="space-y-4">
      <div className="space-y-1 rounded-card border border-border bg-bg px-3.5 py-2.5">
        <p className="font-heading text-xs font-medium text-text-muted">Email</p>
        <p className="text-base text-text">{profile?.email}</p>
      </div>

      <Input
        label="Display name"
        maxLength={100}
        placeholder="Your name"
        value={displayName}
        onChange={(e) => setDisplayName(e.target.value)}
        error={fieldErrors.display_name}
      />

      <Input
        label="Home city"
        maxLength={120}
        placeholder="e.g. Bengaluru"
        value={homeCity}
        onChange={(e) => setHomeCity(e.target.value)}
        error={fieldErrors.home_city}
      />

      <div className="flex flex-col gap-1.5">
        <label
          htmlFor={currencyId}
          className="font-heading text-sm font-medium text-text"
        >
          Currency
        </label>
        <select
          id={currencyId}
          value={currency}
          onChange={(e) => setCurrency(e.target.value)}
          aria-invalid={fieldErrors.currency ? "true" : undefined}
          className="min-h-[44px] w-full rounded-card border border-border bg-surface px-3.5 py-2.5 text-base text-text transition-colors hover:border-text-muted"
        >
          {CURRENCIES.map((item) => (
            <option key={item.code} value={item.code}>
              {item.label}
            </option>
          ))}
        </select>
        {fieldErrors.currency && (
          <p role="alert" className="text-sm font-medium text-[var(--danger-text)]">
            {fieldErrors.currency}
          </p>
        )}
      </div>

      <div className="flex flex-wrap items-center gap-3 pt-2">
        <Button
          type="submit"
          variant="primary"
          size="md"
          loading={loading}
          disabled={!hasChanges}
        >
          Save
        </Button>
        <Button href="/dashboard" variant="ghost" size="md">
          Back to dashboard
        </Button>
      </div>
    </form>
  );
}
