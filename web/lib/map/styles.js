export const MAP_ATTRIBUTION = "Powered by Geoapify";

export function getMapStyleUrl(theme, key) {
  const trimmedKey = typeof key === "string" ? key.trim() : "";
  if (!trimmedKey) {
    return null;
  }
  const styleName = theme === "dark" ? "dark-matter-brown" : "osm-bright";
  return `https://maps.geoapify.com/v1/styles/${styleName}/style.json?apiKey=${encodeURIComponent(trimmedKey)}`;
}
