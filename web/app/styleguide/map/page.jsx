import ThemeToggle from "@/components/ThemeToggle";
import MapDemo from "@/components/map/MapDemo";
import Button from "@/components/ui/Button";

export const metadata = {
  title: "Map demo",
};

export default function StyleguideMapPage() {
  return (
    <main className="mx-auto max-w-6xl space-y-8 px-4 py-10 sm:px-6 lg:px-8">
      <header className="flex flex-wrap items-center justify-between gap-4 border-b border-border pb-6">
        <div className="space-y-1">
          <p className="text-sm font-medium text-text-muted">Design System</p>
          <h1 className="text-3xl font-extrabold tracking-tight text-text sm:text-4xl">
            Map component demo
          </h1>
          <p className="text-sm text-text-muted">
            Interactive MapLibre + Geoapify preview using 5 sample stops in
            Mysuru across 2 days.
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-3">
          <Button href="/styleguide" variant="ghost" size="md">
            Back to style guide
          </Button>
          <ThemeToggle />
        </div>
      </header>

      <MapDemo />
    </main>
  );
}
