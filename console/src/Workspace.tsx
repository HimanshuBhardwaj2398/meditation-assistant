import { Manuscript, Meditation } from "./Emblems";
import { Guide, Releases } from "./Project";
import { lazy, Suspense, useEffect, useLayoutEffect, useRef, useState } from "react";
import { apiOrigin, isPublic } from "./http";
import { Link, Navigate, NavLink, useLocation, useNavigate } from "react-router";
import {
  ArrowRight,
  ArrowUpRight,
  NotebookPen,
  Telescope,
  Workflow,
  ChartColumn,
  ClipboardCheck,
  FilePlus2,
  House,
  Library,
  ListChecks,
  Menu,
  Search,
  X,
} from "lucide-react";
import { Workbench } from "./Workbench";
import { GitHubLink } from "./GitHubLink";
import { Landscape } from "./Landscape";
import "./home.css";

const Playground = lazy(() => import("./Playground"));
const Ask = lazy(() => import("./Ask"));
const Statistics = lazy(() => import("./Statistics"));

const sections = [
  {
    label: "Explore",
    description: "Browse Buddhist teachings.",
    Icon: Manuscript,
    links: [
      { path: "/reader", label: "Read the teachings", Icon: Manuscript },
      { path: "/statistics", label: "Library overview", Icon: ChartColumn },
    ],
  },
  {
    label: "Ask",
    description: "Find answers in the texts.",
    Icon: Meditation,
    links: [{ path: "/ask", label: "Ask the texts", Icon: Meditation }],
  },
  {
    label: "Research",
    description: "See how search works and what’s new.",
    Icon: Telescope,
    links: [
      { path: "/guide", label: "How it works", Icon: Workflow },
      { path: "/retrieval", label: "Compare searches", Icon: Search },
      { path: "/releases", label: "Releases & research", Icon: NotebookPen },
    ],
  },
  ...(!isPublic
    ? [
        {
          label: "Manage",
          description: "Add and organize texts.",
          Icon: Library,
          links: [
            { path: "/library", label: "Document library", Icon: Library },
            { path: "/ingest", label: "Add a document", Icon: FilePlus2 },
            { path: "/queue", label: "Processing queue", Icon: ListChecks },
            { path: "/validation", label: "Check documents", Icon: ClipboardCheck },
          ],
        },
      ]
    : []),
];

// A weekly rhythm of original prompts, using the reader’s local day.
const practices = [
  "Recall a moment today when you felt at ease. What helped?",
  "Before you open your next message, pause for one breath. Notice what you expect.",
  "During one conversation, listen until the other person finishes before planning your reply.",
  "Take a few steps slowly. Feel the weight shift from one foot to the other.",
  "Notice a moment of impatience today. Where do you feel it in your body?",
  "Think of someone who made your day easier. Find a small way to thank them.",
  "As you drink a glass of water, notice its temperature and the sensation of swallowing.",
];

function Home({ readerUrl }: { readerUrl: string }) {
  return (
    <main className="welcome">
      <Landscape>
        <GitHubLink />
      </Landscape>
      <div className="welcome-content">
        <h1>Inward</h1>
        <p className="purpose">
          Understand yourself more deeply and cultivate inner peace through Buddhist wisdom and
          daily practice.
        </p>
        <nav aria-label="Choose a path">
          {sections.map(({ label, description, links, Icon }) => (
            <Link key={label} to={links[0].path === "/reader" ? readerUrl : links[0].path}>
              <Icon size={27} strokeWidth={1.5} aria-hidden="true" />
              <span>
                <strong>{label}</strong>
                <span>{description}</span>
              </span>
              <ArrowRight size={21} strokeWidth={1.5} aria-hidden="true" />
            </Link>
          ))}
        </nav>
        <section className="daily-practice">
          <h2>Today’s practice</h2>
          <p>{practices[new Date().getDay()]}</p>
        </section>
      </div>
    </main>
  );
}

function Brand() {
  return <span className="archive-brand">Inward</span>;
}

function Navigation({ readerUrl, close }: { readerUrl: string; close?: () => void }) {
  return (
    <nav className="navigation" aria-label="Workspace">
      <NavLink to="/" end onClick={close}>
        <House size={18} aria-hidden="true" />
        Home
      </NavLink>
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
      title="Library tools"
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
            Loading research tools…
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
  const home = pathname === "/";
  const readerBookmark = isPublic && home && new URLSearchParams(search).has("document");
  const project = pathname === "/guide" || pathname === "/releases";
  const asking = pathname === "/ask";
  const retrieving = pathname === "/retrieval";
  const readingPlace = useRef({ url: "", top: 0 });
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
  // The reader unmounts on navigation. Restore only the same document and page.
  useLayoutEffect(() => {
    const place = readingPlace.current;
    window.scrollTo(0, reading && place.url === pathname + search ? place.top : 0);
    if (!reading) return;
    return () => {
      place.top = window.scrollY;
    };
  }, [pathname]);

  useLayoutEffect(() => {
    if (reading) readingPlace.current.url = pathname + search;
  }, [reading, pathname, search]);

  useEffect(() => {
    document.title = home ? "Inward" : (active?.label ?? "Read the teachings") + " · Inward";

    drawer.current?.close();
  }, [pathname, active, home]);

  // Keep old agent bookmarks useful while conversational mode is unavailable.
  if (pathname === "/chat") return <Navigate replace to={"/ask" + search} />;
  if (readerBookmark || (isPublic && !home && !active))
    return <Navigate replace to={"/reader" + search} />;

  if (standalone)
    return (
      <>
        <header className="topbar">
          <div className="container masthead">
            <Brand />
            <a className="docs-link" href={apiOrigin + "/docs"}>
              API docs <ArrowUpRight size={16} />
            </a>
            <GitHubLink />
          </div>
        </header>
        <Workbench />
      </>
    );

  return (
    <>
      {home && <Home readerUrl={readerUrl} />}
      {!home && (
        <header className="workspace-bar">
          <button
            type="button"
            aria-label="Open navigation"
            onClick={() => drawer.current?.showModal()}
          >
            <Menu />
          </button>
          <Link to="/" aria-label="Inward home" className="home-link">
            <Brand />
          </Link>
          <GitHubLink />
        </header>
      )}
      <div className="shell" hidden={home}>
        <aside className="sidebar">
          <Navigation readerUrl={readerUrl} />
        </aside>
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
          {project && (pathname === "/guide" ? <Guide /> : <Releases />)}
          {reading && <Workbench />}
          <ResearchTool active={asking} component={Ask} />
          <ResearchTool active={retrieving} component={Playground} />
          {isPublic ? (
            pathname === "/statistics" && (
              <Suspense fallback={<p role="status">Loading statistics…</p>}>
                <Statistics />
              </Suspense>
            )
          ) : (
            <Tools
              view={home || project || reading || asking || retrieving ? "" : pathname.slice(1)}
            />
          )}
        </div>
      </div>
    </>
  );
}
