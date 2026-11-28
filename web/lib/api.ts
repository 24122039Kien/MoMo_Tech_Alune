import type { components } from "./types.gen";

// Type lấy từ types.gen.ts (sinh tự động từ OpenAPI của backend: `npm run gen:types`).
export type HealthResponse = components["schemas"]["HealthResponse"];

const ENV_API_URL = process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000";

export function getApiUrl(): string {
  if (typeof window !== "undefined") {
    const host = window.location.hostname;
    if (host && host !== "localhost" && host !== "127.0.0.1") {
      try {
        const parsed = new URL(ENV_API_URL);
        if (parsed.hostname === "localhost" || parsed.hostname === "127.0.0.1") {
          parsed.hostname = host;
          return parsed.toString().replace(/\/$/, "");
        }
      } catch {
        return `http://${host}:8000`;
      }
    }
  }
  return ENV_API_URL;
}

export const API_URL = ENV_API_URL;

export async function apiGet<T>(path: string, init?: RequestInit): Promise<T> {
  const res = await fetch(`${getApiUrl()}${path}`, {
    ...init,
    headers: { Accept: "application/json", ...init?.headers },
  });
  if (!res.ok) {
    throw new Error(`GET ${path} failed with status ${res.status}`);
  }
  return (await res.json()) as T;
}

export function getHealth(signal?: AbortSignal): Promise<HealthResponse> {
  return apiGet<HealthResponse>("/api/health", { signal });
}
