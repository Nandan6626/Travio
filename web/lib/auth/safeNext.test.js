import { describe, expect, it } from "vitest";
import { safeNext } from "@/lib/auth/safeNext";

describe("safeNext()", () => {
  it("allows relative paths starting with a single slash", () => {
    expect(safeNext("/trips")).toBe("/trips");
    expect(safeNext("/dashboard?tab=1")).toBe("/dashboard?tab=1");
  });

  it("rejects absolute URLs, protocol-relative URLs, javascript URLs, empty, and null", () => {
    expect(safeNext("https://evil.com")).toBeNull();
    expect(safeNext("//evil.com")).toBeNull();
    expect(safeNext("javascript:alert(1)")).toBeNull();
    expect(safeNext("")).toBeNull();
    expect(safeNext(null)).toBeNull();
  });
});
