import { Suspense } from "react";
import SavedClient from "@/components/saved/SavedClient";
import Spinner from "@/components/ui/Spinner";

export const metadata = {
  title: "Saved",
};

export default function SavedPage() {
  return (
    <Suspense
      fallback={
        <div className="flex items-center justify-center py-16">
          <Spinner size="lg" label="Loading saved places" />
        </div>
      }
    >
      <SavedClient />
    </Suspense>
  );
}
