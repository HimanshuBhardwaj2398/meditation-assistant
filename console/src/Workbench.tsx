import { Fragment, lazy, Suspense, useEffect, useState } from "react";
import { useSearchParams } from "react-router";
import { useQuery } from "@tanstack/react-query";
import { ChartColumn, ChevronDown, ChevronLeft, ChevronRight, RefreshCw } from "lucide-react";
import {
  ApiError,
  getChunks,
  getDocument,
  listDocuments,
  pageSize,
  type Chunk,
  type DocumentSummary,
} from "./api";

const Statistics = lazy(() => import("./Statistics"));

const collections = new Map([
  ["", "All documents"],
  ["dn", "DN (Dīgha Nikāya)"],
  ["mn", "MN (Majjhima Nikāya)"],
  ["sn", "SN (Saṃyutta Nikāya)"],
  ["an", "AN (Aṅguttara Nikāya)"],
  ["kn", "KN (Khuddaka Nikāya)"],
]);

function documentCode(doc: DocumentSummary) {
  return doc.uid?.replace(/^([a-z]+)(?=\d)/i, "$1 ").toUpperCase() ?? "#" + doc.id;
}

function Skeleton() {
  return (
    <div className="reader-skeleton" aria-hidden="true">
      <i />
      <i />
      <i />
    </div>
  );
}

function Missing({ error, retry, label }: { error: Error; retry: () => void; label: string }) {
  const missing = error instanceof ApiError && error.status === 404;
  return (
    <div role="alert">
      <p className="line-note is-error">
        {missing
          ? "This document is no longer available. Choose another document."
          : `Couldn’t load ${label}.`}
      </p>
      {!missing && (
        <button className="control" onClick={retry}>
          Retry {label}
        </button>
      )}
    </div>
  );
}

function Metadata({ id }: { id: number }) {
  const { data, error, refetch } = useQuery({
    queryKey: ["document", id],
    queryFn: ({ signal }) => getDocument(id, signal),
  });
  if (error) return <Missing error={error} label="metadata" retry={refetch} />;
  if (!data) return <p role="status">Loading metadata…</p>;
  const fields = [
    ["Document ID", String(data.id)],
    ["Status", data.status],
    ["Nikāya", data.nikaya?.toUpperCase()],
    ["Translator", data.author_uid],
    ["Language", data.lang],
    ["Type", data.doc_type?.replaceAll("_", " ")],
    ["Category", data.category],
    ["Added", new Date(data.created_at).toLocaleDateString(undefined, { dateStyle: "medium" })],
    ["Tags", data.tags.join(", ")],
  ];
  return (
    <>
      {data.description && <p className="metadata-description">{data.description}</p>}
      <dl className="metadata-fields">
        {fields.map(
          ([label, value]) =>
            value && (
              <Fragment key={label}>
                <dt>{label}</dt>
                <dd>{value}</dd>
              </Fragment>
            ),
        )}
        {(data.reading_url || data.source) && (
          <>
            <dt>Source</dt>
            <dd>
              {data.reading_url ? (
                <a className="source-link" href={data.reading_url}>
                  {data.source === "suttacentral" ? "SuttaCentral" : "Read original"}
                </a>
              ) : (
                data.source
              )}
            </dd>
          </>
        )}
      </dl>
    </>
  );
}

function Passage({ item, number }: { item: Chunk; number: number }) {
  const paths = item.headers.filter(Boolean);
  return (
    <section className="chunk" id={"chunk-" + number}>
      <h3 tabIndex={-1}>Chunk {number}</h3>
      {paths.length > 0 && <p className="chunk-path">{paths.join(" / ")}</p>}
      <p className="chunk-text">{item.text}</p>
      <details className="chunk-metadata">
        <summary>Chunk metadata</summary>
        <dl className="metadata-fields">
          <dt>UUID</dt>
          <dd>
            <code>{item.uuid}</code>
          </dd>
          <dt>Index</dt>
          <dd>{item.chunk_index}</dd>
        </dl>
      </details>
    </section>
  );
}

function Chunks({ id }: { id: number }) {
  const { data, error, refetch, isFetching } = useQuery({
    queryKey: ["chunks", id],
    queryFn: ({ signal }) => getChunks(id, signal),
  });
  if (error) return <Missing error={error} label="chunks" retry={refetch} />;
  if (!data)
    return (
      <>
        <p role="status">Loading chunks…</p>
        <Skeleton />
      </>
    );
  const count = data.items.length;
  return (
    <>
      <div className="reader-toolbar">
        <p className="line-note" role="status">
          {count === 0
            ? "This document has no chunks yet."
            : count === 1
              ? "1 chunk"
              : count + " chunks"}
        </p>
        <div className="chunk-controls">
          {count > 1 && (
            <select
              id="chunk-select"
              aria-label="Jump to chunk"
              value=""
              onChange={(event) => {
                const section = document.getElementById(event.target.value);
                section?.querySelector("h3")?.focus({ preventScroll: true });
                section?.scrollIntoView();
              }}
            >
              <option value="">Jump to chunk</option>
              {data.items.map((item, index) => {
                const name = item.headers.find(Boolean)?.split(" > ").at(-1);
                return (
                  <option key={item.uuid} value={"chunk-" + (index + 1)}>
                    Chunk {index + 1}
                    {name && ": " + name}
                  </option>
                );
              })}
            </select>
          )}
          <button
            className="control icon-button"
            aria-label="Refresh chunks"
            title="Refresh chunks"
            disabled={isFetching}
            onClick={() => refetch()}
          >
            <RefreshCw size={16} className={isFetching ? "motion-safe:animate-spin" : ""} />
          </button>
        </div>
      </div>
      {data.items.map((item, index) => (
        <Passage key={item.uuid} item={item} number={index + 1} />
      ))}
    </>
  );
}

function Reader({ doc, browse }: { doc: DocumentSummary; browse: () => void }) {
  const [showMetadata, setShowMetadata] = useState(false);
  return (
    <article className="reader" aria-labelledby="reader-title">
      <a className="back-link" href="#text-index-toggle" onClick={browse}>
        Back to documents
      </a>
      <p className="reader-code">
        {documentCode(doc)} · {doc.status}
      </p>
      <h2 id="reader-title" tabIndex={-1}>
        {doc.title}
      </h2>
      <details
        className="document-details"
        onToggle={(event) => setShowMetadata(event.currentTarget.open)}
      >
        <summary>Document metadata</summary>
        {showMetadata && <Metadata id={doc.id} />}
      </details>
      <Chunks id={doc.id} />
    </article>
  );
}

export function Workbench() {
  const [expanded, setExpanded] = useState(false);
  const [params, setParams] = useSearchParams();
  const overview = params.get("overview") === "1";

  function toggleOverview() {
    const next = new URLSearchParams(params);
    if (overview) next.delete("overview");
    else next.set("overview", "1");
    setParams(next, { replace: true });
  }

  const requested = params.get("nikaya") ?? "";
  const nikaya = collections.has(requested) ? requested : "";
  const rawOffset = Number(params.get("offset"));
  const offset =
    Number.isSafeInteger(rawOffset) && rawOffset > 0
      ? Math.floor(rawOffset / pageSize) * pageSize
      : 0;
  const preferred = Number(params.get("document"));
  const { data, error, refetch } = useQuery({
    queryKey: ["documents", nikaya, offset],
    queryFn: ({ signal }) => listDocuments(nikaya, offset, signal),
  });
  const onPage = data?.items.find((doc) => doc.id === preferred);
  // A direct link from a search result may point outside the current index page.
  const linked = useQuery({
    queryKey: ["document", preferred],
    queryFn: ({ signal }) => getDocument(preferred, signal),
    enabled: !!data && !onPage && Number.isSafeInteger(preferred) && preferred > 0,
  });
  const selected = onPage ?? linked.data ?? data?.items[0];

  function selectPage(collection: string, start: number, id?: number, keepOverview = false) {
    const next = new URLSearchParams();
    if (keepOverview) next.set("overview", "1");
    if (collection) next.set("nikaya", collection);
    if (start) next.set("offset", String(start));
    if (id) next.set("document", String(id));
    if (next.toString() !== params.toString()) setParams(next, { replace: true });
  }

  useEffect(() => {
    if (!data || linked.isFetching) return;
    const lastPage = Math.max(0, Math.ceil(data.total / pageSize) - 1) * pageSize;
    selectPage(nikaya, Math.min(offset, lastPage), offset > lastPage ? preferred : selected?.id, overview);
  }, [data, params, linked.isFetching, selected?.id]);

  // Reveal a bookmarked document in the index without moving the reading pane.
  useEffect(() => {
    const current = document.querySelector<HTMLElement>('.document-button[aria-current="true"]');
    const list = current?.closest("ul");
    if (!current || !list) return;
    const bounds = list.getBoundingClientRect();
    const row = current.getBoundingClientRect();
    if (row.top < bounds.top || row.bottom > bounds.bottom) {
      list.scrollTop += row.top - bounds.top - (bounds.height - row.height) / 2;
    }
  }, [selected?.id, expanded]);

  return (
    <main className="container">
      {selected && (
        <a className="skip-link" href="#reader-title">
          Skip to reader
        </a>
      )}
      <header className="archive-heading" data-scene="reader">
        <h1>Read the teachings</h1>
        <p>Choose a collection and read a passage. What do you recognize in your own experience?</p>
      </header>
      <button
        type="button"
        id="overview-toggle"
        aria-expanded={overview}
        aria-controls="library-overview"
        onClick={toggleOverview}
      >
        <ChartColumn size={18} aria-hidden="true" />
        Library overview
        <ChevronDown size={17} aria-hidden="true" />
      </button>
      <section id="library-overview" aria-labelledby="overview-toggle" hidden={!overview}>
        {overview && (
          <Suspense fallback={<p role="status">Loading library overview…</p>}>
            <Statistics />
          </Suspense>
        )}
      </section>
      <div className="workspace">
        <section className="catalog" aria-labelledby="catalog-title">
          <h2 id="catalog-title" tabIndex={-1}>
            Browse texts
          </h2>
          <button
            id="text-index-toggle"
            className="index-toggle"
            aria-expanded={expanded || !selected}
            aria-controls="text-index"
            disabled={!selected}
            onClick={() => setExpanded(!expanded)}
          >
            Browse texts <span aria-hidden="true">{expanded || !selected ? "−" : "+"}</span>
          </button>
          <div id="text-index">
            <label htmlFor="nikaya">Collection (Nikāya)</label>
            <select
              id="nikaya"
              value={nikaya}
              onChange={(event) => selectPage(event.target.value, 0)}
            >
              {[...collections].map(([code, name]) => (
                <option key={code} value={code}>
                  {name}
                </option>
              ))}
            </select>
            {error ? (
              <Missing error={error} label="documents" retry={refetch} />
            ) : !data ? (
              <>
                <p className="line-note" role="status">
                  Loading documents…
                </p>
                <Skeleton />
              </>
            ) : data.items.length === 0 ? (
              <p className="line-note" role="status">
                No documents match this filter.
              </p>
            ) : (
              <>
                <p className="line-note" role="status">
                  {offset + 1}–{offset + data.items.length} of {data.total} documents
                </p>
                <ul
                  className="document-list"
                  key={nikaya + offset}
                  aria-label="Documents on this page"
                >
                  {data.items.map((doc) => (
                    <li key={doc.id}>
                      <button
                        className="document-button"
                        data-document-id={doc.id}
                        aria-current={selected?.id === doc.id || undefined}
                        onClick={() => {
                          selectPage(nikaya, offset, doc.id);
                          const title = document.getElementById("reader-title");
                          if (window.matchMedia("(max-width: 48rem)").matches) {
                            setExpanded(false);
                            title?.focus({ preventScroll: true });
                            title?.closest("article")?.scrollIntoView();
                          } else if (title && title.getBoundingClientRect().top < 0) {
                            title.closest("article")?.scrollIntoView();
                          }
                        }}
                      >
                        <span className="document-code">{documentCode(doc)}</span>
                        <span className="document-name">{doc.title}</span>
                      </button>
                    </li>
                  ))}
                </ul>
                <nav className="pagination" aria-label="Document pages">
                  <button
                    className="control icon-button"
                    aria-label="Previous"
                    disabled={!offset}
                    onClick={() => selectPage(nikaya, offset - pageSize)}
                  >
                    <ChevronLeft size={18} />
                  </button>
                  <span className="page-number">Page {offset / pageSize + 1}</span>
                  <button
                    className="control icon-button"
                    aria-label="Next"
                    disabled={offset + data.items.length >= data.total}
                    onClick={() => selectPage(nikaya, offset + pageSize)}
                  >
                    <ChevronRight size={18} />
                  </button>
                </nav>
              </>
            )}
          </div>
        </section>
        {selected && <Reader doc={selected} browse={() => setExpanded(true)} />}
      </div>
    </main>
  );
}
