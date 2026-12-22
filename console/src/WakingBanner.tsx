import { useEffect, useState } from "react";
import { formatElapsed, QUIET_MS, wakeMessage } from "./wake";
import { useWake } from "./WakeContext";

export function WakingBanner({ note }: { note?: React.ReactNode }) {
  const { ready, failed, startedAt, retry } = useWake();
  const [now, setNow] = useState(() => Date.now());
  useEffect(() => {
    if (ready || failed) return;
    const timer = setInterval(() => setNow(Date.now()), 1000);
    return () => clearInterval(timer);
  }, [ready, failed]);
  if (ready) return null;
  const elapsed = Math.max(0, now - startedAt);
  if (failed)
    return (
      <div className="waking is-failed" role="alert">
        <p>
          <strong>Inward didn’t wake up in time.</strong> The server may be down. Please try
          again in a few minutes.
        </p>
        <button type="button" className="quiet-button" onClick={retry}>
          Try again
        </button>
      </div>
    );
  return (
    <div className="waking">
      <span className="breath" aria-hidden="true" />
      <div>
        <p role="status">
          <strong>Waking Inward.</strong> {wakeMessage(elapsed)}
        </p>
        {note && <p className="waking-note">{note}</p>}
      </div>
      {elapsed >= QUIET_MS && (
        <span className="waking-time" aria-hidden="true">
          {formatElapsed(elapsed)}
        </span>
      )}
    </div>
  );
}
