export default function sitemap() {
  const siteUrl = (
    process.env.NEXT_PUBLIC_SITE_URL || "http://localhost:3000"
  ).replace(/\/+$/, "");

  return [
    { url: `${siteUrl}/` },
    { url: `${siteUrl}/login` },
    { url: `${siteUrl}/signup` },
  ];
}
