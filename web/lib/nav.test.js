import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";
import { describe, expect, it } from "vitest";
import { getInitials, isActive, NAV_ITEMS } from "@/lib/nav";

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const WEB_ROOT = path.resolve(__dirname, "..");

describe("isActive()", () => {
  it("matches exact routes and nested subroutes without false prefix matches", () => {
    expect(isActive("/trips", "/trips")).toBe(true);
    expect(isActive("/trips/123", "/trips")).toBe(true);
    expect(isActive("/planner", "/plan")).toBe(false);
    expect(isActive("/", "/dashboard")).toBe(false);
    expect(isActive(null, "/dashboard")).toBe(false);
    expect(isActive("", "/dashboard")).toBe(false);
  });
});

describe("getInitials()", () => {
  it("extracts up to two uppercase initials from name or falls back to email", () => {
    expect(getInitials("Nandan Naik")).toBe("NN");
    expect(getInitials("  asha  ")).toBe("A");
    expect(getInitials("Ravi Kumar Shetty")).toBe("RK");
    expect(getInitials(null, "x@y.com")).toBe("X");
    expect(getInitials(null, null)).toBe("?");
  });
});

describe("NAV_ITEMS", () => {
  it("has valid unique paths, 5 mobile items, and matching (app) pages", () => {
    const hrefs = NAV_ITEMS.map((item) => item.href);
    expect(hrefs.every((href) => href.startsWith("/"))).toBe(true);
    expect(new Set(hrefs).size).toBe(hrefs.length);
    expect(NAV_ITEMS.filter((item) => item.mobile).length).toBe(5);

    for (const item of NAV_ITEMS) {
      if (item.href === "/dashboard" || item.href === "/profile") continue;
      const segment = item.href.replace(/^\//, "");
      const pagePath = path.resolve(WEB_ROOT, "app", "(app)", segment, "page.jsx");
      expect(fs.existsSync(pagePath)).toBe(true);
    }
  });
});
