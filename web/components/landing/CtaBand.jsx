import Link from "next/link";
import Button from "@/components/ui/Button";

export default function CtaBand() {
  return (
    <section className="bg-indigo py-14 text-white md:py-16">
      <div className="mx-auto flex max-w-4xl flex-col items-center gap-6 px-4 text-center md:px-8">
        <h2 className="text-3xl font-extrabold tracking-tight text-white md:text-4xl">
          Ready for your next trip?
        </h2>
        <div className="flex flex-wrap items-center justify-center gap-4">
          <Button
            href="/signup"
            variant="primary"
            size="lg"
            className="!bg-saffron !text-indigo hover:opacity-95"
          >
            Start planning
          </Button>
          <Link
            href="/login"
            className="inline-flex min-h-[44px] items-center px-3 font-heading text-sm font-medium text-white underline underline-offset-4 hover:opacity-90"
          >
            I already have an account
          </Link>
        </div>
      </div>
    </section>
  );
}
