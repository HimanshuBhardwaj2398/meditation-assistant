import { useEffect, useRef, useState } from "react";
import { createPortal } from "react-dom";
import { Link } from "react-router";
import { X } from "lucide-react";
import { formatElapsed, QUIET_MS, wakeMessage } from "./wake";
import { useWake } from "./WakeContext";
import { practices } from "./practices";

// One breath: in for 4 s, out for 6 s. A longer out-breath is the usual calming rhythm.
const IN_MS = 4000;
const OUT_MS = 6000;
// The measured cold start was 72 s; the bar fills toward that, then waits near the end.
const EXPECTED_MS = 75_000;
const REDUCED = "(prefers-reduced-motion: reduce)";

function useBreath(running: boolean) {
  const [phase, setPhase] = useState<"in" | "out">("in");
  const [count, setCount] = useState(0);
  useEffect(() => {
    if (!running) return;
    const timer = setTimeout(
      () => {
        if (phase === "out") setCount((n) => n + 1);
        setPhase(phase === "in" ? "out" : "in");
      },
      phase === "in" ? IN_MS : OUT_MS,
    );
    return () => clearTimeout(timer);
  }, [phase, running]);
  return { phase, count };
}

// A full-screen, blurred pause while the free server wakes: a guided breath to follow,
// the real wait shown honestly, and a way out to keep reading.
export function WakingOverlay({ note }: { note?: string }) {
  const { ready, failed, startedAt, retry, setHidden } = useWake();
  const [now, setNow] = useState(() => Date.now());
  const [awake, setAwake] = useState(false);
  const [gone, setGone] = useState(ready);
  const close = useRef<HTMLButtonElement>(null);
  const { phase, count } = useBreath(!failed && !awake);
  const [prompt, setPrompt] = useState(() => new Date().getDay());

  useEffect(() => {
    if (ready || failed) return;
    const timer = setInterval(() => setNow(Date.now()), 1000);
    return () => clearInterval(timer);
  }, [ready, failed]);
  // Change the reflection every two breaths.
  useEffect(() => {
    if (count && count % 2 === 0) setPrompt((n) => (n + 1) % practices.length);
  }, [count]);
  // Say it is awake for a moment, then fade away and let the page take over.
  useEffect(() => {
    if (!ready || gone) return;
    setAwake(true);
    const timer = setTimeout(() => setGone(true), 1400);
    return () => clearTimeout(timer);
  }, [ready, gone]);
  // Modal while shown: the page behind is blurred and out of reach of focus.
  useEffect(() => {
    if (gone) return;
    const root = document.getElementById("root");
    root?.setAttribute("inert", "");
    close.current?.focus();
    function escape(event: KeyboardEvent) {
      if (event.key === "Escape") setHidden(true);
    }
    document.addEventListener("keydown", escape);
    return () => {
      root?.removeAttribute("inert");
      document.removeEventListener("keydown", escape);
    };
  }, [gone]);

  if (gone) return null;
  const elapsed = Math.max(0, now - startedAt);
  const progress = Math.min(0.94, elapsed / EXPECTED_MS);
  const still = matchMedia(REDUCED).matches;
  return createPortal(
    <div
      className={"wake-overlay" + (awake ? " is-awake" : "")}
      role="dialog"
      aria-modal="true"
      aria-labelledby="wake-title"
      aria-describedby="wake-message"
    >
      <button
        ref={close}
        type="button"
        className="wake-close"
        aria-label="Hide and keep browsing"
        onClick={() => setHidden(true)}
      >
        <X size={20} aria-hidden="true" />
      </button>
      <div className="wake-stage">
        <div
          className={"wake-orb is-" + (awake ? "in" : phase) + (still ? " is-still" : "")}
          aria-hidden="true"
        >
          <span className="wake-ring r1" />
          <span className="wake-ring r2" />
          <span className="wake-ring r3" />
          <span className="wake-core">
            {failed ? "Pause" : awake ? "Welcome" : phase === "in" ? "Breathe in" : "Breathe out"}
          </span>
        </div>
        <div className="wake-copy">
          <h2 id="wake-title">
            {failed ? "Inward didn’t wake up" : awake ? "Inward is awake" : "Inward is waking up"}
          </h2>
          {failed ? (
            <p id="wake-message" role="alert">
              The server didn’t answer in time, so it may be down. Please try again in a few
              minutes.
            </p>
          ) : (
            <p id="wake-message" role="status">
              {awake ? "Opening your page…" : wakeMessage(elapsed)}
            </p>
          )}
          {!failed && !awake && (
            <>
              <p className="wake-invite">
                Breathe with the circle while you wait.
                {count > 0 && (
                  <span className="wake-count">
                    {" "}
                    {count} {count === 1 ? "breath" : "breaths"} so far.
                  </span>
                )}
              </p>
              {note && <p className="wake-note">{note}</p>}
              <div
                className="wake-progress"
                role="progressbar"
                aria-label="Waking progress"
                aria-valuemin={0}
                aria-valuemax={100}
                aria-valuenow={Math.round(progress * 100)}
              >
                <span style={{ transform: `scaleX(${progress})` }} />
              </div>
              {elapsed >= QUIET_MS && (
                <p className="wake-time" aria-hidden="true">
                  {formatElapsed(elapsed)} · usually about a minute
                </p>
              )}
              <figure className="wake-reflection">
                <figcaption>While you wait</figcaption>
                <p key={prompt}>{practices[prompt]}</p>
              </figure>
            </>
          )}
          <div className="wake-actions">
            {failed && (
              <button type="button" className="wake-primary" onClick={retry}>
                Try again
              </button>
            )}
            {!awake && (
              <>
                <button type="button" className="wake-secondary" onClick={() => setHidden(true)}>
                  Keep browsing
                </button>
                <Link className="wake-link" to="/why" onClick={() => setHidden(true)}>
                  Read Why Inward meanwhile
                </Link>
              </>
            )}
          </div>
        </div>
      </div>
    </div>,
    document.body,
  );
}
