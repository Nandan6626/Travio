export const MAX_PROMPT_LENGTH = 500;

export const ART_TYPES = ["palace", "beach", "fort", "hills", "ghats", "ruins"];

export function buildPlanUrl(text) {
  if (typeof text !== "string") return "/plan";
  const normalized = text
    .trim()
    .replace(/\s+/g, " ")
    .slice(0, MAX_PROMPT_LENGTH)
    .trim();
  if (!normalized) return "/plan";
  return `/plan?q=${encodeURIComponent(normalized)}`;
}

export const EXAMPLE_PROMPTS = [
  "Weekend in Mysuru for two",
  "4 days in Goa on a budget",
  "Family trip to Jaipur in December",
  "Hampi with lots of photo spots",
];

export const TRIP_IDEAS = [
  {
    slug: "mysuru-heritage",
    title: "Mysuru heritage weekend",
    place: "Mysuru",
    days: 2,
    tag: "Heritage",
    blurb:
      "Wander grand palaces, bustling markets, and filter-coffee lanes at a relaxed pace.",
    prompt:
      "Plan a 2-day heritage trip to Mysuru with palace visits, local food and a budget of ₹8,000 per person.",
    art: "palace",
  },
  {
    slug: "goa-beaches",
    title: "Goa beaches and food",
    place: "Goa",
    days: 4,
    tag: "Beaches",
    blurb:
      "Pair quiet southern coves with coastal spice lunches and golden-hour walks.",
    prompt:
      "Plan a 4-day trip to Goa with quiet beaches, local seafood spots and a mid-range budget.",
    art: "beach",
  },
  {
    slug: "jaipur-forts",
    title: "Jaipur forts and bazaars",
    place: "Jaipur",
    days: 3,
    tag: "Culture",
    blurb:
      "Climb sandstone hilltop forts by morning and explore colourful old-city bazaars.",
    prompt:
      "Plan a 3-day cultural trip to Jaipur with hilltop forts, old city bazaars and traditional Rajasthani food.",
    art: "fort",
  },
  {
    slug: "munnar-hills",
    title: "Munnar tea hills",
    place: "Munnar",
    days: 3,
    tag: "Nature",
    blurb:
      "Wind through misty Western Ghats ridges, terraced tea slopes, and quiet viewpoints.",
    prompt:
      "Plan a 3-day nature trip to Munnar with tea estates, sunrise viewpoints and cosy stays.",
    art: "hills",
  },
  {
    slug: "varanasi-ghats",
    title: "Varanasi ghats and food walks",
    place: "Varanasi",
    days: 2,
    tag: "Spiritual",
    blurb:
      "Experience dawn boat rides along river steps and sample classic street snacks at dusk.",
    prompt:
      "Plan a 2-day trip to Varanasi with sunrise ghat walks, evening river ceremonies and street food stops.",
    art: "ghats",
  },
  {
    slug: "hampi-ruins",
    title: "Hampi ruins by bicycle",
    place: "Hampi",
    days: 2,
    tag: "Adventure",
    blurb:
      "Pedal between boulder hills, carved stone temples, and sunlit riverside paths.",
    prompt:
      "Plan a 2-day bicycle trip around Hampi ruins with temple courtyards, sunset boulders and photo spots.",
    art: "ruins",
  },
];

export const STEPS = [
  {
    number: "01",
    title: "Tell us your trip",
    description:
      "Type your destination, days, and style just like a message to a friend.",
  },
  {
    number: "02",
    title: "AI agents plan it",
    description:
      "Places, daily routes, weather checks, and budget estimates are arranged for you.",
  },
  {
    number: "03",
    title: "Tweak and go",
    description:
      "Change any stop by chatting, save it as a trip, and share it with others.",
  },
];

export const FEATURES = [
  {
    icon: "calendar",
    title: "Day-by-day plan",
    description:
      "Clear morning, afternoon, and evening blocks paced around real travel times.",
    comingSoon: false,
  },
  {
    icon: "map-pin",
    title: "Live map with routes",
    description:
      "Follow every stop and daily route visually alongside your conversation.",
    comingSoon: false,
  },
  {
    icon: "sun",
    title: "Weather and budget checks",
    description:
      "Forecast-aware ideas and transparent trip estimates tailored to your currency.",
    comingSoon: false,
  },
  {
    icon: "users",
    title: "Plan with friends",
    description:
      "Share a read-only link or collaborate on upcoming group itineraries together.",
    comingSoon: true,
  },
];
