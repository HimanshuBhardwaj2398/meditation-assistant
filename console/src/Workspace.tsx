import { lazy, Suspense, useEffect, useRef, useState } from "react";
import { apiOrigin, isPublic } from "./http";
import { Navigate, NavLink, useLocation, useNavigate } from "react-router";
import {
  ArrowUpRight,
  BookOpen,
  ChartColumn,
  ClipboardCheck,
  FilePlus2,
  Library,
  ListChecks,
  Menu,
  MessageSquare,
  Search,
  X,
} from "lucide-react";
import { Workbench } from "./Workbench";

const Playground = lazy(() => import("./Playground"));
const Ask = lazy(() => import("./Ask"));
const Statistics = lazy(() => import("./Statistics"));
const Chat = lazy(() => import("./Chat"));

const sections = isPublic
  ? [
      {
        label: "Library",
        links: [
          { path: "/reader", label: "Corpus Workbench", Icon: BookOpen },
          { path: "/statistics", label: "Statistics", Icon: ChartColumn },
        ],
      },
      {
        label: "Research",
        links: [
          { path: "/ask", label: "Ask the texts", Icon: Library },
          { path: "/chat", label: "Agent chat", Icon: MessageSquare },
          { path: "/retrieval", label: "RAG Playground", Icon: Search },
        ],
      },
    ]
  : [
      {
        label: "Library",
        links: [
          { path: "/reader", label: "Corpus Workbench", Icon: BookOpen },
          { path: "/library", label: "Document library", Icon: Library },
          { path: "/", label: "Add a document", Icon: FilePlus2 },
          { path: "/queue", label: "Processing queue", Icon: ListChecks },
        ],
      },
      {
        label: "Research",
        links: [
          { path: "/retrieval", label: "RAG Playground", Icon: Search },
          { path: "/chat", label: "Agent Playground", Icon: MessageSquare },
        ],
      },
      {
        label: "Corpus tools",
        links: [
          { path: "/statistics", label: "Statistics", Icon: ChartColumn },
          { path: "/validation", label: "Validation", Icon: ClipboardCheck },
        ],
      },
    ];

function Brand() {
  return (
    <span className="archive-brand">
      <span className="archive-mark" aria-hidden="true" />
      Meditation Database
    </span>
  );
}

function Navigation({ readerUrl, close }: { readerUrl: string; close?: () => void }) {
  return (
    <nav className="navigation" aria-label="Workspace">
      {sections.map(({ label, links }) => (
        <section key={label}>
          <h2>{label}</h2>
          {links.map(({ path, label, Icon }) => (
            <NavLink key={path} to={path === "/reader" ? readerUrl : path} end onClick={close}>
              <Icon size={18} aria-hidden="true" />
              {label}
            </NavLink>
          ))}
        </section>
      ))}
      <a href={apiOrigin + "/docs"} target="_blank" rel="noopener" className="api-link">
        API docs <ArrowUpRight size={16} aria-hidden="true" />
      </a>
    </nav>
  );
}

// Keep one Streamlit session alive as the user moves between the remaining tools.
function Tools({ view }: { view: string }) {
  const frame = useRef<HTMLIFrameElement>(null);
  const navigate = useNavigate();
  const { state } = useLocation();
  const documentId = view === "library" ? state?.documentId : undefined;
  const [initialView, setInitialView] = useState(view);
  useEffect(() => {
    if (!view) return;
    if (!initialView) setInitialView(view);
    const sendView = () =>
      frame.current?.contentWindow?.postMessage(
        { type: "workspace-view", view, documentId },
        window.location.origin,
      );
    function receive(event: MessageEvent) {
      if (event.origin !== window.location.origin || event.source !== frame.current?.contentWindow)
        return;
      if (event.data?.type !== "workspace-ready") return;
      if (documentId && event.data.documentId === documentId)
        navigate("/library", { replace: true });
      else sendView();
    }
    window.addEventListener("message", receive);
    sendView();
    return () => window.removeEventListener("message", receive);
  }, [view, initialView, navigate, documentId]);

  if (!initialView) return null;
  return (
    <iframe
      ref={frame}
      hidden={!view}
      className="tool-frame"
      title="Corpus tools"
      src={`/tools/?embed=true&view=${initialView}`}
    />
  );
}

// Load on first visit, then preserve the draft and results across sidebar navigation.
function ResearchTool({
  active,
  component: Component,
}: {
  active: boolean;
  component: React.ComponentType<{ active: boolean }>;
}) {
  const [visited, setVisited] = useState(active);
  useEffect(() => {
    if (active) setVisited(true);
  }, [active]);
  if (!visited && !active) return null;
  return (
    <Suspense
      fallback={
        active && (
          <p role="status" className="container">
            Loading playground…
          </p>
        )
      }
    >
      <Component active={active} />
    </Suspense>
  );
}

export function Workspace() {
  const { pathname, search } = useLocation();
  const chatting = pathname === "/chat";
  const retrieving = pathname === "/retrieval";
  const [readerUrl, setReaderUrl] = useState("/reader");
  useEffect(() => {
    if (pathname === "/reader") setReaderUrl(pathname + search);
  }, [pathname, search]);
  const drawer = useRef<HTMLDialogElement>(null);
  const standalone = pathname.startsWith("/workbench");
  const reading = standalone || pathname === "/reader";
  const active = sections
    .flatMap((section) => section.links)
    .find((link) => link.path === pathname);
  useEffect(() => {
    document.title = (active?.label ?? "Corpus Workbench") + " · Meditation Database";
    window.scrollTo(0, 0);
    drawer.current?.close();
  }, [pathname, active]);

  if (isPublic && !active) return <Navigate replace to={"/reader" + search} />;

  if (standalone)
    return (
      <>
        <header className="topbar">
          <div className="container masthead">
            <Brand />
            <a className="docs-link" href={apiOrigin + "/docs"}>
              API docs <ArrowUpRight size={16} />
            </a>
          </div>
        </header>
        <Workbench />
      </>
    );

  return (
    <div className="shell">
      <aside className="sidebar">
        <Brand />
        <Navigation readerUrl={readerUrl} />
      </aside>
      <header className="mobile-bar">
        <button
          type="button"
          aria-label="Open navigation"
          onClick={() => drawer.current?.showModal()}
        >
          <Menu />
        </button>
        <Brand />
      </header>
      <dialog ref={drawer} className="drawer" aria-label="Workspace navigation">
        <div className="flex items-center justify-between gap-3">
          <Brand />
          <button aria-label="Close navigation" onClick={() => drawer.current?.close()}>
            <X />
          </button>
        </div>
        <Navigation readerUrl={readerUrl} close={() => drawer.current?.close()} />
      </dialog>
      <div className="page">
        {reading && <Workbench />}
        <ResearchTool active={chatting} component={Chat} />
        <ResearchTool active={retrieving} component={Playground} />
        {isPublic ? (
          <>
            <ResearchTool active={pathname === "/ask"} component={Ask} />
            {pathname === "/statistics" && (
              <Suspense fallback={<p role="status">Loading statistics…</p>}>
                <Statistics />
              </Suspense>
            )}
          </>
        ) : (
          <Tools view={reading || chatting || retrieving ? "" : pathname.slice(1) || "ingest"} />
        )}
      </div>
    </div>
  );
}
