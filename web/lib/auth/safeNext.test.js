import { describe, expect, it } from "vitest";
import { safeNext } from "@/lib/auth/safeNext";

describe("safeNext()", () => {
  it("allows relative path with single-encoded query", () => {
    expect(safeNext("/plan?q=Goa%20trip")).toBe("/plan?q=Goa%20trip");
  });

  it("allows relative path with multiple query params", () => {
    expect(safeNext("/plan?q=3%20days%20in%20Coorg&x=1")).toBe(
      "/plan?q=3%20days%20in%20Coorg&x=1"
    );
  });

  it("allows relative invite link path", () => {
    expect(safeNext("/invite/AbCdEf1234567890_xyz")).toBe(
      "/invite/AbCdEf1234567890_xyz"
    );
  });

  it("allows relative path even when a query parameter contains //", () => {
    expect(safeNext("/plan?next=//evil.com")).toBe("/plan?next=//evil.com");
  });

  it("rejects protocol-relative URLs with query strings", () => {
    expect(safeNext("//evil.com?x=1")).toBeNull();
  });

  it("rejects paths containing backslashes", () => {
    expect(safeNext("/\\evil.com")).toBeNull();
  });

  it("rejects absolute https URLs", () => {
    expect(safeNext("https://evil.com/plan")).toBeNull();
  });

  it("rejects javascript: scheme", () => {
    expect(safeNext("javascript:alert(1)")).toBeNull();
  });

  it("rejects values containing newline or tab characters", () => {
    expect(safeNext("/plan\n?q=1")).toBeNull();
    expect(safeNext("/plan\t?q=1")).toBeNull();
  });

  it("rejects paths longer than 1000 characters", () => {
    expect(safeNext(`/${"a".repeat(2000)}`)).toBeNull();
  });

  it("rejects empty string, null, and undefined", () => {
    expect(safeNext("")).toBeNull();
    expect(safeNext(null)).toBeNull();
    expect(safeNext(undefined)).toBeNull();
  });
});
