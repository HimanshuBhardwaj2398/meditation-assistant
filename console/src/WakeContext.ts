import { createContext, useContext } from "react";

// Whether the API is awake. The public site's server sleeps when idle; local builds are
// always ready. Pages stay usable while it wakes, and Ask holds a question until then.
export interface Wake {
  ready: boolean;
  failed: boolean;
  startedAt: number;
  retry: () => void;
  /** The visitor closed the full-screen waking view; the small banner stays. */
  hidden: boolean;
  setHidden: (hidden: boolean) => void;
}

export const WakeContext = createContext<Wake>({
  ready: true,
  failed: false,
  startedAt: 0,
  retry: () => {},
  hidden: false,
  setHidden: () => {},
});

export const useWake = () => useContext(WakeContext);
