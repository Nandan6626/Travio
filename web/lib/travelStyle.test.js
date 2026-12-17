import { describe, expect, it } from "vitest";
import {
  buildPutBody,
  profileToAnswers,
  QUESTIONS,
  summaryLabel,
  validateAnswers,
} from "./travelStyle";

describe("travelStyle quiz helpers", () => {
  it("defines 6 questions with non-empty valid option ids", () => {
    expect(QUESTIONS).toHaveLength(6);
    expect(QUESTIONS.map((q) => q.id)).toEqual([
      "pace",
      "interests",
      "budget_level",
      "food_pref",
      "travel_with",
      "avoid",
    ]);
    for (const q of QUESTIONS) {
      expect(q.options.length).toBeGreaterThan(0);
    }
  });

  it("validates single-choice steps as required", () => {
    expect(validateAnswers(0, { pace: "" }).valid).toBe(false);
    expect(validateAnswers(0, { pace: "relaxed" }).valid).toBe(true);
    expect(validateAnswers("budget_level", { budget_level: "invalid" }).valid).toBe(false);
    expect(validateAnswers("food_pref", { food_pref: "vegetarian" }).valid).toBe(true);
  });

  it("enforces interests between 1 and 4 and avoid between 0 and 4", () => {
    expect(validateAnswers("interests", { interests: [] }).valid).toBe(false);
    expect(validateAnswers("interests", { interests: ["food", "sights"] }).valid).toBe(true);
    expect(
      validateAnswers("interests", {
        interests: ["food", "sights", "nature", "temples", "shopping"],
      }).valid
    ).toBe(false);

    expect(validateAnswers("avoid", { avoid: [] }).valid).toBe(true);
    expect(
      validateAnswers("avoid", {
        avoid: ["long_walks", "early_mornings", "crowds", "spicy_food", "long_drives"],
      }).valid
    ).toBe(false);
  });

  it("builds summaryLabel matching backend formatting", () => {
    expect(
      summaryLabel({
        pace: "relaxed",
        interests: ["food", "nature"],
        budget_level: "mid",
        food_pref: "vegetarian",
      })
    ).toBe("Relaxed · Foodie · Mid-range · Vegetarian");

    expect(
      summaryLabel({
        pace: "packed",
        interests: ["sights"],
        budget_level: "premium",
        food_pref: "any",
      })
    ).toBe("Packed · Sightseeing · Premium");
  });

  it("maps answers cleanly with buildPutBody and profileToAnswers", () => {
    const body = buildPutBody({
      pace: "balanced",
      interests: ["food", "food", "culture"],
      budget_level: "mid",
      food_pref: "vegan",
      travel_with: "partner",
      avoid: ["early_mornings"],
    });
    expect(body).toEqual({
      pace: "balanced",
      interests: ["food", "culture"],
      budget_level: "mid",
      food_pref: "vegan",
      travel_with: "partner",
      avoid: ["early_mornings"],
    });
    expect(profileToAnswers(body)).toEqual(body);
  });
});
