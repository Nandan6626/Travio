export const SKIP_COOKIE_NAME = "travio_onboarding_skipped";

export const EMPTY_ANSWERS = {
  pace: "",
  interests: [],
  budget_level: "",
  food_pref: "",
  travel_with: "",
  avoid: [],
};

export const QUESTIONS = [
  {
    id: "pace",
    step: 1,
    title: "What pace feels right?",
    subtitle: "Choose how full each day should be.",
    type: "single",
    min: 1,
    max: 1,
    options: [
      {
        id: "relaxed",
        label: "Relaxed",
        description: "2–3 unhurried stops a day with breathing room.",
      },
      {
        id: "balanced",
        label: "Balanced",
        description: "3–4 well-paced stops with meal breaks.",
      },
      {
        id: "packed",
        label: "Packed",
        description: "5–6 highlights a day to fit as much in as possible.",
      },
    ],
  },
  {
    id: "interests",
    step: 2,
    title: "What do you enjoy most?",
    subtitle: "Pick 1 to 4 things to shape your stops.",
    type: "multi",
    min: 1,
    max: 4,
    options: [
      { id: "food", label: "Food", summaryLabel: "Foodie" },
      { id: "sights", label: "Sights", summaryLabel: "Sightseeing" },
      { id: "nature", label: "Nature", summaryLabel: "Nature" },
      { id: "temples", label: "Temples", summaryLabel: "Temples" },
      { id: "shopping", label: "Shopping", summaryLabel: "Shopping" },
      { id: "nightlife", label: "Nightlife", summaryLabel: "Nightlife" },
      { id: "adventure", label: "Adventure", summaryLabel: "Adventure" },
      { id: "culture", label: "Culture", summaryLabel: "Culture" },
    ],
  },
  {
    id: "budget_level",
    step: 3,
    title: "What is your usual travel budget?",
    subtitle: "Used as your default when you don't specify a budget.",
    type: "single",
    min: 1,
    max: 1,
    options: [
      {
        id: "budget",
        label: "Budget",
        description: "Around ₹2,500–₹4,500 per day (casual dining & smart stays).",
      },
      {
        id: "mid",
        label: "Mid-range",
        description: "Around ₹5,000–₹9,000 per day (comfortable stays & sit-down meals).",
      },
      {
        id: "premium",
        label: "Premium",
        description: "₹12,000+ per day (boutique stays & signature dining).",
      },
    ],
  },
  {
    id: "food_pref",
    step: 4,
    title: "Any food preferences?",
    subtitle: "Helps tailor restaurant stops and meal notes.",
    type: "single",
    min: 1,
    max: 1,
    options: [
      { id: "any", label: "Anything", description: "Open to all local specialties." },
      { id: "vegetarian", label: "Vegetarian", description: "Prioritize vegetarian-friendly spots." },
      { id: "vegan", label: "Vegan", description: "Look for plant-based menu options." },
      { id: "jain", label: "Jain", description: "Prefer Jain-friendly dining where possible." },
      { id: "non_veg_lover", label: "Non-veg lover", description: "Highlight regional seafood & meat dishes." },
    ],
  },
  {
    id: "travel_with",
    step: 5,
    title: "Who do you usually travel with?",
    subtitle: "Helps match vibe, pacing, and stop notes.",
    type: "single",
    min: 1,
    max: 1,
    options: [
      { id: "solo", label: "Solo", description: "Flexible solo-friendly spots." },
      { id: "partner", label: "Partner", description: "Scenic walks and relaxed dining." },
      { id: "friends", label: "Friends", description: "Lively cafés, markets, and sights." },
      { id: "family", label: "Family", description: "Easygoing favourites for all ages." },
      { id: "kids", label: "With kids", description: "Kid-friendly stops and steady breaks." },
    ],
  },
  {
    id: "avoid",
    step: 6,
    title: "Anything you prefer to avoid?",
    subtitle: "Optional — pick up to 4 (or leave blank).",
    type: "multi",
    min: 0,
    max: 4,
    options: [
      { id: "long_walks", label: "Long walks" },
      { id: "early_mornings", label: "Early mornings" },
      { id: "crowds", label: "Crowds" },
      { id: "spicy_food", label: "Spicy food" },
      { id: "long_drives", label: "Long drives" },
    ],
  },
];

const QUESTION_MAP = Object.fromEntries(QUESTIONS.map((q) => [q.id, q]));

export function optionLabel(questionId, optionId) {
  const q = QUESTION_MAP[questionId];
  if (!q) return String(optionId || "");
  const opt = q.options.find((o) => o.id === optionId);
  return opt ? opt.label : String(optionId || "");
}

export function validateAnswers(stepOrId, answers) {
  const q =
    typeof stepOrId === "number"
      ? QUESTIONS[stepOrId]
      : QUESTION_MAP[stepOrId];
  if (!q) return { valid: false, error: "Unknown step." };
  const data = answers || {};

  if (q.type === "single") {
    const val = data[q.id];
    const allowed = new Set(q.options.map((o) => o.id));
    if (!val || !allowed.has(val)) {
      return { valid: false, error: "Choose an option to continue." };
    }
    return { valid: true, error: "" };
  }

  const list = Array.isArray(data[q.id]) ? data[q.id] : [];
  const allowed = new Set(q.options.map((o) => o.id));
  const unique = [];
  for (const item of list) {
    if (!allowed.has(item)) {
      return { valid: false, error: "Unknown choice selected." };
    }
    if (!unique.includes(item)) unique.push(item);
  }
  if (unique.length < q.min) {
    return {
      valid: false,
      error: `Pick at least ${q.min} ${q.min === 1 ? "option" : "options"}.`,
    };
  }
  if (unique.length > q.max) {
    return {
      valid: false,
      error: `Pick up to ${q.max} options.`,
    };
  }
  return { valid: true, error: "" };
}

export function buildPutBody(answers) {
  const data = answers || {};
  return {
    pace: data.pace,
    interests: Array.isArray(data.interests) ? [...new Set(data.interests)] : [],
    budget_level: data.budget_level,
    food_pref: data.food_pref,
    travel_with: data.travel_with,
    avoid: Array.isArray(data.avoid) ? [...new Set(data.avoid)] : [],
  };
}

export function profileToAnswers(profile) {
  if (!profile || typeof profile !== "object") {
    return { ...EMPTY_ANSWERS };
  }
  return {
    pace: profile.pace || "",
    interests: Array.isArray(profile.interests) ? [...profile.interests] : [],
    budget_level: profile.budget_level || "",
    food_pref: profile.food_pref || "",
    travel_with: profile.travel_with || "",
    avoid: Array.isArray(profile.avoid) ? [...profile.avoid] : [],
  };
}

export function summaryLabel(profile) {
  if (!profile || typeof profile !== "object") return "";
  const parts = [];
  if (profile.pace) parts.push(optionLabel("pace", profile.pace));
  if (Array.isArray(profile.interests) && profile.interests.length > 0) {
    const first = QUESTION_MAP.interests.options.find(
      (o) => o.id === profile.interests[0]
    );
    parts.push(first?.summaryLabel || optionLabel("interests", profile.interests[0]));
  }
  if (profile.budget_level) {
    parts.push(optionLabel("budget_level", profile.budget_level));
  }
  if (profile.food_pref && profile.food_pref !== "any") {
    parts.push(optionLabel("food_pref", profile.food_pref));
  }
  return parts.join(" · ");
}

export function buildSkipCookieValue() {
  return `${SKIP_COOKIE_NAME}=1; Max-Age=31536000; Path=/; SameSite=Lax`;
}
