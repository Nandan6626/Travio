"use client";

import { Wallet } from "@/components/icons/Icons";
import Badge from "@/components/ui/Badge";
import Button from "@/components/ui/Button";
import Card from "@/components/ui/Card";
import { formatAmount, limitLabel, statusTone } from "@/lib/budget";
import { formatDayDate } from "@/lib/itinerary";

export default function BudgetSummary({
  budget,
  canEdit = false,
  onEditLimit,
}) {
  if (!budget) return null;
  const currency = budget.currency || "INR";
  const hasLimit =
    budget.budget_limit !== null && budget.budget_limit !== undefined;
  const fxDate = budget.fx?.date ? formatDayDate(budget.fx.date) || budget.fx.date : "";

  return (
    <Card className="p-5">
      <div className="flex flex-wrap items-start justify-between gap-4">
        <div className="space-y-1.5">
          <div className="flex items-center gap-2 text-xs font-semibold uppercase tracking-wide text-text-muted">
            <Wallet className="h-4 w-4 text-primary" />
            <span>Trip budget ({currency})</span>
          </div>

          <div className="flex flex-wrap items-baseline gap-3">
            <p className="font-heading text-2xl font-extrabold tabular-nums text-text sm:text-3xl">
              {formatAmount(budget.totals?.grand ?? 0, currency)}
            </p>
            <span className="text-sm text-text-muted tabular-nums">
              {formatAmount(budget.totals?.per_person ?? 0, currency)} per person ·{" "}
              {budget.travelers} {budget.travelers === 1 ? "traveller" : "travellers"}
            </span>
          </div>

          <div className="flex flex-wrap items-center gap-2 pt-1">
            <Badge tone={statusTone(budget.status)}>
              {limitLabel(budget)}
            </Badge>
            {hasLimit && (
              <span className="text-xs text-text-muted tabular-nums">
                Target: {formatAmount(budget.budget_limit, currency)}
              </span>
            )}
          </div>

          {fxDate && (
            <p className="pt-1 text-xs text-text-muted">
              Rates from {fxDate} (ECB)
              {budget.fx?.stale ? " — offline cached rate" : ""}
            </p>
          )}
        </div>

        {canEdit && (
          <Button size="sm" variant="secondary" onClick={onEditLimit}>
            {hasLimit ? "Edit budget" : "Set budget"}
          </Button>
        )}
      </div>
    </Card>
  );
}
