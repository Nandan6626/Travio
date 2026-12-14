import Logo from "@/components/ui/Logo";
import Button from "@/components/ui/Button";

export default function NotFound() {
  return (
    <main className="mx-auto flex min-h-screen max-w-xl flex-col items-start justify-center gap-5 px-6 py-16">
      <Logo size="md" />
      <div className="space-y-2">
        <h1 className="text-3xl font-extrabold tracking-tight text-text">
          Page not found
        </h1>
        <p className="text-base text-text-muted">
          The page you are looking for does not exist or has been moved.
        </p>
      </div>
      <Button href="/" variant="primary" size="md">
        Back home
      </Button>
    </main>
  );
}
