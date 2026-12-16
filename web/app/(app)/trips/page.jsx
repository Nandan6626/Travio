import TripList from "@/components/trips/TripList";

export const metadata = {
  title: "Trips",
};

export default function TripsPage() {
  return (
    <div className="space-y-6">
      <header className="space-y-1">
        <h1 className="font-heading text-3xl font-extrabold tracking-tight text-text">
          Your trips
        </h1>
        <p className="text-base text-text-muted">
          Saved itineraries ready to view and share.
        </p>
      </header>

      <TripList />
    </div>
  );
}
