import ComingSoon from "@/components/shell/ComingSoon";

export const metadata = {
  title: "Saved",
};

export default function SavedPage() {
  return (
    <ComingSoon
      icon="heart"
      title="Saved places"
      description="Places you heart in Goa, Jaipur, or anywhere you plan to visit will be collected here."
      badge="Coming in W20"
    />
  );
}
