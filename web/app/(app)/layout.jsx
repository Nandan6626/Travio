import AppShell from "@/components/shell/AppShell";
import SWRProvider from "@/lib/swr";

export default function AppGroupLayout({ children }) {
  return (
    <AppShell>
      <SWRProvider>{children}</SWRProvider>
    </AppShell>
  );
}
