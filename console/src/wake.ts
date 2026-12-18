// How long the public site waits for a sleeping API, and what it tells the visitor.
// Render's free plan stops the API after 15 minutes without traffic; the first request
// after that took 72 s when measured on 2026-12-18. Wait twice that before giving up.
export const WAKE_DEADLINE_MS = 150_000;

// Below this, a reply is just a slow network, not a cold start: stay quiet.
export const QUIET_MS = 5_000;

export function keepWaiting(startedAt: number, now: number): boolean {
  return now - startedAt < WAKE_DEADLINE_MS;
}

export function formatElapsed(ms: number): string {
  const seconds = Math.floor(ms / 1000);
  return `${Math.floor(seconds / 60)}:${String(seconds % 60).padStart(2, "0")}`;
}

// The sentence for the live region. It changes once, so a screen reader announces it
// once; the ticking timer is shown beside it with formatElapsed, hidden from them.
export function wakeMessage(elapsedMs: number): string {
  if (elapsedMs < QUIET_MS) return "Connecting to the server…";
  return (
    "The server sleeps after 15 minutes without visitors. " +
    "Waking it usually takes about a minute."
  );
}
