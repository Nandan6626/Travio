import { describe, expect, test } from "vitest";
import {
  expiryLabel,
  INVITE_ERROR_MESSAGES,
  inviteErrorMessage,
  inviteStatus,
  inviteUrl,
} from "@/lib/invite";

describe("invite helpers", () => {
  const fixedNow = Date.UTC(2026, 11, 18, 12, 0, 0);

  test("inviteUrl joins origin and urlPath cleanly", () => {
    expect(inviteUrl("http://localhost:3000/", "/invite/abc")).toBe(
      "http://localhost:3000/invite/abc"
    );
    expect(inviteUrl("", "invite/abc")).toBe("/invite/abc");
  });

  test("expiryLabel formats days remaining without calling Date.now", () => {
    const plus6d = new Date(fixedNow + 6 * 86400000 + 3600000).toISOString();
    const plus1d = new Date(fixedNow + 1 * 86400000 + 3600000).toISOString();
    const plus3h = new Date(fixedNow + 3 * 3600000).toISOString();
    const minus1h = new Date(fixedNow - 3600000).toISOString();

    expect(expiryLabel(plus6d, fixedNow)).toBe("Expires in 6 days");
    expect(expiryLabel(plus1d, fixedNow)).toBe("Expires in 1 day");
    expect(expiryLabel(plus3h, fixedNow)).toBe("Expires today");
    expect(expiryLabel(minus1h, fixedNow)).toBe("Expired");
  });

  test("inviteStatus derives revoked, expired, used_up and active (revoked beats expired)", () => {
    const future = new Date(fixedNow + 86400000).toISOString();
    const past = new Date(fixedNow - 60000).toISOString();

    expect(inviteStatus({ revoked_at: past, expires_at: future, use_count: 0, max_uses: 5 }, fixedNow)).toBe("revoked");
    expect(inviteStatus({ revoked_at: past, expires_at: past, use_count: 5, max_uses: 5 }, fixedNow)).toBe("revoked");
    expect(inviteStatus({ revoked_at: null, expires_at: past, use_count: 0, max_uses: 5 }, fixedNow)).toBe("expired");
    expect(inviteStatus({ revoked_at: null, expires_at: future, use_count: 5, max_uses: 5 }, fixedNow)).toBe("used_up");
    expect(inviteStatus({ revoked_at: null, expires_at: future, use_count: 1, max_uses: 5 }, fixedNow)).toBe("active");
  });

  test("inviteErrorMessage maps every API code to a friendly message", () => {
    for (const [code, msg] of Object.entries(INVITE_ERROR_MESSAGES)) {
      expect(inviteErrorMessage({ code })).toBe(msg);
    }
    expect(inviteErrorMessage(new Error("raw internal error"))).toBe(
      "Something went wrong. Please try again."
    );
  });
});
