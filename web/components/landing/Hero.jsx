import PromptBox from "@/components/landing/PromptBox";

export default function Hero() {
  return (
    <section className="relative overflow-hidden border-b border-border/70 py-14 md:py-24">
      <div
        aria-hidden="true"
        className="pointer-events-none absolute -top-24 left-1/4 h-72 w-72 -translate-x-1/2 rounded-full bg-accent/15 blur-3xl"
      />
      <div
        aria-hidden="true"
        className="pointer-events-none absolute -bottom-24 right-1/4 h-72 w-72 translate-x-1/2 rounded-full bg-success/15 blur-3xl"
      />

      <div className="relative mx-auto max-w-4xl space-y-8 px-4 text-center md:px-8">
        <div className="space-y-4">
          <h1 className="text-4xl font-extrabold tracking-tight text-text md:text-6xl">
            Plan your next trip just by chatting
          </h1>
          <p className="mx-auto max-w-2xl text-base text-text-muted md:text-lg">
            Tell Travio where you want to go. Our AI travel agents build a
            day-by-day plan with places, routes, weather and budget, ready to
            change in seconds.
          </p>
        </div>

        <PromptBox />
      </div>
    </section>
  );
}
