import { createContext, useContext } from "react";

// Whether the API is awake. The public site's server sleeps when idle; local builds are
// always ready. Pages stay usable while it wakes, and Ask holds a question until then.
export interface Wake {
  ready: boolean;
  failed: boolean;
  startedAt: number;
  retry: () => void;
}

export const WakeContext = createContext<Wake>({
  ready: true,
  failed: false,
  startedAt: 0,
  retry: () => {},
});

export const useWake = () => useContext(WakeContext);
