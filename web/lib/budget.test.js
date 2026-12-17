import { describe, expect, it } from "vitest";
import {
  expenseDefaults,
  formatAmount,
  groupLines,
  limitLabel,
  pctWidths,
  statusTone,
} from "./budget";

describe("budget helpers", () => {
  it("formats INR in whole rupees with Indian grouping", () => {
    expect(formatAmount(2400, "INR")).toBe("₹2,400");
    expect(formatAmount(100000, "INR")).toBe("₹1,00,000");
    expect(formatAmount(123456.4, "INR")).toBe("₹1,23,456");
  });

  it("formats GBP and USD with 2 decimals", () => {
    expect(formatAmount(100, "GBP")).toBe("£100.00");
    expect(formatAmount(46.1, "USD")).toBe("$46.10");
  });

  it("formats limitLabel for under, over, and no budget", () => {
    expect(limitLabel({ budget_limit: null, vs_limit: null, currency: "INR" })).toBe(
      "No budget set"
    );
    expect(limitLabel({ budget_limit: 20000, vs_limit: 2400, currency: "INR" })).toBe(
      "₹2,400 under your budget"
    );
    expect(limitLabel({ budget_limit: 20000, vs_limit: -1100, currency: "INR" })).toBe(
      "₹1,100 over your budget"
    );
  });

  it("maps budget limit status to UI badge tones", () => {
    expect(statusTone("under")).toBe("verified");
    expect(statusTone("near")).toBe("estimated");
    expect(statusTone("over")).toBe("warning");
    expect(statusTone(null)).toBe("neutral");
  });

  it("computes pctWidths summing <= 100 with 2% minimum for non-zero categories", () => {
    const widths = pctWidths([
      { key: "stay", total: 9800, planned: 9800, booked: 0, spent: 0 },
      { key: "food", total: 100, planned: 50, booked: 0, spent: 50 },
      { key: "other", total: 100, planned: 100, booked: 0, spent: 0 },
      { key: "flights", total: 0, planned: 0, booked: 0, spent: 0 },
    ]);

    const totalSum = widths.reduce((sum, row) => sum + row.totalPct, 0);
    expect(totalSum).toBeLessThanOrEqual(100);
    expect(widths[1].totalPct).toBeGreaterThanOrEqual(2);
    expect(widths[2].totalPct).toBeGreaterThanOrEqual(2);
    expect(widths[3].totalPct).toBe(0);
    expect(widths[1].estimatedPct + widths[1].realPct).toBe(widths[1].totalPct);
  });

  it("groups lines by source", () => {
    const grouped = groupLines([
      { source: "planned", title: "A" },
      { source: "booking", title: "B" },
      { source: "expense", title: "C" },
    ]);
    expect(grouped.planned).toHaveLength(1);
    expect(grouped.booking).toHaveLength(1);
    expect(grouped.expense).toHaveLength(1);
  });

  it("builds expenseDefaults with trip dates", () => {
    expect(
      expenseDefaults(
        { currency: "inr", start_date: "2026-12-20" },
        { id: "d1", date: "2026-12-21" }
      )
    ).toMatchObject({ currency: "INR", spentOn: "2026-12-21", dayId: "d1" });
  });

  it("builds expenseDefaults without trip dates", () => {
    expect(
      expenseDefaults({ currency: "USD", start_date: null }, null, "2026-12-18")
    ).toMatchObject({ currency: "USD", spentOn: "2026-12-18", dayId: "" });
  });
});
