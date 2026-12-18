"use client";

import { useState } from "react";
import Link from "next/link";
import { useToast } from "@/components/feedback/ToastProvider";
import { Copy, Printer } from "@/components/icons/Icons";
import Button from "@/components/ui/Button";
import Card from "@/components/ui/Card";
import {
  formatMoney,
  formatTripDates,
  itineraryToText,
} from "@/lib/itinerary";

function fallbackCopyText(text) {
  const textarea = document.createElement("textarea");
  textarea.value = text;
  textarea.setAttribute("readonly", "");
  textarea.style.position = "fixed";
  textarea.style.opacity = "0";
  textarea.style.left = "-9999px";
  document.body.appendChild(textarea);
  textarea.select();
  const ok = document.execCommand("copy");
  document.body.removeChild(textarea);
  if (!ok) {
    throw new Error("Copy failed");
  }
}

export default function TripHeader({
  snapshot,
  plannedFor = null,
  changeStyleHref = "",
  variant = "default",
}) {
  const isPublic = variant === "public";
  const { showToast } = useToast();
  const [copying, setCopying] = useState(false);

  if (!snapshot) return null;

  const currency = snapshot.currency || "INR";
  const dest = snapshot.destination || {};
  const place = [dest.name, dest.region].filter(Boolean).join(", ");
  const dates = formatTripDates(snapshot.start_date, snapshot.num_days);
  const daysCount =
    snapshot.num_days ?? (Array.isArray(snapshot.days) ? snapshot.days.length : 0);
  const travelersCount = snapshot.travelers ?? 1;

  const metaLine = [
    place || null,
    dates,
    daysCount ? `${daysCount} ${daysCount === 1 ? "day" : "days"}` : null,
    `${travelersCount} ${travelersCount === 1 ? "traveller" : "travellers"}`,
  ]
    .filter(Boolean)
    .join(" · ");

  const totalText =
    typeof snapshot.budget?.total_estimate === "number"
      ? formatMoney(snapshot.budget.total_estimate, currency)
      : null;
  const perPersonText =
    typeof snapshot.budget?.per_person === "number"
      ? formatMoney(snapshot.budget.per_person, currency)
      : null;

  async function handleCopy() {
    if (copying) return;
    setCopying(true);
    try {
      const text = itineraryToText(snapshot);
      if (navigator?.clipboard?.writeText) {
        try {
          await navigator.clipboard.writeText(text);
        } catch {
          fallbackCopyText(text);
        }
      } else {
        fallbackCopyText(text);
      }
      showToast({ type: "success", message: "Plan copied" });
    } catch {
      showToast({
        type: "error",
        message: "Couldn't copy. Please try again.",
      });
    } finally {
      setCopying(false);
    }
  }

  return (
    <Card className="space-y-3 border-border bg-surface p-5">
      <div className="space-y-1.5">
        <h2 className="font-heading text-xl font-extrabold tracking-tight text-text md:text-2xl">
          {snapshot.title || dest.name || "Your trip"}
        </h2>
        <p className="text-sm text-text-muted">{metaLine}</p>
        {totalText && (
          <p className="text-sm font-medium text-text">
            About {totalText}
            {perPersonText && (
              <span className="text-text-muted">
                {" "}
                · {perPersonText} per person
              </span>
            )}
          </p>
        )}
        {!isPublic && plannedFor && (
          <p className="text-xs text-text-muted">
            <span className="font-medium text-text">
              Planned for: {plannedFor}
            </span>
            {changeStyleHref && (
              <>
                {" · "}
                <Link
                  href={changeStyleHref}
                  className="font-heading font-semibold text-primary underline-offset-4 hover:underline"
                >
                  Change travel style
                </Link>
              </>
            )}
          </p>
        )}
      </div>

      <div data-print="hide" className="flex flex-wrap gap-2 pt-1">
        <Button
          type="button"
          variant="secondary"
          size="sm"
          loading={copying}
          onClick={handleCopy}
          className="[&>span]:inline-flex [&>span]:items-center [&>span]:gap-1.5"
        >
          <Copy className="h-4 w-4" />
          <span>Copy as text</span>
        </Button>

        <Button
          type="button"
          variant="secondary"
          size="sm"
          onClick={() => window.print()}
          className="[&>span]:inline-flex [&>span]:items-center [&>span]:gap-1.5"
        >
          <Printer className="h-4 w-4" />
          <span>Print</span>
        </Button>
      </div>
    </Card>
  );
}
