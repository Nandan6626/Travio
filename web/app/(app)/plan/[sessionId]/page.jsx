import { Suspense } from "react";
import { notFound } from "next/navigation";
import PlanSessionClient from "@/components/plan/PlanSessionClient";
import PlanSkeleton from "@/components/plan/PlanSkeleton";
import { isUuid } from "@/lib/plan";

export const metadata = {
  title: "Your plan",
};

async function SessionLoader({ params }) {
  const resolved = await params;
  const sessionId = typeof resolved?.sessionId === "string" ? resolved.sessionId : "";
  if (!isUuid(sessionId)) {
    notFound();
  }
  return <PlanSessionClient sessionId={sessionId} />;
}

export default function PlanSessionPage({ params }) {
  return (
    <Suspense fallback={<PlanSkeleton />}>
      <SessionLoader params={params} />
    </Suspense>
  );
}
