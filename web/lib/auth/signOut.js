import { createClient } from "@/lib/supabase/client";

export async function signOutAndRedirect(router) {
  const supabase = createClient();
  if (supabase) {
    const { error } = await supabase.auth.signOut();
    if (error) {
      return { error };
    }
  }
  router.replace("/login");
  router.refresh();
  return { error: null };
}
