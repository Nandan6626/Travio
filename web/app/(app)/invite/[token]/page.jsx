import { Suspense } from "react";
import { notFound } from "next/navigation";
import InviteAccept from "@/components/invite/InviteAccept";
import Spinner from "@/components/ui/Spinner";

export const metadata = {
  title: "Join a trip",
  robots: { index: false, follow: false },
  referrer: "no-referrer",
};

async function InviteLoader({ params }) {
  const resolved = await params;
  const token = typeof resolved?.token === "string" ? resolved.token.trim() : "";
  if (!token) {
    notFound();
  }
  return <InviteAccept token={token} />;
}

export default function InvitePage({ params }) {
  return (
    <Suspense
      fallback={
        <div className="flex items-center justify-center py-16">
          <Spinner size="lg" label="Loading invite" />
        </div>
      }
    >
      <InviteLoader params={params} />
    </Suspense>
  );
}
