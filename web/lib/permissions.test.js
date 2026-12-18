import { describe, expect, test } from "vitest";
import { canEdit, canManage, ROLE_RANK, roleLabel } from "@/lib/permissions";

describe("permissions helpers", () => {
  test("ROLE_RANK orders VIEWER < EDITOR < OWNER", () => {
    expect(ROLE_RANK.VIEWER).toBeLessThan(ROLE_RANK.EDITOR);
    expect(ROLE_RANK.EDITOR).toBeLessThan(ROLE_RANK.OWNER);
  });

  test("canEdit allows OWNER and EDITOR only", () => {
    expect(canEdit("OWNER")).toBe(true);
    expect(canEdit("EDITOR")).toBe(true);
    expect(canEdit("VIEWER")).toBe(false);
    expect(canEdit(undefined)).toBe(false);
  });

  test("canManage allows OWNER only", () => {
    expect(canManage("OWNER")).toBe(true);
    expect(canManage("EDITOR")).toBe(false);
    expect(canManage("VIEWER")).toBe(false);
    expect(canManage(undefined)).toBe(false);
  });

  test("roleLabel maps all roles cleanly", () => {
    expect(roleLabel("OWNER")).toBe("Owner");
    expect(roleLabel("EDITOR")).toBe("Can edit");
    expect(roleLabel("VIEWER")).toBe("View only");
    expect(roleLabel(undefined)).toBe("");
    expect(roleLabel(null)).toBe("");
  });
});
