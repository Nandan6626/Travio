"use client";

import Button from "@/components/ui/Button";
import Logo from "@/components/ui/Logo";

export default function ErrorPage({ reset }) {
  return (
    <main className="mx-auto flex min-h-screen max-w-xl flex-col items-start justify-center gap-5 px-6 py-16">
      <Logo size="md" />
      <div className="space-y-2">
        <h1 className="text-3xl font-extrabold tracking-tight text-text">
          Something went wrong
        </h1>
        <p className="text-base text-text-muted">
          An unexpected error occurred while rendering this page.
        </p>
      </div>
      <Button variant="primary" size="md" onClick={() => reset()}>
        Try again
      </Button>
    </main>
  );
}
