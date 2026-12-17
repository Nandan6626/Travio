import Badge from "@/components/ui/Badge";

export default function TestModeBanner({ duffelConfigured = true }) {
  return (
    <div className="flex flex-wrap items-start justify-between gap-3 rounded-card border border-accent/40 bg-accent/10 px-4 py-3">
      <div className="space-y-1">
        <div className="flex flex-wrap items-center gap-2">
          <Badge tone="estimated">TEST MODE</Badge>
          <span className="font-heading text-sm font-bold text-text">
            Simulated Duffel flight offers — no real bookings or charges
          </span>
        </div>
        <p className="text-xs text-text-muted">
          Flight offers show live test-mode schedules and prices that expire after a short window.
          Booking and payments are disabled in Travio.
          {!duffelConfigured &&
            " Flight search is currently disabled on the server (missing Duffel test key), so only stays and already saved flights are shown."}
        </p>
      </div>
    </div>
  );
}
