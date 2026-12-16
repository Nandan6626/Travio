import { straightLineRoutes } from "@/lib/map/geo";

export const SAMPLE_MYSURU_STOPS = [
  {
    id: "mysuru-palace",
    name: "Mysuru Palace",
    lat: 12.3052,
    lon: 76.6552,
    day: 1,
    order: 1,
  },
  {
    id: "devaraja-market",
    name: "Devaraja Market",
    lat: 12.311,
    lon: 76.6527,
    day: 1,
    order: 2,
  },
  {
    id: "st-philomena",
    name: "St. Philomena's Cathedral",
    lat: 12.3209,
    lon: 76.6584,
    day: 1,
    order: 3,
  },
  {
    id: "chamundi-hills",
    name: "Chamundi Hills",
    lat: 12.2724,
    lon: 76.673,
    day: 2,
    order: 1,
  },
  {
    id: "brindavan-gardens",
    name: "Brindavan Gardens",
    lat: 12.4216,
    lon: 76.5727,
    day: 2,
    order: 2,
  },
];

export const SAMPLE_MYSURU_ROUTES = straightLineRoutes(SAMPLE_MYSURU_STOPS);
