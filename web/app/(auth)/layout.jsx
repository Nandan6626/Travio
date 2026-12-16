import Logo from "@/components/ui/Logo";
import Card from "@/components/ui/Card";

export default function AuthLayout({ children }) {
  return (
    <main className="mx-auto flex min-h-screen w-full max-w-md flex-col items-center justify-center gap-6 px-4 py-12">
      <Logo size="md" />
      <Card className="w-full">{children}</Card>
    </main>
  );
}
