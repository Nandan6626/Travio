import ComingSoon from "@/components/shell/ComingSoon";

export const metadata = {
  title: "Trips",
};

export default function TripsPage() {
  return (
    <ComingSoon
      icon="suitcase"
      title="Your trips"
      description="All your saved trips and planning chats—from Mysuru weekend getaways to Goa itineraries—will show here."
      badge="Coming in W15"
    />
  );
}
