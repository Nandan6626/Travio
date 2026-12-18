import { NextResponse } from "next/server";
import { buildLoginRedirect } from "@/lib/auth/loginRedirect";
import { updateSession } from "@/lib/supabase/proxy";

const PROTECTED_PREFIXES = [
  "/dashboard",
  "/plan",
  "/trips",
  "/invite",
  "/explore",
  "/saved",
  "/profile",
  "/onboarding",
];

function isProtectedPath(pathname) {
  return PROTECTED_PREFIXES.some(
    (prefix) => pathname === prefix || pathname.startsWith(`${prefix}/`)
  );
}

export async function proxy(request) {
  const { response, claims } = await updateSession(request);
  const { pathname, search } = request.nextUrl;

  if (isProtectedPath(pathname) && !claims) {
    const redirectPath = buildLoginRedirect(pathname, search);
    return NextResponse.redirect(new URL(redirectPath, request.url));
  }

  if ((pathname === "/login" || pathname === "/signup") && claims) {
    const dashboardUrl = request.nextUrl.clone();
    dashboardUrl.pathname = "/dashboard";
    dashboardUrl.search = "";
    return NextResponse.redirect(dashboardUrl);
  }

  return response;
}

export const config = {
  matcher: [
    "/((?!_next/static|_next/image|favicon\\.ico|.*\\.(?:svg|png|jpg|jpeg|gif|webp)$).*)",
  ],
};
