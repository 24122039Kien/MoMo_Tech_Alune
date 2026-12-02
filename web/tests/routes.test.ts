import { describe, expect, it } from "vitest";

import {
  copy,
  isActive,
  MORE_PAGE_ROUTES,
  ROUTES,
  SIDEBAR_ROUTES,
  TAB_ROUTES,
} from "@/lib/routes";

const byHref = (href: string) => ROUTES.find((r) => r.href === href)!;

describe("route list", () => {
  it("declares each screen once", () => {
    const hrefs = ROUTES.map((r) => r.href);
    expect(new Set(hrefs).size).toBe(hrefs.length);
  });

  it("has the five bottom tabs in order, each with an icon", () => {
    expect(TAB_ROUTES.map((r) => r.href)).toEqual([
      "/wallet",
      "/transactions",
      "/plan",
      "/goal",
      "/chat",
    ]);
    expect([...TAB_ROUTES, ...SIDEBAR_ROUTES].every((r) => r.icon)).toBe(true);
  });

  it("gives every /more entry a description in both languages", () => {
    for (const route of MORE_PAGE_ROUTES) {
      expect(route.description?.[0]).toBeTruthy();
      expect(route.description?.[1]).toBeTruthy();
    }
  });
});

describe("isActive", () => {
  it("lights a tab on its own page and its sub-pages", () => {
    expect(isActive("/goal", byHref("/goal"))).toBe(true);
    expect(isActive("/goal/123", byHref("/goal"))).toBe(true);
    expect(isActive("/piggy", byHref("/goal"))).toBe(true);
  });

  it("does not match a page that only starts with the same letters", () => {
    expect(isActive("/goals-old", byHref("/goal"))).toBe(false);
  });

  it("can ignore the sub-pages (desktop sidebar has its own entry)", () => {
    expect(isActive("/credit", byHref("/wallet"))).toBe(true);
    expect(isActive("/credit", byHref("/wallet"), false)).toBe(false);
  });
});

it("copy picks the language", () => {
  expect(copy(["Mục tiêu", "Goals"], false)).toBe("Mục tiêu");
  expect(copy(["Mục tiêu", "Goals"], true)).toBe("Goals");
});
