import { describe, expect, it } from "vitest";
import { buildLoginRedirect } from "@/lib/auth/loginRedirect";

describe("buildLoginRedirect()", () => {
  it("encodes pathname and search once into the next parameter", () => {
    const redirectUrl = buildLoginRedirect("/plan", "?q=Goa%20trip");
    expect(redirectUrl).toBe("/login?next=%2Fplan%3Fq%3DGoa%2520trip");

    const params = new URLSearchParams(redirectUrl.split("?")[1]);
    expect(params.get("next")).toBe("/plan?q=Goa%20trip");
  });
});
