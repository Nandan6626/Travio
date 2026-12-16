import Card from "@/components/ui/Card";
import { cn } from "@/lib/cn";
import { budgetRows, formatMoney } from "@/lib/itinerary";

const BAR_COLOR_CLASSES = {
  stay: "bg-primary",
  food: "bg-accent",
  transport: "bg-success",
  activities: "bg-primary/70",
  other: "bg-text-muted",
};

export default function BudgetSection({ budget, currency = "INR" }) {
  if (!budget || typeof budget !== "object") return null;

  const rows = budgetRows(budget);
  const totalText = formatMoney(budget.total_estimate, currency);
  const perPersonText = formatMoney(budget.per_person, currency);

  return (
    <Card className="space-y-4 border-border bg-surface p-5">
      <div className="flex flex-wrap items-baseline justify-between gap-2 border-b border-border/70 pb-3">
        <h2 className="font-heading text-base font-bold text-text">
          Budget estimate
        </h2>
        <div className="text-right text-sm">
          {totalText && (
            <span className="font-heading font-bold text-text">
              {totalText} total
            </span>
          )}
          {perPersonText && (
            <span className="ml-2 text-xs text-text-muted">
              ({perPersonText} per person)
            </span>
          )}
        </div>
      </div>

      <div className="space-y-3">
        {rows.map((row) => {
          const formattedAmount = formatMoney(row.amount, currency);
          const barLabel = `${row.label} ${formattedAmount}, ${row.pct} percent`;

          return (
            <div key={row.key} className="space-y-1">
              <div className="flex items-center justify-between text-xs">
                <span className="font-medium text-text">{row.label}</span>
                <span className="tabular-nums text-text-muted">
                  {formattedAmount} ({row.pct}%)
                </span>
              </div>
              <div
                role="img"
                aria-label={barLabel}
                className="h-2.5 w-full overflow-hidden rounded-pill bg-border/35"
              >
                {!row.empty && (
                  <div
                    className={cn(
                      "h-full rounded-pill motion-safe:transition-[width] motion-safe:duration-300",
                      BAR_COLOR_CLASSES[row.key] || "bg-primary"
                    )}
                    style={{
                      width: `${Math.max(0, row.pct)}%`,
                      minWidth: row.amount > 0 ? "2px" : "0px",
                    }}
                  />
                )}
              </div>
            </div>
          );
        })}
      </div>

      {budget.note && (
        <p className="text-xs text-text-muted">{budget.note}</p>
      )}
      <p className="text-xs text-text-muted">
        Prices are estimates for planning, not quotes.
      </p>
    </Card>
  );
}
