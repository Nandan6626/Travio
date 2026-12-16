import Logo from "@/components/ui/Logo";
import Button from "@/components/ui/Button";

export default function HomePage() {
  return (
    <main className="mx-auto flex min-h-screen max-w-3xl flex-col items-start justify-center gap-6 px-6 py-16">
      <Logo size="lg" />
      <div className="space-y-3">
        <h1 className="text-3xl font-extrabold tracking-tight text-text sm:text-5xl">
          Plan your next trip by chatting
        </h1>
        <p className="text-base text-text-muted sm:text-lg">
          Travio is under construction
        </p>
      </div>
      <div className="flex flex-wrap gap-3">
        <Button href="/login" variant="primary" size="lg">
          Log in
        </Button>
        <Button href="/signup" variant="secondary" size="lg">
          Sign up
        </Button>
        <Button href="/styleguide" variant="ghost" size="lg">
          View style guide
        </Button>
      </div>
    </main>
  );
}
