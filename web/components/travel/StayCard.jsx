"use client";

import Badge from "@/components/ui/Badge";
import Button from "@/components/ui/Button";
import Card from "@/components/ui/Card";
import { formatMoney } from "@/lib/itinerary";
import { formatStayDate, stayNights } from "@/lib/travel";

export default function StayCard({
  stay,
  canEdit = false,
  removing = false,
  onEdit,
  onRemove,
}) {
  const nights = stay.nights || stayNights(stay.check_in, stay.check_out);

  return (
    <Card className="p-4">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div className="min-w-0 space-y-1.5">
          <div className="flex flex-wrap items-center gap-2">
            <h3 className="font-heading text-sm font-bold text-text">
              {stay.name}
            </h3>
            <Badge tone="neutral">
              {nights} {nights === 1 ? "night" : "nights"}
            </Badge>
          </div>

          {stay.address && (
            <p className="text-xs text-text-muted">{stay.address}</p>
          )}

          <p className="text-xs font-medium text-text">
            {formatStayDate(stay.check_in)} → {formatStayDate(stay.check_out)}
          </p>

          {stay.notes && (
            <p className="text-xs text-text-muted">{stay.notes}</p>
          )}
        </div>

        <div className="flex flex-col items-end gap-2">
          {typeof stay.price_total === "number" && (
            <div className="text-right">
              <p className="font-heading text-base font-extrabold text-text">
                {formatMoney(stay.price_total, stay.currency)}
              </p>
              <p className="text-[11px] text-text-muted">Total stay cost</p>
            </div>
          )}

          {canEdit && (
            <div className="flex items-center gap-2">
              <Button
                size="sm"
                variant="secondary"
                onClick={() => onEdit?.(stay)}
              >
                Edit
              </Button>
              <Button
                size="sm"
                variant="ghost"
                loading={removing}
                onClick={() => onRemove?.(stay.id)}
              >
                Remove
              </Button>
            </div>
          )}
        </div>
      </div>
    </Card>
  );
}
