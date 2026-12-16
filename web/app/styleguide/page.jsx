import Logo from "@/components/ui/Logo";
import Button from "@/components/ui/Button";
import Input from "@/components/ui/Input";
import Card from "@/components/ui/Card";
import Badge from "@/components/ui/Badge";
import Spinner from "@/components/ui/Spinner";
import ThemeToggle from "@/components/ThemeToggle";

export const metadata = {
  title: "Style guide",
};

const BRAND_COLOURS = [
  { name: "Indigo", hex: "#1B1F4A", role: "Main (headers, primary buttons)" },
  { name: "Saffron", hex: "#F4A300", role: "Accent (highlights, map pin, focus ring)" },
  { name: "Teal", hex: "#0E9F9A", role: "Support (success, links, verified)" },
  { name: "Paper", hex: "#FAFAF7", role: "Light background" },
  { name: "Night", hex: "#0F1230", role: "Dark background" },
  { name: "Red", hex: "#E5484D", role: "Errors & warnings" },
];

export default function StyleguidePage() {
  return (
    <main className="mx-auto max-w-5xl space-y-10 px-4 py-10 sm:px-6 lg:px-8">
      <header className="flex flex-wrap items-center justify-between gap-4 border-b border-border pb-6">
        <div className="space-y-1">
          <p className="text-sm font-medium text-text-muted">Design System</p>
          <h1 className="text-3xl font-extrabold tracking-tight text-text sm:text-4xl">
            Travio style guide
          </h1>
        </div>
        <div className="flex flex-wrap items-center gap-3">
          <Button href="/styleguide/map" variant="secondary" size="md">
            Map component demo
          </Button>
          <Button href="/" variant="ghost" size="md">
            Back home
          </Button>
          <ThemeToggle />
        </div>
      </header>

      <section className="space-y-4">
        <h2 className="text-2xl font-bold text-text">Logo</h2>
        <Card>
          <div className="flex flex-wrap items-end gap-8">
            <div className="space-y-2">
              <Logo size="sm" />
              <p className="text-xs text-text-muted">Small (sm)</p>
            </div>
            <div className="space-y-2">
              <Logo size="md" />
              <p className="text-xs text-text-muted">Medium (md)</p>
            </div>
            <div className="space-y-2">
              <Logo size="lg" />
              <p className="text-xs text-text-muted">Large (lg)</p>
            </div>
          </div>
        </Card>
      </section>

      <section className="space-y-4">
        <h2 className="text-2xl font-bold text-text">Colours</h2>
        <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-3">
          {BRAND_COLOURS.map((colour) => (
            <Card key={colour.name} className="flex items-center gap-4">
              <span
                aria-hidden="true"
                className="h-12 w-12 shrink-0 rounded-card border border-border"
                style={{ backgroundColor: colour.hex }}
              />
              <div className="min-w-0">
                <p className="font-heading font-bold text-text">{colour.name}</p>
                <p className="font-mono text-sm text-text-muted">{colour.hex}</p>
                <p className="text-xs text-text-muted">{colour.role}</p>
              </div>
            </Card>
          ))}
        </div>
      </section>

      <section className="space-y-4">
        <h2 className="text-2xl font-bold text-text">Typography</h2>
        <Card className="space-y-4">
          <div>
            <p className="text-xs text-text-muted">Heading 1 · Plus Jakarta Sans 800</p>
            <h1 className="text-3xl font-extrabold tracking-tight sm:text-4xl">
              Explore Kyoto in 5 days
            </h1>
          </div>
          <div>
            <p className="text-xs text-text-muted">Heading 2 · Plus Jakarta Sans 700</p>
            <h2 className="text-2xl font-bold tracking-tight">
              Morning temples and neighbourhood walks
            </h2>
          </div>
          <div>
            <p className="text-xs text-text-muted">Heading 3 · Plus Jakarta Sans 700</p>
            <h3 className="text-lg font-bold">
              Fushimi Inari Shrine at sunrise
            </h3>
          </div>
          <div>
            <p className="text-xs text-text-muted">Body · Inter 16px</p>
            <p className="text-base text-text">
              Chat with Travio agents to arrange trains, walking routes, and
              weather-aware stops across your itinerary.
            </p>
          </div>
          <div>
            <p className="text-xs text-text-muted">Small · Inter 14px</p>
            <p className="text-sm text-text-muted">
              Estimated walking time: 18 minutes · Updated 2 minutes ago
            </p>
          </div>
        </Card>
      </section>

      <section className="space-y-4">
        <h2 className="text-2xl font-bold text-text">Buttons</h2>
        <Card className="space-y-6">
          <div className="space-y-2">
            <p className="text-sm font-medium text-text-muted">Variants</p>
            <div className="flex flex-wrap gap-3">
              <Button variant="primary">Primary</Button>
              <Button variant="secondary">Secondary</Button>
              <Button variant="ghost">Ghost</Button>
              <Button variant="danger">Danger</Button>
            </div>
          </div>
          <div className="space-y-2">
            <p className="text-sm font-medium text-text-muted">Sizes</p>
            <div className="flex flex-wrap items-center gap-3">
              <Button size="sm">Small</Button>
              <Button size="md">Medium (44px+)</Button>
              <Button size="lg">Large (48px)</Button>
            </div>
          </div>
          <div className="space-y-2">
            <p className="text-sm font-medium text-text-muted">States</p>
            <div className="flex flex-wrap items-center gap-3">
              <Button loading>Saving trip</Button>
              <Button disabled>Disabled</Button>
              <Button variant="secondary" disabled>
                Secondary disabled
              </Button>
            </div>
          </div>
        </Card>
      </section>

      <section className="space-y-4">
        <h2 className="text-2xl font-bold text-text">Inputs</h2>
        <Card>
          <div className="grid grid-cols-1 gap-5 md:grid-cols-3">
            <Input
              label="Destination"
              placeholder="e.g. Lisbon, Portugal"
            />
            <Input
              label="Trip length"
              placeholder="5 days"
              hint="You can adjust dates later."
            />
            <Input
              label="Start date"
              defaultValue="2026-02-30"
              error="Please enter a valid calendar date."
            />
          </div>
        </Card>
      </section>

      <section className="space-y-4">
        <h2 className="text-2xl font-bold text-text">Cards</h2>
        <div className="grid grid-cols-1 gap-4 md:grid-cols-2">
          <Card title="Day 1 · Arrival & Old Town">
            <p className="text-sm text-text-muted">
              Check in near Alfama, grab coffee at a local kiosk, and take a
              sunset walk up to Miradouro da Senhora do Monte.
            </p>
          </Card>
          <Card>
            <p className="font-heading font-bold text-text">Card without title prop</p>
            <p className="mt-1 text-sm text-text-muted">
              Cards use the surface token, 1px border, and 12px border radius.
            </p>
          </Card>
        </div>
      </section>

      <section className="space-y-4">
        <h2 className="text-2xl font-bold text-text">Badges</h2>
        <Card>
          <div className="flex flex-wrap gap-2.5">
            <Badge tone="neutral">Neutral</Badge>
            <Badge tone="verified">Verified</Badge>
            <Badge tone="estimated">Estimated</Badge>
            <Badge tone="warning">Warning</Badge>
            <Badge tone="info">Info</Badge>
          </div>
        </Card>
      </section>

      <section className="space-y-4">
        <h2 className="text-2xl font-bold text-text">Spinner</h2>
        <Card>
          <div className="flex flex-wrap items-center gap-6">
            <div className="flex items-center gap-2">
              <Spinner size="sm" />
              <span className="text-sm text-text-muted">Small (sm)</span>
            </div>
            <div className="flex items-center gap-2">
              <Spinner size="md" />
              <span className="text-sm text-text-muted">Medium (md)</span>
            </div>
          </div>
        </Card>
      </section>
    </main>
  );
}
