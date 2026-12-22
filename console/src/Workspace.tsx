import { Guide } from "./Project";
import { lazy, Suspense, useEffect, useLayoutEffect, useRef, useState } from "react";
import { apiOrigin, isPublic } from "./http";
import { Link, Navigate, NavLink, useLocation, useNavigate } from "react-router";
import { ArrowRight, ArrowUp, ArrowUpRight } from "lucide-react";
import { Workbench } from "./Workbench";
import { GitHubLink } from "./GitHubLink";
import { Landscape } from "./Landscape";
import { starters } from "./askStarters";
import { todaysPractice } from "./practices";
import { feedbackUrl, Why } from "./Why";
import { useWake } from "./WakeContext";
import { WakingBanner } from "./WakingBanner";
import { WakingOverlay } from "./WakingOverlay";
import "./home.css";

const Playground = lazy(() => import("./Playground"));
const Ask = lazy(() => import("./Ask"));

// Every route the shell knows, with its tab title. Anything else in public mode opens the reader.
const titles: Record<string, string> = {
  "/ask": "Ask",
  "/reader": "Read the teachings",
  "/why": "Why Inward",
  "/guide": "How it works",
  "/retrieval": "Compare searches",
  ...(!isPublic && {
    "/library": "Document library",
    "/ingest": "Add a document",
    "/queue": "Processing queue",
    "/validation": "Check documents",
  }),
};
const groups = [
  [
    { path: "/guide", label: "How it works" },
    { path: "/retrieval", label: "Compare searches" },
  ],
  ...(!isPublic
    ? [
        [
          { path: "/library", label: "Library" },
          { path: "/ingest", label: "Add a document" },
          { path: "/queue", label: "Queue" },
          { path: "/validation", label: "Checks" },
        ],
      ]
    : []),
];

function Home({ readerUrl }: { readerUrl: string }) {
  const navigate = useNavigate();
  const [question, setQuestion] = useState("");
  const ask = (text: string) => text.trim() && navigate("/ask", { state: { ask: text.trim() } });
  return (
    <main className="welcome">
      <Landscape />
      <div className="welcome-content">
        <h1>
          <span>Wanting more.</span> <span>Comparing.</span> <span>Feeling stuck.</span>
        </h1>
        <p className="purpose">
          These loops are as old as people are. Ask Inward about what you are going through, and it
          answers from the Buddha’s early teachings, with every passage shown.
        </p>
        <form
          className="home-ask"
          onSubmit={(event) => {
            event.preventDefault();
            ask(question);
          }}
        >
          <label htmlFor="home-question" className="sr-only">
            What is on your mind?
          </label>
          <input
            id="home-question"
            value={question}
            maxLength={1000}
            autoComplete="off"
            placeholder="What is on your mind?"
            aria-describedby="home-privacy"
            onChange={(event) => setQuestion(event.target.value)}
          />
          <button className="icon-button" aria-label="Ask" disabled={!question.trim()}>
            <ArrowUp size={20} aria-hidden="true" />
          </button>
        </form>
        <p id="home-privacy" className="home-privacy">
          Questions go to an AI service, so leave out names and personal details.
        </p>
        <div className="home-chips">
          <span>Or try</span>
          {[starters[1], starters[0], starters[2]].map(({ theme, question }) => (
            <button key={theme} type="button" onClick={() => ask(question)}>
              {question}
            </button>
          ))}
        </div>
        <nav className="doors" aria-label="More ways in">
          <Link to={readerUrl}>
            <span>
              <strong>Read the teachings</strong>
              <span>4,050 discourses in plain English, with places to start.</span>
            </span>
            <ArrowRight size={20} strokeWidth={1.5} aria-hidden="true" />
          </Link>
          <Link to="/why">
            <span>
              <strong>Why Inward</strong>
              <span>What this is, who it is for, and where it is going.</span>
            </span>
            <ArrowRight size={20} strokeWidth={1.5} aria-hidden="true" />
          </Link>
        </nav>
        <section className="daily-practice">
          <h2>Today’s practice</h2>
          <p>{todaysPractice()}</p>
        </section>
        <footer className="home-note">
          <p>
            Inward is an early version and still changing. Answers are written by AI from the
            texts, and every passage is there to check.
          </p>
          <p>
            <a href={feedbackUrl} target="_blank" rel="noopener noreferrer">
              Share feedback
            </a>
            <span aria-hidden="true"> · </span>
            <Link to="/guide">How it works</Link>
          </p>
        </footer>
      </div>
    </main>
  );
}

function Brand() {
  return <span className="archive-brand">Inward</span>;
}

function TopBar({ readerUrl, home }: { readerUrl: string; home: boolean }) {
  const { pathname } = useLocation();
  const group = groups.find((links) => links.some((link) => link.path === pathname));
  const how = pathname === "/guide" || pathname === "/retrieval";
  const manage = !isPublic && groups[1]?.some((link) => link.path === pathname);
  return (
    <header className={"topnav" + (home ? " over-art" : "")}>
      <div className="topnav-row">
        <Link to="/" aria-label="Inward home" className="home-link">
          <Brand />
        </Link>
        <span className="early-tag">Early version</span>
        <nav aria-label="Main">
          <NavLink to="/ask">Ask</NavLink>
          <NavLink to={readerUrl} className={pathname === "/reader" ? "active" : undefined}>
            Read
          </NavLink>
          <NavLink to="/why">
            <span className="long-label">Why Inward</span>
            <span className="short-label">About</span>
          </NavLink>
          <NavLink
            to="/guide"
            className={"secondary" + (how ? " active" : "")}
            aria-current={how && pathname !== "/guide" ? "true" : undefined}
          >
            How it works
          </NavLink>
          {!isPublic && (
            <NavLink
              to="/library"
              className={"secondary" + (manage ? " active" : "")}
              aria-current={manage && pathname !== "/library" ? "true" : undefined}
            >
              Manage
            </NavLink>
          )}
        </nav>
      </div>
      {group && (
        <nav className="subtabs" aria-label="In this section">
          {group.map(({ path, label }) => (
            <NavLink key={path} to={path} end>
              {label}
            </NavLink>
          ))}
          {how && (
            <a href={apiOrigin + "/docs"} target="_blank" rel="noopener" className="api-link">
              API docs <ArrowUpRight size={15} aria-hidden="true" />
            </a>
          )}
        </nav>
      )}
    </header>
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
  const project = pathname === "/guide";
  const asking = pathname === "/ask";
  const retrieving = pathname === "/retrieval";
  const readingPlace = useRef({ url: "", top: 0 });
  const [readerUrl, setReaderUrl] = useState("/reader");
  useEffect(() => {
    if (pathname === "/reader") setReaderUrl(pathname + search);
  }, [pathname, search]);
  const standalone = pathname.startsWith("/workbench");
  const reading = standalone || pathname === "/reader";
  const known = pathname in titles;
  const wake = useWake();
  const needsServer = reading || retrieving || pathname === "/ask";
  // Start the full-screen pause only while the server is still asleep; once started it
  // stays mounted long enough to say it is awake, then fades out by itself.
  const [overlay, setOverlay] = useState(false);
  // A quick answer is just the network: wait a moment before covering the page.
  useEffect(() => {
    if (!needsServer || wake.ready || wake.hidden) return;
    const timer = setTimeout(() => setOverlay(true), 2500);
    return () => clearTimeout(timer);
  }, [needsServer, wake.ready, wake.hidden]);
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
    document.title = home ? "Inward" : (titles[pathname] ?? "Read the teachings") + " · Inward";
  }, [pathname, home]);

  // Keep old agent bookmarks useful while conversational mode is unavailable.
  if (pathname === "/chat") return <Navigate replace to={"/ask" + search} />;
  if (pathname === "/statistics") return <Navigate replace to="/guide?open=library" />;
  if (pathname === "/about") return <Navigate replace to="/why" />;
  if (pathname === "/technical") return <Navigate replace to="/guide?open=sutta_map" />;
  if (pathname === "/releases") return <Navigate replace to="/guide?open=research" />;
  if (readerBookmark || (isPublic && !home && !known))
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
      <TopBar readerUrl={readerUrl} home={home} />
      {overlay && needsServer && !wake.hidden && (
        <WakingOverlay
          note={
            pathname === "/ask"
              ? "Anything you ask now is saved and sent by itself once Inward is awake."
              : "This page opens by itself once Inward is awake."
          }
        />
      )}
      {home && <Home readerUrl={readerUrl} />}
      <div className="shell" hidden={home}>
        <div className="page" id="main">
          {pathname === "/why" && <Why />}
          {project && <Guide />}
          {(reading || retrieving) && !wake.ready ? (
            <main className="container waking-page">
              <header className="archive-heading">
                <h1>{titles[pathname] ?? "Read the teachings"}</h1>
              </header>
              <WakingBanner
                note={
                  <>
                    This page opens by itself as soon as Inward is awake. Meanwhile,{" "}
                    <Link to="/why">Why Inward</Link> and <Link to="/guide">How it works</Link> are
                    ready to read.
                  </>
                }
              />
            </main>
          ) : (
            reading && <Workbench />
          )}
          <ResearchTool active={asking} component={Ask} />
          <ResearchTool active={retrieving && wake.ready} component={Playground} />
          {!isPublic && (
            <Tools
              view={home || project || reading || asking || retrieving ? "" : pathname.slice(1)}
            />
          )}
        </div>
      </div>
    </>
  );
}
