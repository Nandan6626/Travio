export const NAV_ITEMS = [
  { href: "/dashboard", label: "Home", icon: "home", mobile: true },
  {
    href: "/plan",
    label: "New plan",
    shortLabel: "Plan",
    icon: "sparkle",
    mobile: true,
  },
  { href: "/trips", label: "Trips", icon: "suitcase", mobile: true },
  { href: "/explore", label: "Explore", icon: "compass", mobile: true },
  { href: "/saved", label: "Saved", icon: "heart", mobile: true },
  { href: "/profile", label: "Profile", icon: "user", mobile: false },
];

export function isActive(pathname, href) {
  if (!pathname || typeof pathname !== "string") return false;
  if (!href || typeof href !== "string") return false;
  return pathname === href || pathname.startsWith(`${href}/`);
}

export function getInitials(name, email) {
  if (typeof name === "string" && name.trim()) {
    const parts = name.trim().split(/\s+/);
    if (parts.length === 1) {
      return parts[0][0].toUpperCase();
    }
    return `${parts[0][0]}${parts[1][0]}`.toUpperCase();
  }
  if (typeof email === "string" && email.trim()) {
    return email.trim()[0].toUpperCase();
  }
  return "?";
}
