"use client";

import { useState } from "react";
import { useRouter } from "next/navigation";
import Button from "@/components/ui/Button";
import { signOutAndRedirect } from "@/lib/auth/signOut";

export default function LogoutButton() {
  const router = useRouter();
  const [loading, setLoading] = useState(false);

  async function handleLogout() {
    setLoading(true);
    const { error } = await signOutAndRedirect(router);
    if (error) {
      setLoading(false);
    }
  }

  return (
    <Button
      variant="secondary"
      size="md"
      loading={loading}
      onClick={handleLogout}
    >
      Log out
    </Button>
  );
}
