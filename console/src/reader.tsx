import { useEffect, useMemo, useState } from "react";
import { createRoot } from "react-dom/client";
import { BrowserRouter, Link, useLocation, useSearchParams } from "react-router";
import { ArrowUpRight, ChevronLeft, ChevronRight, Search } from "lucide-react";
import Markdown from "react-markdown";
import { code, collections, fold, indexTexts, search, type TextRecord } from "./corpus";
import file from "../.generated/reader.bin?url";
import "../identity.css";
import "../style.css";
import "./reader.css";

type Corpus = ReturnType<typeof indexTexts>;
const size = 20;

async function load() {
  const response = await fetch(file);
  if (!response.ok || !response.body) throw new Error("Corpus unavailable");
  const stream = response.body.pipeThrough(new DecompressionStream("gzip"));
  return indexTexts(await new Response(stream).json());
}

function Statistics({ texts }: { texts: Corpus }) {
  const totals = [...collections].map(([key, title]) => ({
    key,
    title,
    count: texts.filter((t) => t.collection === key).length,
  }));
  const max = Math.max(...totals.map((t) => t.count));
  return (
    <>
      <header className="archive-heading">
        <h1>Collection statistics</h1>
        <p>
          {texts.length.toLocaleString("en-IN")} texts in {totals.length} collections, translated by
          Bhikkhu Sujato.
        </p>
      </header>
      <section className="sutta-counts reader">
        <h2>Texts by collection</h2>
        {totals.map(({ key, title, count }) => (
          <Link key={key} to={"/reader?collection=" + key}>
            <span>{title}</span>
            <span className="scale">
              <span style={{ width: (100 * count) / max + "%" }} />
            </span>
            <strong>{count.toLocaleString("en-IN")}</strong>
          </Link>
        ))}
      </section>
    </>
  );
}

function TextPane({ text, query }: { text: TextRecord; query: string }) {
  const heading = "# " + text.title;
  const start = text.body.indexOf(heading);
  const body = start < 0 ? text.body : text.body.slice(start + heading.length).trim();
  const paragraphs = body.split(/\n\s*\n/);
  const match = query ? paragraphs.findIndex((p) => fold(p).includes(fold(query))) : -1;
  return (
    <article className="reader sutta-text" id="text" tabIndex={-1}>
      <a className="back-link" href="#browse">
        Back to results
      </a>
      <div className="sutta-byline">
        <span>
          {code(text.uid)} · {collections.get(text.collection)}
        </span>
        <a
          href={"https://suttacentral.net/" + text.uid + "/en/sujato"}
          rel="noopener noreferrer"
          target="_blank"
        >
          SuttaCentral <ArrowUpRight size={15} />
        </a>
      </div>
      <h2>{text.title}</h2>
      {match >= 0 && (
        <a href="#first-match" className="source-link">
          Jump to first match
        </a>
      )}
      <div className="sutta-body">
        {paragraphs.map((p, i) => (
          <div key={i} id={i === match ? "first-match" : undefined}>
            <Markdown skipHtml disallowedElements={["img"]}>
              {p}
            </Markdown>
          </div>
        ))}
      </div>
      <a className="source-link" href="#browse">
        Back to search
      </a>
    </article>
  );
}

function Library({ texts }: { texts: Corpus }) {
  const [params, setParams] = useSearchParams();
  const query = params.get("q") || "";
  const [draft, setDraft] = useState(query);
  const collection = params.get("collection") || "";
  const hits = useMemo(
    () => search(texts, collections.has(collection) ? collection : "", query),
    [texts, collection, query],
  );
  const uid = params.get("sutta") || (query || collection ? "" : "mn10");
  const index = Math.max(
    0,
    hits.findIndex((t) => t.uid === uid),
  );
  const page = Math.floor(index / size);
  const first = page * size;
  const selected = hits[index];
  useEffect(() => setDraft(query), [query]);
  useEffect(() => {
    document.title = selected ? selected.title + " · Sutta Reader" : "Sutta Reader";
  }, [selected]);
  function show(q: string, group: string, id = "") {
    const next = new URLSearchParams();
    if (q.trim()) next.set("q", q.trim());
    if (group) next.set("collection", group);
    if (id) next.set("sutta", id);
    setParams(next);
  }
  function open(id: string) {
    show(query, collection, id);
    requestAnimationFrame(() => {
      const pane = document.getElementById("text");
      pane?.focus({ preventScroll: true });
      if (
        matchMedia("(max-width: 48rem)").matches ||
        (pane && pane.getBoundingClientRect().top < 0)
      )
        pane?.scrollIntoView();
    });
  }
  return (
    <>
      <header className="archive-heading">
        <h1>Sutta Reader</h1>
        <p>
          Explore {texts.length.toLocaleString("en-IN")} early Buddhist texts in English, translated
          by Bhikkhu Sujato.
        </p>
        <form
          role="search"
          className="sutta-search"
          onSubmit={(e) => {
            e.preventDefault();
            show(draft, collection);
          }}
        >
          <input
            type="search"
            aria-label="Search the texts"
            value={draft}
            onChange={(e) => setDraft(e.target.value)}
            placeholder="Try “loving-kindness” or MN 10"
            maxLength={150}
          />
          <button>
            <Search size={17} />
            Search
          </button>
        </form>
      </header>
      <div className="workspace">
        <section className="catalog" id="browse" aria-label="Browse texts">
          <label htmlFor="collection">Collection</label>
          <select id="collection" value={collection} onChange={(e) => show(query, e.target.value)}>
            <option value="">All collections</option>
            {[...collections].map(([k, title]) => (
              <option key={k} value={k}>
                {title}
              </option>
            ))}
          </select>
          <p className="line-note" role="status">
            {hits.length
              ? `${first + 1}–${Math.min(first + size, hits.length)} of ${hits.length.toLocaleString("en-IN")}`
              : "No results"}
            {query && (
              <>
                {" "}
                for “{query}”{" "}
                <Link className="source-link" to="/reader">
                  Clear
                </Link>
              </>
            )}
          </p>
          <ul className="document-list" key={first + query + collection}>
            {hits.slice(first, first + size).map((t) => (
              <li key={t.uid}>
                <button
                  className="document-button"
                  aria-current={t === selected || undefined}
                  onClick={() => open(t.uid)}
                >
                  <span className="document-code">{code(t.uid)}</span>
                  <span className="document-name">{t.title}</span>
                </button>
              </li>
            ))}
          </ul>
          {hits.length > size && (
            <nav className="pagination" aria-label="Browse results">
              <button
                className="control icon-button"
                disabled={!page}
                aria-label="Previous page"
                onClick={() => show(query, collection, hits[first - size].uid)}
              >
                <ChevronLeft size={16} />
              </button>
              <span className="page-number">
                {page + 1} / {Math.ceil(hits.length / size)}
              </span>
              <button
                className="control icon-button"
                disabled={first + size >= hits.length}
                aria-label="Next page"
                onClick={() => show(query, collection, hits[first + size].uid)}
              >
                <ChevronRight size={16} />
              </button>
            </nav>
          )}
        </section>
        {selected ? (
          <TextPane text={selected} query={query} />
        ) : (
          <article className="reader">
            <h2>No matching texts</h2>
            <p className="line-note">Try a shorter phrase or choose another collection.</p>
            <Link className="source-link" to="/reader">
              Browse all texts
            </Link>
          </article>
        )}
      </div>
    </>
  );
}

function App() {
  const { pathname } = useLocation();
  const stats = pathname === "/statistics";
  const [texts, setTexts] = useState<Corpus>();
  const [failed, setFailed] = useState(false);
  useEffect(() => {
    load()
      .then(setTexts)
      .catch(() => setFailed(true));
  }, []);
  useEffect(() => {
    window.scrollTo(0, 0);
    if (stats) document.title = "Statistics · Sutta Reader";
  }, [stats]);
  return (
    <>
      <header className="topbar">
        <nav className="masthead container">
          <Link to="/reader" className="archive-brand">
            <span className="archive-mark" />
            Meditation Database
          </Link>
          <Link className="docs-link" to={stats ? "/reader" : "/statistics"}>
            {stats ? "Reader" : "Statistics"}
          </Link>
        </nav>
      </header>
      <main className="container">
        {failed ? (
          <p role="alert">
            Couldn’t load the collection.{" "}
            <button className="control" onClick={() => location.reload()}>
              Retry
            </button>
          </p>
        ) : !texts ? (
          <p role="status">Loading the collection…</p>
        ) : stats ? (
          <Statistics texts={texts} />
        ) : (
          <Library texts={texts} />
        )}
        <footer className="line-note">
          English translations by Bhikkhu Sujato ·{" "}
          <a className="source-link" href="https://suttacentral.net/licensing">
            SuttaCentral, CC0
          </a>
        </footer>
      </main>
    </>
  );
}
createRoot(document.getElementById("root")!).render(
  <BrowserRouter>
    <App />
  </BrowserRouter>,
);
