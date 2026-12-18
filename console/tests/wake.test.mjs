import assert from "node:assert/strict";
import { test } from "node:test";
import { formatElapsed, keepWaiting, wakeMessage, WAKE_DEADLINE_MS } from "../src/wake.ts";

// Measured 2026-12-18 on Render's free plan: the first request after 15+ idle
// minutes answered in 72.4 s.
const MEASURED_COLD_START_MS = 72_400;

test("keeps waiting through a measured cold start, with headroom", () => {
  assert.equal(keepWaiting(0, MEASURED_COLD_START_MS), true);
  // The old banner gave up after about 85 s (8 tries of up to 8 s, 3 s apart).
  assert.equal(keepWaiting(0, 90_000), true);
  assert.ok(WAKE_DEADLINE_MS >= 2 * MEASURED_COLD_START_MS);
});

test("gives up once the deadline has passed", () => {
  assert.equal(keepWaiting(1_000, 1_000 + WAKE_DEADLINE_MS + 1), false);
});

test("formats elapsed time as minutes and seconds", () => {
  assert.equal(formatElapsed(0), "0:00");
  assert.equal(formatElapsed(34_900), "0:34");
  assert.equal(formatElapsed(MEASURED_COLD_START_MS), "1:12");
});

test("a quick answer gets a quiet message, a long wait an explanation", () => {
  assert.equal(wakeMessage(2_000), "Connecting to the server…");
  const slow = wakeMessage(34_000);
  assert.match(slow, /sleeps after 15 minutes/);
  assert.match(slow, /about a minute/);
  // Same text at 34 s and 70 s: the live region changes once, not every second.
  assert.equal(wakeMessage(70_000), slow);
});
