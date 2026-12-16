import Badge from "@/components/ui/Badge";

const STATUS_CONFIG = {
  PENDING: { label: "Planning…", tone: "info" },
  RUNNING: { label: "Planning…", tone: "info" },
  NEEDS_INPUT: { label: "Needs your answer", tone: "estimated" },
  READY: { label: "Ready", tone: "verified" },
  FAILED: { label: "Failed", tone: "warning" },
};

export default function PlanStatusBadge({ status, className }) {
  const cfg = STATUS_CONFIG[status] || {
    label: status || "Unknown",
    tone: "neutral",
  };
  return (
    <Badge tone={cfg.tone} className={className}>
      {cfg.label}
    </Badge>
  );
}
