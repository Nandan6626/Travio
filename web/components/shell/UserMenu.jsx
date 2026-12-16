import { connection } from "next/server";
import UserMenuButton from "@/components/shell/UserMenuButton";
import { getMeServer } from "@/lib/api/profile.server";
import { createClient } from "@/lib/supabase/server";

export default async function UserMenu() {
  await connection();

  const supabase = await createClient();
  if (!supabase) {
    return null;
  }

  const { data, error } = await supabase.auth.getClaims();
  const claims = !error && data?.claims ? data.claims : null;
  if (!claims) {
    return null;
  }

  const email = claims.email || "";
  let name =
    claims.user_metadata?.full_name || claims.user_metadata?.name || "";

  try {
    const profile = await getMeServer({ timeoutMs: 3000 });
    if (profile?.display_name) {
      name = profile.display_name;
    }
  } catch {
    // Keep email/metadata fallback if backend is unreachable.
  }

  return <UserMenuButton name={name} email={email} />;
}
