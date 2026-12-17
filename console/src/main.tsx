import { StrictMode } from "react";
import { createRoot } from "react-dom/client";
import { apiFetch, isPublic } from "./http";
import { useQuery, QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { BrowserRouter } from "react-router";
import { Workspace } from "./Workspace";
import "../identity.css";
import "../style.css";

const client = new QueryClient({
  defaultOptions: {
    queries: { retry: false, refetchOnWindowFocus: false },
  },
});

function PublicWorkspace() {
  const health = useQuery({
    queryKey: ["health"],
    queryFn: async ({ signal }) => {
      const response = await apiFetch("/healthz", {
        signal: AbortSignal.any([signal, AbortSignal.timeout(8000)]),
      });
      if (!response.ok || (await response.json()).status !== "ok") throw new Error();
      return true;
    },
    retry: 7,
    retryDelay: 3000,
    staleTime: Infinity,
  });
  if (health.data) return <Workspace />;
  return (
    <main className="container">
      <header className="archive-heading">
        <h1>Meditation Database</h1>
      </header>
      {health.isError ? (
        <p role="alert">
          Couldn’t reach the server.{" "}
          <button className="control" onClick={() => health.refetch()}>
            Try again
          </button>
        </p>
      ) : (
        <p role="status">Waking the server…</p>
      )}
    </main>
  );
}

createRoot(document.getElementById("root")!).render(
  <StrictMode>
    <QueryClientProvider client={client}>
      <BrowserRouter>{isPublic ? <PublicWorkspace /> : <Workspace />}</BrowserRouter>
    </QueryClientProvider>
  </StrictMode>,
);
