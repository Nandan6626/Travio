import Spinner from "@/components/ui/Spinner";

export default function AppLoading() {
  return (
    <div className="flex min-h-[40vh] items-center justify-center">
      <Spinner size="md" />
    </div>
  );
}
