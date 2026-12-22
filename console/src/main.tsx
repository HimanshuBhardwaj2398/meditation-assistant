import { GitHubLink } from "./GitHubLink";
import { StrictMode, useEffect, useRef, useState } from "react";
import { createRoot } from "react-dom/client";
import { apiFetch, isPublic } from "./http";
import { useQuery, QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { BrowserRouter, useLocation } from "react-router";
import { Workspace } from "./Workspace";
import { formatElapsed, keepWaiting, QUIET_MS, wakeMessage } from "./wake";
import "../identity.css";
import "../style.css";

const client = new QueryClient({
  defaultOptions: {
    queries: { retry: false, refetchOnWindowFocus: false },
  },
});

function PublicWorkspace() {
  const { pathname } = useLocation();
  const startedAt = useRef(Date.now());
  const [now, setNow] = useState(() => Date.now());
  const health = useQuery({
    queryKey: ["health"],
    queryFn: async ({ signal }) => {
      const response = await apiFetch("/healthz", {
        signal: AbortSignal.any([signal, AbortSignal.timeout(8000)]),
      });
      if (!response.ok || (await response.json()).status !== "ok") throw new Error();
      return true;
    },
    // Retry until a deadline in time, not a count of tries: a cold start is measured in
    // seconds, and how many tries fit in it depends on how each one fails.
    retry: () => keepWaiting(startedAt.current, Date.now()),
    retryDelay: 3000,
    staleTime: Infinity,
  });
  const local = ["/", "/why", "/about", "/guide", "/technical", "/releases"].includes(pathname);
  const waiting = !local && !health.data && !health.isError;
  useEffect(() => {
    if (!waiting) return;
    const timer = setInterval(() => setNow(Date.now()), 1000);
    return () => clearInterval(timer);
  }, [waiting]);

  // The welcome screen is local and can display while the API wakes up.
  if (local || health.data) return <Workspace />;
  const elapsed = now - startedAt.current;
  const retry = () => {
    startedAt.current = Date.now();
    setNow(startedAt.current);
    health.refetch();
  };
  return (
    <>
      <header className="workspace-bar">
        <a className="home-link archive-brand" href="/">Inward</a>
        <GitHubLink />
      </header>
      <main className="container">
        {health.isError ? (
          <p role="alert">
            The server didn’t answer in time, so it may be down. Try again in a few minutes.{" "}
            <button className="control" onClick={retry}>
              Try again
            </button>
          </p>
        ) : (
          <>
            <p role="status">{wakeMessage(elapsed)}</p>
            {elapsed >= QUIET_MS && <p aria-hidden="true">{formatElapsed(elapsed)} so far</p>}
          </>
        )}
      </main>
    </>
  );
}

createRoot(document.getElementById("root")!).render(
  <StrictMode>
    <QueryClientProvider client={client}>
      <BrowserRouter>{isPublic ? <PublicWorkspace /> : <Workspace />}</BrowserRouter>
    </QueryClientProvider>
  </StrictMode>,
);
