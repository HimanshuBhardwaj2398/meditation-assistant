// Vite replaces this at build time. Local builds and the Node tests stay same-origin.
export const apiOrigin = import.meta.env?.VITE_API_URL?.replace(/\/$/, "") ?? "";
export const isPublic = import.meta.env?.MODE === "pages";

export class BusyError extends Error {}

export async function apiFetch(path: string, options?: RequestInit) {
  const response = await fetch(apiOrigin + path, options);
  if (response.status === 429) {
    const wait = Number(response.headers.get("Retry-After"));
    throw new BusyError(
      wait > 0 ? `Too many requests. Try again in ${wait} seconds.` : "Please try again shortly.",
    );
  }
  if (response.status === 503) {
    const body = await response.json().catch(() => null);
    throw new BusyError(
      body?.detail?.startsWith?.("Daily answer limit")
        ? "The daily answer limit has been reached. You can still search and read."
        : "This service is busy. Please try again shortly.",
    );
  }
  return response;
}
