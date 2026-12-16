import BottomNav from "@/components/shell/BottomNav";
import Sidebar from "@/components/shell/Sidebar";
import TopBar from "@/components/shell/TopBar";

export default function AppShell({ children }) {
  return (
    <div
      data-print="root"
      className="min-h-screen bg-bg md:grid md:grid-cols-[72px_minmax(0,1fr)] lg:grid-cols-[240px_minmax(0,1fr)]"
    >
      <a
        href="#main"
        className="sr-only focus:not-sr-only focus:fixed focus:top-3 focus:left-3 focus:z-50 focus:rounded-card focus:bg-primary focus:px-4 focus:py-2 focus:font-heading focus:text-sm focus:font-medium focus:text-primary-text"
      >
        Skip to main content
      </a>

      <Sidebar />

      <div className="flex min-w-0 flex-col">
        <TopBar />
        <main
          id="main"
          tabIndex={-1}
          className="mx-auto w-full max-w-6xl flex-1 px-4 py-6 pb-20 focus:outline-none md:px-8 md:pb-6 has-[[data-full-bleed=true]]:max-w-none has-[[data-full-bleed=true]]:p-0 has-[[data-full-bleed=true]]:md:p-0"
        >
          {children}
        </main>
      </div>

      <BottomNav />
    </div>
  );
}
