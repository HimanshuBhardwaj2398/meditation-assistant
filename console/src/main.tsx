import { StrictMode, useState } from "react";
import { createRoot } from "react-dom/client";
import { apiFetch, isPublic } from "./http";
import { useQuery, QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { BrowserRouter } from "react-router";
import { Workspace } from "./Workspace";
import { keepWaiting } from "./wake";
import { WakeContext } from "./WakeContext";
import "../identity.css";
import "../style.css";

const client = new QueryClient({
  defaultOptions: {
    queries: { retry: false, refetchOnWindowFocus: false },
  },
});

function PublicWorkspace() {
  const [startedAt, setStartedAt] = useState(() => Date.now());
  const [hidden, setHidden] = useState(false);
  const health = useQuery({
    queryKey: ["health", startedAt],
    queryFn: async ({ signal }) => {
      const response = await apiFetch("/healthz", {
        signal: AbortSignal.any([signal, AbortSignal.timeout(8000)]),
      });
      if (!response.ok || (await response.json()).status !== "ok") throw new Error();
      return true;
    },
    // Retry until a deadline in time, not a count of tries: a cold start is measured in
    // seconds, and how many tries fit in it depends on how each one fails.
    retry: () => keepWaiting(startedAt, Date.now()),
    retryDelay: 3000,
    staleTime: Infinity,
  });
  // Every page renders while the API wakes: Home, Why and How it works need nothing from
  // it, and the rest show a waking banner instead of an empty screen.
  return (
    <WakeContext.Provider
      value={{
        ready: Boolean(health.data),
        failed: health.isError,
        startedAt,
        retry: () => {
          setHidden(false);
          setStartedAt(Date.now());
        },
        hidden,
        setHidden,
      }}
    >
      <Workspace />
    </WakeContext.Provider>
  );
}

createRoot(document.getElementById("root")!).render(
  <StrictMode>
    <QueryClientProvider client={client}>
      <BrowserRouter>{isPublic ? <PublicWorkspace /> : <Workspace />}</BrowserRouter>
    </QueryClientProvider>
  </StrictMode>,
);
