"use client";

import Badge from "@/components/ui/Badge";
import Card from "@/components/ui/Card";
import { formatAmount } from "@/lib/budget";

export default function PlannedVsSpent({ totals, currency = "INR" }) {
  if (!totals) return null;

  const cards = [
    {
      key: "planned",
      label: "Planned estimate",
      tone: "estimated",
      badge: "Estimated",
      value: formatAmount(totals.planned ?? 0, currency),
      help: "Stop costs × travellers plus plan allowances",
    },
    {
      key: "booked",
      label: "Booked",
      tone: "info",
      badge: "Saved items",
      value: formatAmount(totals.booked ?? 0, currency),
      help: "Saved flights & stays attached to this trip",
    },
    {
      key: "spent",
      label: "Spent",
      tone: "verified",
      badge: "Real spend",
      value: formatAmount(totals.spent ?? 0, currency),
      help: "Expenses recorded by trip members",
    },
  ];

  return (
    <div className="grid grid-cols-1 gap-3 sm:grid-cols-3">
      {cards.map((item) => (
        <Card key={item.key} className="space-y-1.5 p-4">
          <div className="flex items-center justify-between gap-2">
            <span className="font-heading text-xs font-semibold text-text-muted">
              {item.label}
            </span>
            <Badge tone={item.tone}>{item.badge}</Badge>
          </div>
          <p className="font-heading text-xl font-extrabold tabular-nums text-text">
            {item.value}
          </p>
          <p className="text-xs text-text-muted">{item.help}</p>
        </Card>
      ))}
    </div>
  );
}
