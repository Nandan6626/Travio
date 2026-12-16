export function buildLoginRedirect(pathname, search = "") {
  const safePath = typeof pathname === "string" && pathname ? pathname : "/";
  const safeSearch = typeof search === "string" ? search : "";
  const params = new URLSearchParams({
    next: `${safePath}${safeSearch}`,
  });
  return `/login?${params.toString()}`;
}
