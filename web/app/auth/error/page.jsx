import Button from "@/components/ui/Button";
import Card from "@/components/ui/Card";
import Logo from "@/components/ui/Logo";

export const metadata = {
  title: "Authentication error",
};

export default function AuthErrorPage() {
  return (
    <main className="mx-auto flex min-h-screen w-full max-w-md flex-col items-center justify-center gap-6 px-4 py-12">
      <Logo size="md" />
      <Card className="w-full space-y-4">
        <div className="space-y-1">
          <h1 className="text-2xl font-extrabold tracking-tight text-text">
            That link is invalid or expired
          </h1>
          <p className="text-sm text-text-muted">
            Please request a new confirmation or password reset link.
          </p>
        </div>
        <Button href="/login" variant="primary" size="md" className="w-full">
          Back to log in
        </Button>
      </Card>
    </main>
  );
}
