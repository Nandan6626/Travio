import { describe, expect, it } from "vitest";
import {
  ART_TYPES,
  buildPlanUrl,
  EXAMPLE_PROMPTS,
  MAX_PROMPT_LENGTH,
  TRIP_IDEAS,
} from "@/lib/landing";

describe("buildPlanUrl()", () => {
  it("normalizes whitespace and encodes query text", () => {
    expect(buildPlanUrl("  Goa   trip  ")).toBe("/plan?q=Goa%20trip");
    expect(buildPlanUrl("   ")).toBe("/plan");
  });

  it("truncates prompts longer than 500 characters", () => {
    const longInput = "a".repeat(600);
    const url = buildPlanUrl(longInput);
    const decoded = decodeURIComponent(url.replace("/plan?q=", ""));
    expect(decoded.length).toBe(MAX_PROMPT_LENGTH);
  });

  it("safely encodes special characters like & and #", () => {
    const raw = "Coorg & Chikmagalur #coffee";
    const url = buildPlanUrl(raw);
    expect(url.startsWith("/plan?q=")).toBe(true);
    expect(decodeURIComponent(url.replace("/plan?q=", ""))).toBe(raw);
  });
});

describe("landing data", () => {
  it("defines 6 valid trip ideas with unique slugs and supported art", () => {
    expect(TRIP_IDEAS).toHaveLength(6);
    const slugs = TRIP_IDEAS.map((item) => item.slug);
    expect(new Set(slugs).size).toBe(6);

    for (const idea of TRIP_IDEAS) {
      expect(idea.prompt.trim().length).toBeGreaterThan(0);
      expect(idea.prompt.length).toBeLessThanOrEqual(MAX_PROMPT_LENGTH);
      expect(ART_TYPES).toContain(idea.art);
    }
  });

  it("defines 4 short example prompts <= 60 characters", () => {
    expect(EXAMPLE_PROMPTS).toHaveLength(4);
    for (const prompt of EXAMPLE_PROMPTS) {
      expect(prompt.length).toBeLessThanOrEqual(60);
    }
  });
});
