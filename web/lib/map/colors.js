// Colours chosen to remain distinct and readable with white pin labels on both
// light (osm-bright) and dark (dark-matter-brown) map styles.
export const DAY_COLORS = [
  "#0B8480", // Day 1: deep teal (brand family)
  "#B45309", // Day 2: deep saffron/amber
  "#B8217E", // Day 3: magenta
  "#2563EB", // Day 4: blue
  "#15803D", // Day 5: green
  "#C2410C", // Day 6: burnt orange
  "#7C3AED", // Day 7: purple
];

export const CATEGORY_COLORS = {
  food: "#C2410C",
  sights: "#0B8480",
  stays: "#2563EB",
  nature: "#15803D",
  temples: "#B45309",
  shopping: "#B8217E",
};

export const ROUTE_CASING_COLORS = {
  light: "#FFFFFF",
  dark: "#0F1230",
};

export function dayColor(day) {
  const num = Number(day);
  const index = Number.isFinite(num) && num >= 1 ? Math.floor(num) - 1 : 0;
  return DAY_COLORS[index % DAY_COLORS.length];
}
