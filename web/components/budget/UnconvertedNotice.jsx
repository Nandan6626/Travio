import Card from "@/components/ui/Card";
import Badge from "@/components/ui/Badge";
import { formatAmount } from "@/lib/budget";

export default function UnconvertedNotice({ unconverted = [] }) {
  if (!Array.isArray(unconverted) || unconverted.length === 0) return null;
// some of the updates
  return (
    <Card className="space-y-3 border-accent/45 bg-accent/10 p-4">
      <div className="flex flex-wrap items-center gap-2">
        <Badge tone="estimated">Not in total</Badge>
        <h2 className="font-heading text-sm font-bold text-text">
          Amounts in other currencies ({unconverted.length})
        </h2>
      </div>
      <p className="text-xs text-text-muted">
        Exchange rates were unavailable, so these amounts were kept in their original currencies and excluded from your totals.
      </p>
      <ul className="space-y-1.5 text-xs">
        {unconverted.map((item, idx) => (
          <li
            key={`unconv-${idx}-${item.title}`}
            className="flex items-center justify-between gap-2 rounded-input border border-border bg-surface px-3 py-2"
          >
            <span className="font-medium text-text">{item.title}</span>
            <span className="font-heading font-bold tabular-nums text-text">
              {formatAmount(item.amount_original, item.currency_original)}
            </span>
          </li>
        ))}
      </ul>
    </Card>
  );
}
