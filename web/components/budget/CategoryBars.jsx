"use client";

import Card from "@/components/ui/Card";
import { categoryStyle, formatAmount, pctWidths } from "@/lib/budget";
import { cn } from "@/lib/cn";

export default function CategoryBars({ categories = [], currency = "INR" }) {
  const widths = pctWidths(categories);
  const widthMap = Object.fromEntries(widths.map((w) => [w.key, w]));

  return (
    <Card className="space-y-4 p-5">
      <div className="flex flex-wrap items-center justify-between gap-2 border-b border-border/70 pb-3">
        <h2 className="font-heading text-base font-bold text-text">
          By category
        </h2>
        <div className="flex flex-wrap items-center gap-4 text-xs text-text-muted">
          <span className="inline-flex items-center gap-1.5">
            <span
              aria-hidden="true"
              className="h-2.5 w-4 rounded-pill bg-primary"
            />
            Booked or spent
          </span>
          <span className="inline-flex items-center gap-1.5">
            <span
              aria-hidden="true"
              className="h-2.5 w-4 rounded-pill bg-primary/40"
              style={{
                backgroundImage:
                  "repeating-linear-gradient(45deg, transparent, transparent 3px, rgba(255,255,255,0.45) 3px, rgba(255,255,255,0.45) 6px)",
              }}
            />
            Estimated from your plan
          </span>
        </div>
      </div>

      <div className="space-y-3">
        {categories.map((cat) => {
          const style = categoryStyle(cat.key);
          const w = widthMap[cat.key] || {
            totalPct: 0,
            estimatedPct: 0,
            realPct: 0,
          };
          const realAmt = Number(cat.booked || 0) + Number(cat.spent || 0);
          const plannedAmt = Number(cat.planned || 0);
          const totalText = formatAmount(cat.total, currency);
          const ariaText = `${cat.label} ${totalText} total (${formatAmount(realAmt, currency)} booked or spent, ${formatAmount(plannedAmt, currency)} estimated), ${Math.round(Number(cat.pct || 0))} percent`;

          return (
            <div key={cat.key} className="space-y-1">
              <div className="flex flex-wrap items-baseline justify-between gap-2 text-xs">
                <span className="font-heading font-semibold text-text">
                  {cat.label}
                </span>
                <span className="tabular-nums text-text-muted">
                  <strong className="font-semibold text-text">{totalText}</strong>
                  {Number(cat.total) > 0 && ` (${Math.round(Number(cat.pct || 0))}%)`}
                </span>
              </div>

              <div
                role="img"
                aria-label={ariaText}
                className="flex h-3 w-full overflow-hidden rounded-pill bg-border/35"
              >
                {w.realPct > 0 && (
                  <div
                    className={cn("h-full", style.solidClass)}
                    style={{ width: `${w.realPct}%` }}
                  />
                )}
                {w.estimatedPct > 0 && (
                  <div
                    className={cn("h-full opacity-55", style.solidClass)}
                    style={{
                      width: `${w.estimatedPct}%`,
                      backgroundImage:
                        "repeating-linear-gradient(45deg, transparent, transparent 4px, rgba(255,255,255,0.45) 4px, rgba(255,255,255,0.45) 8px)",
                    }}
                  />
                )}
              </div>
            </div>
          );
        })}
      </div>
    </Card>
  );
}
