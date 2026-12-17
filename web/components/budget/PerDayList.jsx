"use client";

import { useState } from "react";
import Badge from "@/components/ui/Badge";
import Card from "@/components/ui/Card";
import { categoryStyle, formatAmount, groupLines } from "@/lib/budget";
import { formatDayDate } from "@/lib/itinerary";

export default function PerDayList({
  perDay = [],
  wholeTripTotal = 0,
  lines = [],
  currency = "INR",
}) {
  const [showLines, setShowLines] = useState(false);
  const grouped = groupLines(lines);

  return (
    <Card className="space-y-4 p-5">
      <div className="flex flex-wrap items-center justify-between gap-2 border-b border-border/70 pb-3">
        <h2 className="font-heading text-base font-bold text-text">
          Per day & whole trip
        </h2>
        {lines.length > 0 && (
          <button
            type="button"
            aria-expanded={showLines}
            onClick={() => setShowLines((prev) => !prev)}
            className="cursor-pointer rounded-input px-2.5 py-1 font-heading text-xs font-semibold text-primary hover:bg-primary/10"
          >
            {showLines ? "Hide item breakdown" : `Show item breakdown (${lines.length})`}
          </button>
        )}
      </div>

      <ul className="divide-y divide-border/60 text-sm">
        {perDay.map((day) => {
          const dateText = day.date ? formatDayDate(day.date) : "";
          return (
            <li
              key={day.day_number}
              className="flex items-center justify-between gap-2 py-2"
            >
              <div>
                <span className="font-heading font-semibold text-text">
                  Day {day.day_number}
                </span>
                {dateText && (
                  <span className="ml-2 text-xs text-text-muted">{dateText}</span>
                )}
              </div>
              <span className="font-heading font-bold tabular-nums text-text">
                {formatAmount(day.total, currency)}
              </span>
            </li>
          );
        })}

        <li className="flex items-center justify-between gap-2 py-2">
          <div>
            <span className="font-heading font-semibold text-text">Whole trip</span>
            <span className="ml-2 text-xs text-text-muted">
              Flights, stays, plan extras & general spend
            </span>
          </div>
          <span className="font-heading font-bold tabular-nums text-text">
            {formatAmount(wholeTripTotal, currency)}
          </span>
        </li>
      </ul>

      {showLines && lines.length > 0 && (
        <div className="space-y-4 border-t border-border/70 pt-3">
          {[
            { key: "booking", title: "Saved flights & stays" },
            { key: "expense", title: "Recorded expenses" },
            { key: "planned", title: "Planned items & estimates" },
          ].map((sec) => {
            const list = grouped[sec.key] || [];
            if (list.length === 0) return null;
            return (
              <div key={sec.key} className="space-y-1.5">
                <h3 className="font-heading text-xs font-bold uppercase tracking-wide text-text-muted">
                  {sec.title}
                </h3>
                <ul className="space-y-1.5 text-xs">
                  {list.map((line, idx) => {
                    const diffCur = line.currency_original !== currency;
                    return (
                      <li
                        key={`${sec.key}-${idx}-${line.title}`}
                        className="flex flex-wrap items-center justify-between gap-2 rounded-input bg-bg px-3 py-2"
                      >
                        <div className="flex min-w-0 flex-wrap items-center gap-1.5">
                          <Badge tone="neutral">
                            {categoryStyle(line.category).label}
                          </Badge>
                          <span className="truncate font-medium text-text">
                            {line.title}
                          </span>
                          {line.day_number && (
                            <span className="text-text-muted">
                              · Day {line.day_number}
                            </span>
                          )}
                          {line.estimated && (
                            <Badge tone="estimated">Estimated</Badge>
                          )}
                          {line.warning && (
                            <Badge tone="warning">{line.warning}</Badge>
                          )}
                        </div>
                        <div className="text-right tabular-nums">
                          <span className="font-semibold text-text">
                            {formatAmount(line.amount, currency)}
                          </span>
                          {diffCur && (
                            <span className="ml-1.5 text-text-muted">
                              ({formatAmount(line.amount_original, line.currency_original)})
                            </span>
                          )}
                        </div>
                      </li>
                    );
                  })}
                </ul>
              </div>
            );
          })}
        </div>
      )}
    </Card>
  );
}
