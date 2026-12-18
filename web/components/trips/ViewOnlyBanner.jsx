"use client";

export default function ViewOnlyBanner({ ownerName = "the owner" }) {
  const displayName =
    typeof ownerName === "string" && ownerName.trim()
      ? ownerName.trim()
      : "the owner";

  return (
    <div
      data-print="hide"
      role="status"
      className="border-b border-border bg-bg px-4 py-2.5 text-xs text-text-muted md:px-6"
    >
      <p className="mx-auto max-w-4xl">
        <strong className="font-semibold text-text">View only:</strong> You can
        view this trip, like stops and comment. Ask {displayName} if you need to
        edit it.
      </p>
    </div>
  );
}
