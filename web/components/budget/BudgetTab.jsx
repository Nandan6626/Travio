"use client";

import { useMemo, useState } from "react";
import useSWR from "swr";
import BudgetLimitDialog from "@/components/budget/BudgetLimitDialog";
import BudgetSummary from "@/components/budget/BudgetSummary";
import CategoryBars from "@/components/budget/CategoryBars";
import ExpenseDialog from "@/components/budget/ExpenseDialog";
import ExpenseList from "@/components/budget/ExpenseList";
import PerDayList from "@/components/budget/PerDayList";
import PlannedVsSpent from "@/components/budget/PlannedVsSpent";
import UnconvertedNotice from "@/components/budget/UnconvertedNotice";
import ErrorState from "@/components/feedback/ErrorState";
import { useToast } from "@/components/feedback/ToastProvider";
import NoticeBox from "@/components/itinerary/NoticeBox";
import StaleBanner from "@/components/trips/StaleBanner";
import Card from "@/components/ui/Card";
import Spinner from "@/components/ui/Spinner";
import {
  createTripExpense,
  deleteTripExpense,
  updateTripBudgetLimit,
  updateTripExpense,
} from "@/lib/api/budget";
import { ApiError, toFriendlyMessage } from "@/lib/api/errors";
import { canEdit } from "@/lib/trips";

export default function BudgetTab({ trip, onTripMutated }) {
  const { showToast } = useToast();
  const editable = canEdit(trip?.my_role);

  const {
    data: budget,
    error: budgetError,
    isLoading: budgetLoading,
    mutate: mutateBudget,
  } = useSWR(trip?.id ? `/trips/${trip.id}/budget` : null);

  const {
    data: expensesData,
    error: expensesError,
    mutate: mutateExpenses,
  } = useSWR(trip?.id ? `/trips/${trip.id}/expenses` : null);

  const [limitDialogOpen, setLimitDialogOpen] = useState(false);
  const [savingLimit, setSavingLimit] = useState(false);
  const [staleError, setStaleError] = useState(false);

  const [expenseDialogOpen, setExpenseDialogOpen] = useState(false);
  const [editingExpense, setEditingExpense] = useState(null);
  const [savingExpense, setSavingExpense] = useState(false);
  const [removingExpenseId, setRemovingExpenseId] = useState("");

  const convertedExpenseMap = useMemo(() => {
    const map = new Map();
    const lines = Array.isArray(budget?.lines) ? budget.lines : [];
    for (const line of lines) {
      if (line.expense_id && typeof line.amount === "number") {
        map.set(line.expense_id, line.amount);
      }
    }
    return map;
  }, [budget]);

  async function refreshAll() {
    await Promise.all([mutateBudget(), mutateExpenses(), onTripMutated?.()]);
  }

  async function handleSaveLimit(nextLimit) {
    setSavingLimit(true);
    try {
      await updateTripBudgetLimit(trip.id, {
        budgetLimit: nextLimit,
        baseUpdatedAt: budget?.trip_updated_at || trip.updated_at,
      });
      setLimitDialogOpen(false);
      setStaleError(false);
      await refreshAll();
      showToast({
        type: "success",
        message:
          nextLimit === null ? "Budget target removed" : "Budget target updated",
      });
    } catch (err) {
      if (err instanceof ApiError && err.status === 409 && err.code === "stale") {
        setLimitDialogOpen(false);
        setStaleError(true);
        await refreshAll();
        showToast({
          type: "error",
          message: "Someone else changed this trip. We loaded the latest version.",
        });
      } else {
        showToast({ type: "error", message: toFriendlyMessage(err) });
      }
    } finally {
      setSavingLimit(false);
    }
  }

  async function handleSaveExpense(payload, existingId) {
    setSavingExpense(true);
    try {
      if (existingId) {
        await updateTripExpense(trip.id, existingId, payload);
        showToast({ type: "success", message: "Expense updated" });
      } else {
        await createTripExpense(trip.id, payload);
        showToast({ type: "success", message: "Expense added" });
      }
      setExpenseDialogOpen(false);
      setEditingExpense(null);
      await refreshAll();
    } catch (err) {
      showToast({ type: "error", message: toFriendlyMessage(err) });
    } finally {
      setSavingExpense(false);
    }
  }

  async function handleRemoveExpense(expenseId) {
    setRemovingExpenseId(expenseId);
    try {
      await deleteTripExpense(trip.id, expenseId);
      await refreshAll();
      showToast({ type: "success", message: "Expense deleted" });
    } catch (err) {
      showToast({ type: "error", message: toFriendlyMessage(err) });
    } finally {
      setRemovingExpenseId("");
    }
  }

  if (budgetLoading && !budget) {
    return (
      <div className="mx-auto flex max-w-4xl items-center justify-center p-12">
        <Spinner size="lg" label="Calculating trip budget" />
      </div>
    );
  }

  if (budgetError || expensesError) {
    return (
      <div className="mx-auto max-w-4xl p-6">
        <ErrorState
          title="Could not load budget"
          message={toFriendlyMessage(budgetError || expensesError)}
        />
      </div>
    );
  }

  if (!budget) return null;

  const currency = budget.currency || trip?.currency || "INR";
  const expenses = Array.isArray(expensesData?.items) ? expensesData.items : [];
  const members =
    Array.isArray(expensesData?.members) && expensesData.members.length > 0
      ? expensesData.members
      : Array.isArray(budget.members)
        ? budget.members
        : [];
  const isEmpty =
    Number(budget.totals?.grand || 0) === 0 &&
    expenses.length === 0 &&
    (!Array.isArray(budget.unconverted) || budget.unconverted.length === 0);

  return (
    <div className="h-full overflow-y-auto px-4 py-6 md:px-6">
      <div className="mx-auto max-w-4xl space-y-6">
        {staleError && (
          <StaleBanner
            onReload={async () => {
              setStaleError(false);
              await refreshAll();
            }}
            onDismiss={() => setStaleError(false)}
          />
        )}

        <BudgetSummary
          budget={budget}
          canEdit={editable}
          onEditLimit={() => setLimitDialogOpen(true)}
        />

        {Array.isArray(budget.warnings) && budget.warnings.length > 0 && (
          <NoticeBox
            title="Budget notices"
            items={budget.warnings}
            tone="warning"
          />
        )}

        <UnconvertedNotice unconverted={budget.unconverted} />

        {isEmpty && (
          <Card className="p-5 text-sm text-text-muted">
            No costs on this trip yet. Add stop estimates in the Plan tab, save flights or stays, or record expenses below.
          </Card>
        )}

        <PlannedVsSpent totals={budget.totals} currency={currency} />

        <CategoryBars categories={budget.categories} currency={currency} />

        <PerDayList
          perDay={budget.per_day}
          wholeTripTotal={budget.whole_trip_total}
          lines={budget.lines}
          currency={currency}
        />

        <ExpenseList
          expenses={expenses}
          convertedMap={convertedExpenseMap}
          tripCurrency={currency}
          canEdit={editable}
          removingId={removingExpenseId}
          onAddClick={() => {
            setEditingExpense(null);
            setExpenseDialogOpen(true);
          }}
          onEditExpense={(exp) => {
            setEditingExpense(exp);
            setExpenseDialogOpen(true);
          }}
          onRemoveExpense={handleRemoveExpense}
        />
      </div>

      <BudgetLimitDialog
        open={limitDialogOpen}
        currentLimit={budget.budget_limit}
        currency={currency}
        saving={savingLimit}
        onSave={handleSaveLimit}
        onClose={() => setLimitDialogOpen(false)}
      />

      <ExpenseDialog
        open={expenseDialogOpen}
        trip={trip}
        members={members}
        editingExpense={editingExpense}
        saving={savingExpense}
        onSubmit={handleSaveExpense}
        onClose={() => {
          setExpenseDialogOpen(false);
          setEditingExpense(null);
        }}
      />
    </div>
  );
}
