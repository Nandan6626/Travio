import { Icon } from "@/components/icons/Icons";
import Badge from "@/components/ui/Badge";
import Button from "@/components/ui/Button";
import Card from "@/components/ui/Card";

export default function ComingSoon({ icon, title, description, badge }) {
  return (
    <Card className="max-w-xl space-y-5">
      <div className="flex items-center justify-between gap-3">
        <span className="flex h-11 w-11 items-center justify-center rounded-card bg-bg text-text border border-border">
          <Icon name={icon} className="h-5 w-5" />
        </span>
        {badge && <Badge tone="info">{badge}</Badge>}
      </div>

      <div className="space-y-2">
        <h1 className="text-2xl font-extrabold tracking-tight text-text">
          {title}
        </h1>
        <p className="text-base text-text-muted">{description}</p>
      </div>

      <Button href="/dashboard" variant="secondary" size="md">
        Back to Home
      </Button>
    </Card>
  );
}
