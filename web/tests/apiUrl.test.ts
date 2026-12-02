import { afterEach, describe, expect, it, vi } from "vitest";

// ENV_API_URL is read when lib/api.ts loads: set the variable, then import a fresh copy
async function apiWith(url: string | undefined) {
  vi.resetModules();
  if (url === undefined) vi.stubEnv("NEXT_PUBLIC_API_URL", undefined as unknown as string);
  else vi.stubEnv("NEXT_PUBLIC_API_URL", url);
  return import("@/lib/api");
}

afterEach(() => vi.unstubAllEnvs());

describe("backend address", () => {
  it("is empty (same origin) when a reverse proxy serves /api", async () => {
    // Was http://<host>:8000: closed behind Caddy and blocked as mixed content on https
    const api = await apiWith("");
    expect(api.getApiUrl()).toBe("");
  });

  it("drops a trailing slash", async () => {
    const api = await apiWith("https://alune-api.onrender.com/");
    expect(api.getApiUrl()).toBe("https://alune-api.onrender.com");
  });
});
