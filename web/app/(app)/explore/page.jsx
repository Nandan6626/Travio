import { Suspense } from "react";
import ExploreClient from "@/components/explore/ExploreClient";
import Spinner from "@/components/ui/Spinner";

export const metadata = {
  title: "Explore",
};

export default function ExplorePage() {
  return (
    <div className="space-y-6">
      <div className="space-y-1">
        <h1 className="text-3xl font-extrabold tracking-tight text-text">
          Explore places
        </h1>
        <p className="text-base text-text-muted">
          Search a city and find food, sights and stays on a map.
        </p>
      </div>

      <Suspense
        fallback={
          <div className="flex min-h-[40vh] items-center justify-center">
            <Spinner size="md" />
          </div>
        }
      >
        <ExploreClient />
      </Suspense>
    </div>
  );
}
