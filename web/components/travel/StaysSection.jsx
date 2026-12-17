"use client";

import { Plus } from "@/components/icons/Icons";
import StayCard from "@/components/travel/StayCard";
import Button from "@/components/ui/Button";
import Card from "@/components/ui/Card";

export default function StaysSection({
  stays = [],
  canEdit = false,
  removingId = "",
  onAddClick,
  onEditStay,
  onRemoveStay,
}) {
  return (
    <section aria-label="Stays" className="space-y-3">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <h2 className="font-heading text-base font-bold text-text">
          Stays ({stays.length})
        </h2>
        {canEdit && (
          <Button size="sm" variant="secondary" onClick={onAddClick}>
            <Plus className="h-4 w-4" />
            Add stay
          </Button>
        )}
      </div>

      {stays.length === 0 ? (
        <Card className="p-4 text-sm text-text-muted">
          No stays added yet.
          {canEdit
            ? " Search hotels in your destination or enter where you plan to stay."
            : ""}
        </Card>
      ) : (
        <div className="space-y-3">
          {stays.map((stay) => (
            <StayCard
              key={stay.id}
              stay={stay}
              canEdit={canEdit}
              removing={removingId === stay.id}
              onEdit={onEditStay}
              onRemove={onRemoveStay}
            />
          ))}
        </div>
      )}
    </section>
  );
}
