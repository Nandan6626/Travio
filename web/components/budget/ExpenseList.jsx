"use client";

import { Plus } from "@/components/icons/Icons";
import Badge from "@/components/ui/Badge";
import Button from "@/components/ui/Button";
import Card from "@/components/ui/Card";
import { categoryStyle, formatAmount } from "@/lib/budget";
import { formatDayDate } from "@/lib/itinerary";

export default function ExpenseList({
  expenses = [],
  convertedMap,
  tripCurrency = "INR",
  canEdit = false,
  removingId = "",
  onAddClick,
  onEditExpense,
  onRemoveExpense,
}) {
  return (
    <section aria-label="Expenses" className="space-y-3">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <h2 className="font-heading text-base font-bold text-text">
          Expenses ({expenses.length})
        </h2>
        {canEdit && (
          <Button size="sm" onClick={onAddClick}>
            <Plus className="h-4 w-4" />
            Add expense
          </Button>
        )}
      </div>

      {expenses.length === 0 ? (
        <Card className="p-5 text-sm text-text-muted">
          No expenses yet. Add what you spend to compare with the plan.
        </Card>
      ) : (
        <div className="space-y-2.5">
          {expenses.map((exp) => {
            const cat = categoryStyle(exp.category);
            const dateStr = exp.spent_on
              ? formatDayDate(exp.spent_on) || exp.spent_on
              : "";
            const conv = convertedMap?.get(exp.id);
            const showConverted =
              exp.currency !== tripCurrency &&
              typeof conv === "number" &&
              Number.isFinite(conv);

            return (
              <Card key={exp.id} className="p-4">
                <div className="flex flex-wrap items-start justify-between gap-3">
                  <div className="min-w-0 space-y-1">
                    <div className="flex flex-wrap items-center gap-2">
                      <span className="font-heading text-sm font-bold text-text">
                        {exp.title}
                      </span>
                      <Badge tone="neutral">{cat.label}</Badge>
                    </div>

                    <p className="text-xs text-text-muted">
                      {dateStr && <span>{dateStr} · </span>}
                      <span>Paid by {exp.paid_by_name || "Someone"}</span>
                    </p>

                    {exp.notes && (
                      <p className="line-clamp-2 text-xs text-text-muted">
                        {exp.notes}
                      </p>
                    )}
                  </div>

                  <div className="flex flex-col items-end gap-2">
                    <div className="text-right tabular-nums">
                      <p className="font-heading text-base font-extrabold text-text">
                        {formatAmount(exp.amount, exp.currency)}
                      </p>
                      {showConverted && (
                        <p className="text-[11px] text-text-muted">
                          ≈ {formatAmount(conv, tripCurrency)}
                        </p>
                      )}
                    </div>

                    {canEdit && (
                      <div className="flex items-center gap-2">
                        <Button
                          size="sm"
                          variant="secondary"
                          onClick={() => onEditExpense?.(exp)}
                        >
                          Edit
                        </Button>
                        <Button
                          size="sm"
                          variant="ghost"
                          loading={removingId === exp.id}
                          onClick={() => onRemoveExpense?.(exp.id)}
                        >
                          Delete
                        </Button>
                      </div>
                    )}
                  </div>
                </div>
              </Card>
            );
          })}
        </div>
      )}
    </section>
  );
}
