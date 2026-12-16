import CtaBand from "@/components/landing/CtaBand";
import Features from "@/components/landing/Features";
import Hero from "@/components/landing/Hero";
import HowItWorks from "@/components/landing/HowItWorks";
import SiteFooter from "@/components/landing/SiteFooter";
import SiteHeader from "@/components/landing/SiteHeader";
import TripIdeas from "@/components/landing/TripIdeas";

export const metadata = {
  title: {
    absolute: "Travio — Plan trips by chatting with AI",
  },
  description:
    "Travio is an AI travel planner. Type your trip idea and get a day-by-day plan with places, routes, weather and budget.",
};

export default function HomePage() {
  return (
    <div className="flex min-h-screen flex-col bg-bg text-text">
      <a
        href="#main"
        className="sr-only focus:not-sr-only focus:fixed focus:top-3 focus:left-3 focus:z-50 focus:rounded-card focus:bg-primary focus:px-4 focus:py-2 focus:font-heading focus:text-sm focus:font-medium focus:text-primary-text"
      >
        Skip to main content
      </a>

      <SiteHeader />

      <main id="main" tabIndex={-1} className="flex-1 focus:outline-none">
        <Hero />
        <TripIdeas />
        <HowItWorks />
        <Features />
        <CtaBand />
      </main>

      <SiteFooter />
    </div>
  );
}
