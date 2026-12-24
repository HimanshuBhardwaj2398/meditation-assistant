import { Fragment, useEffect, useState } from "react";
import { useNavigate, useSearchParams } from "react-router";
import { useQueries, useQuery } from "@tanstack/react-query";
import { ArrowUpRight, ChevronLeft, ChevronRight, MessageCircleQuestion } from "lucide-react";
import Markdown from "react-markdown";
import {
  ApiError,
  getChunks,
  getDocument,
  listDocuments,
  pageSize,
  type Chunk,
  type DocumentDetail,
  type DocumentSummary,
} from "./api";
import { splitPassage, translatorName } from "./passage";
import { collectionLabel } from "./corpus";

const collections = new Map([
  ["", "All collections"],
  ["dn", "Long Discourses (DN)"],
  ["mn", "Middle Discourses (MN)"],
  ["sn", "Linked Discourses (SN)"],
  ["an", "Numbered Discourses (AN)"],
  ["kn", "Minor Collection (KN)"],
]);

// Doors in by situation. Each id was checked against the production library; any that
// goes missing after a re-ingest is simply left out.
const startHere = [
  { id: 2337, situation: "When pain turns into suffering" },
  { id: 23, situation: "When the same thoughts keep coming back" },
  { id: 27, situation: "When someone treats you badly" },
  { id: 137, situation: "When you live in the past or the future" },
  { id: 124, situation: "To begin with the breath" },
  { id: 3610, situation: "When you are unsure what to believe" },
];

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
          ? "This text is no longer available. Choose another one."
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

function About({ data }: { data: DocumentDetail }) {
  const fields = [
    ["Translator", translatorName(data.author_uid)],
    ["Language", data.lang === "en" ? "English" : data.lang],
    ["Added to Inward", new Date(data.created_at).toLocaleDateString(undefined, { dateStyle: "medium" })],
    ["Tags", data.tags.join(", ")],
  ];
  return (
    <details className="document-details about-text">
      <summary>About this text</summary>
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
      </dl>
    </details>
  );
}

function sectionName(item: Chunk) {
  return item.headers.find(Boolean)?.split(" > ").at(-1)?.replace(/^[\d.]+\s+/, "");
}

function Text({ id }: { id: number }) {
  const { data, error, refetch } = useQuery({
    queryKey: ["chunks", id],
    queryFn: ({ signal }) => getChunks(id, signal),
  });
  if (error) return <Missing error={error} label="the text" retry={refetch} />;
  if (!data)
    return (
      <>
        <p role="status" className="line-note">
          Opening the text…
        </p>
        <Skeleton />
      </>
    );
  if (!data.items.length) return <p className="line-note">This text has no passages yet.</p>;
  const names = data.items.map(sectionName);
  const jumps = names
    .map((name, index) => ({ name, index }))
    .filter(({ name }, i) => name && name !== names[i - 1]);
  return (
    <>
      {jumps.length > 2 && (
        <div className="reader-toolbar">
          <select
            id="chunk-select"
            aria-label="Jump to section"
            value=""
            onChange={(event) => {
              const section = document.getElementById(event.target.value);
              section?.focus({ preventScroll: true });
              section?.scrollIntoView();
            }}
          >
            <option value="">Jump to section</option>
            {jumps.map(({ name, index }) => (
              <option key={index} value={"section-" + (index + 1)}>
                {name}
              </option>
            ))}
          </select>
        </div>
      )}
      <div className="reading">
        {data.items.map((item, index) => (
          <div key={item.uuid} id={"section-" + (index + 1)} tabIndex={-1} className="reading-part">
            <Markdown skipHtml disallowedElements={["img", "a"]} unwrapDisallowed>
              {splitPassage(item.text).body}
            </Markdown>
          </div>
        ))}
      </div>
    </>
  );
}

function Reader({ doc, browse }: { doc: DocumentSummary; browse: () => void }) {
  const navigate = useNavigate();
  const detail = useQuery({
    queryKey: ["document", doc.id],
    queryFn: ({ signal }) => getDocument(doc.id, signal),
  });
  const chunks = useQuery({
    queryKey: ["chunks", doc.id],
    queryFn: ({ signal }) => getChunks(doc.id, signal),
  });
  const first = chunks.data?.items[0];
  const place = (first && splitPassage(first.text).crumbs[0]) ?? collectionLabel(doc.uid);
  const translator = translatorName(detail.data?.author_uid);
  const code = documentCode(doc);
  return (
    <article className="reader" aria-labelledby="reader-title">
      <a className="back-link" href="#text-index-toggle" onClick={browse}>
        All texts
      </a>
      {place && <p className="reader-code">{place}</p>}
      <h2 id="reader-title" tabIndex={-1}>
        {doc.title}
      </h2>
      <p className="reader-meta">
        {translator && <span>Translated by {translator}</span>}
        {detail.data?.reading_url && (
          <a href={detail.data.reading_url} target="_blank" rel="noopener noreferrer">
            Read on {detail.data.source === "suttacentral" ? "SuttaCentral" : "the original site"}
            <ArrowUpRight size={14} aria-hidden="true" />
          </a>
        )}
      </p>
      <button
        type="button"
        className="ask-about"
        onClick={() =>
          navigate("/ask", {
            state: {
              draft: `What does ${doc.title} (${code}) teach, and how can I practise it?`,
              method: "sutta_lookup",
            },
          })
        }
      >
        <MessageCircleQuestion size={17} aria-hidden="true" />
        Ask about this text
      </button>
      <Text id={doc.id} />
      {detail.data && <About data={detail.data} />}
    </article>
  );
}

function StartHere({ open, current }: { open: (id: number) => void; current?: number }) {
  const docs = useQueries({
    queries: startHere.map(({ id }) => ({
      queryKey: ["document", id],
      queryFn: ({ signal }: { signal: AbortSignal }) => getDocument(id, signal),
      staleTime: Infinity,
    })),
  });
  const ready = startHere
    .map((entry, index) => ({ ...entry, doc: docs[index].data }))
    .filter((entry) => entry.doc);
  if (!ready.length) return null;
  return (
    <section className="start-here" aria-labelledby="start-title">
      <h3 id="start-title">Start with what you are going through</h3>
      <ul>
        {ready.map(({ id, situation, doc }) => (
          <li key={id}>
            <button
              type="button"
              aria-current={current === id || undefined}
              onClick={() => open(id)}
            >
              <span>{situation}</span>
              <small>
                {doc!.title} · {documentCode(doc!)}
              </small>
            </button>
          </li>
        ))}
      </ul>
    </section>
  );
}

export function Workbench() {
  const [expanded, setExpanded] = useState(false);
  const [params, setParams] = useSearchParams();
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

  function selectPage(collection: string, start: number, id?: number) {
    const next = new URLSearchParams();
    if (collection) next.set("nikaya", collection);
    if (start) next.set("offset", String(start));
    if (id) next.set("document", String(id));
    if (next.toString() !== params.toString()) setParams(next, { replace: true });
  }

  useEffect(() => {
    if (!data || linked.isFetching) return;
    const lastPage = Math.max(0, Math.ceil(data.total / pageSize) - 1) * pageSize;
    selectPage(nikaya, Math.min(offset, lastPage), offset > lastPage ? preferred : selected?.id);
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
        <p>
          The Buddha’s talks in plain English, translated by Bhikkhu Sujato. Start from something
          you are going through, or browse a collection. Read slowly: what do you recognise in your
          own life?
        </p>
      </header>
      <div className="workspace">
        <section className="catalog" aria-labelledby="catalog-title">
          <h2 id="catalog-title" tabIndex={-1}>
            Texts
          </h2>
          <button
            id="text-index-toggle"
            className="index-toggle"
            aria-expanded={expanded || !selected}
            aria-controls="text-index"
            disabled={!selected}
            onClick={() => setExpanded(!expanded)}
          >
            Choose a text <span aria-hidden="true">{expanded || !selected ? "−" : "+"}</span>
          </button>
          <div id="text-index">
            <StartHere
              current={selected?.id}
              open={(id) => {
                selectPage("", 0, id);
                const title = document.getElementById("reader-title");
                if (window.matchMedia("(max-width: 48rem)").matches) {
                  setExpanded(false);
                  title?.closest("article")?.scrollIntoView();
                }
              }}
            />
            <label htmlFor="nikaya">Or browse a collection</label>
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
                  {offset + 1}–{offset + data.items.length} of {data.total} texts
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
                        <span className="document-name">{doc.title}</span>
                        <span className="document-code">{documentCode(doc)}</span>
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
