import { Link } from "react-router";
import { useEffect, useRef, useState } from "react";
import { useMutation, useQuery } from "@tanstack/react-query";
import { ArrowUpRight, ChevronLeft, ChevronRight, Library, Search, X } from "lucide-react";
import { BusyError } from "./http";
import { getJson } from "./api";
import { search, strategyName, type Strategy, type ScopeDocument } from "./playgroundApi";
import { Results } from "./Results";
import "./playground.css";

const examples = [
  "What is impermanence?",
  "How does craving lead to suffering?",
  "How is mindfulness of breathing described?",
];

function DocumentScope({
  selected,
  change,
  close,
}: {
  selected: ScopeDocument[];
  change: (docs: ScopeDocument[]) => void;
  close: () => void;
}) {
  const dialog = useRef<HTMLDialogElement>(null);
  const [term, setTerm] = useState("");
  const [query, setQuery] = useState("");
  const [offset, setOffset] = useState(0);
  const [draft, setDraft] = useState(selected);
  useEffect(() => {
    dialog.current?.showModal();
  }, []);
  useEffect(() => {
    const timer = setTimeout(() => {
      setQuery(term.trim());
      setOffset(0);
    }, 220);
    return () => clearTimeout(timer);
  }, [term]);
  const docs = useQuery({
    queryKey: ["scope", query, offset],
    queryFn: ({ signal }) =>
      getJson<{ items: ScopeDocument[]; has_more: boolean }>(
        "/v1/playground/documents?" + new URLSearchParams({ q: query, offset: String(offset) }),
        signal,
      ),
    staleTime: 30000,
  });
  return (
    <dialog className="scope-picker" aria-labelledby="scope-title" ref={dialog} onClose={close}>
      <header>
        <h2 id="scope-title">Filter by document</h2>
        <button
          className="icon-button control"
          aria-label="Close filter"
          onClick={() => dialog.current?.close()}
        >
          <X size={17} />
        </button>
      </header>
      <p>
        Only passages from the selected documents are kept after retrieval. Leave the list unchecked
        to include all documents.
      </p>
      <input
        type="search"
        aria-label="Find completed documents"
        placeholder="Find a title or document ID"
        maxLength={200}
        value={term}
        onChange={(e) => setTerm(e.target.value)}
      />
      <div className="scope-list" key={query + ":" + offset}>
        {docs.isError ? (
          <button className="control" onClick={() => docs.refetch()}>
            Retry loading documents
          </button>
        ) : !docs.data || term.trim() !== query ? (
          <p role="status">Finding documents…</p>
        ) : !docs.data.items.length ? (
          <p role="status">No more matching documents.</p>
        ) : (
          docs.data.items.map((doc) => {
            const checked = draft.some((item) => item.id === doc.id);
            return (
              <label key={doc.id}>
                <input
                  type="checkbox"
                  checked={checked}
                  onChange={() =>
                    setDraft(checked ? draft.filter((item) => item.id !== doc.id) : [...draft, doc])
                  }
                />
                {doc.title} <small>#{doc.id}</small>
              </label>
            );
          })
        )}
      </div>
      <div className="scope-pages">
        <span>{draft.length} selected</span>
        <button className="control" disabled={!draft.length} onClick={() => setDraft([])}>
          Clear all
        </button>
        <button
          className="control icon-button"
          aria-label="Previous documents"
          disabled={!offset}
          onClick={() => setOffset(offset - 50)}
        >
          <ChevronLeft size={16} />
        </button>
        <button
          className="control icon-button"
          aria-label="Next documents"
          disabled={!docs.data?.has_more}
          onClick={() => setOffset(offset + 50)}
        >
          <ChevronRight size={16} />
        </button>
      </div>
      <button
        className="run-query"
        onClick={() => {
          change(draft);
          dialog.current?.close();
        }}
      >
        Apply filter
      </button>
    </dialog>
  );
}

export default function Playground({ active }: { active: boolean }) {
  const strategies = useQuery({
    queryKey: ["strategies"],
    queryFn: ({ signal }) => getJson<{ items: Strategy[] }>("/v1/strategies", signal),
    staleTime: 60000,
    enabled: active,
  });
  const choices = strategies.data?.items ?? [];
  const [question, setQuestion] = useState("");
  const [primary, setPrimary] = useState("hybrid");
  const [compare, setCompare] = useState("");
  const [limit, setLimit] = useState(5);
  const [fetchK, setFetchK] = useState(20);
  const [threshold, setThreshold] = useState(0.5);
  const [generate, setGenerate] = useState(false);
  const [docs, setDocs] = useState<ScopeDocument[]>([]);
  const [picking, setPicking] = useState(false);
  const queryField = useRef<HTMLTextAreaElement>(null);
  const experiment = useMutation({ mutationFn: search, retry: false, gcTime: 0 });
  const strategy = choices.some((item) => item.name === primary)
    ? primary
    : (choices[0]?.name ?? "");
  const second = choices.find((c) => c.name === compare && c.name !== strategy)?.name ?? "";
  const methods = [strategy, second];
  const options = (except?: string) =>
    choices
      .filter((item) => item.name !== except)
      .map(({ name }) => (
        <option key={name} value={name}>
          {strategyName(name)}
        </option>
      ));
  function run() {
    if (!question.trim() || !strategy || experiment.isPending) return;
    experiment.mutate({
      question: question.trim(),
      strategy,
      compare_with: second || null,
      k: limit,
      fetch_k: Math.max(limit, fetchK),
      score_threshold: threshold,
      document_ids: docs.map((item) => item.id),
      generate_answer: generate,
    });
  }

  return (
    <main className="container playground" hidden={!active}>
      <header className="archive-heading" data-scene="retrieval">
        <h1>Compare searches</h1>
        <p>Run the same question through different search methods and compare the passages they find.</p>
        <Link className="guide-link" to="/guide">How searches work →</Link>
      </header>
      <form
        className="query-panel"
        onSubmit={(e) => {
          e.preventDefault();
          run();
        }}
      >
        <label htmlFor="research-query">Research question</label>
        <div className="query-field">
          <Search size={20} aria-hidden="true" />
          <textarea
            id="research-query"
            ref={queryField}
            value={question}
            onChange={(e) => setQuestion(e.target.value)}
            placeholder="What would you like to find in the texts?"
            rows={2}
            maxLength={4000}
            onKeyDown={(e) => {
              if (e.key === "Enter" && !e.shiftKey && !e.nativeEvent.isComposing) {
                e.preventDefault();
                run();
              }
            }}
          />
        </div>
        <div className="query-options">
          <label>
            Strategy
            <select
              disabled={!choices.length}
              value={strategy}
              onChange={(e) => {
                setPrimary(e.target.value);
                if (e.target.value === compare) setCompare("");
              }}
            >
              {!choices.length && (
                <option value="">{strategies.isPending ? "Loading…" : "Unavailable"}</option>
              )}
              {options()}
            </select>
          </label>
          <label>
            Compare with
            <select disabled={!choices.length} value={second} onChange={(e) => setCompare(e.target.value)}>
              <option value="">No comparison</option>
              {options(strategy)}
            </select>
          </label>
          <label>
            Top results
            <select value={limit} onChange={(e) => setLimit(Number(e.target.value))}>
              {Array.from({ length: 12 }, (_, i) => (
                <option key={i}>{i + 1}</option>
              ))}
            </select>
          </label>
          <div>
            Document filter
            <button className="control scope-button" type="button" onClick={() => setPicking(true)}>
              <Library size={17} />
              {docs.length ? docs.length + " selected" : "All documents"}
            </button>
          </div>
        </div>
        {methods.includes("sutta_map") && (
          <p className="line-note">
            SuttaMap uses a language model to match your question to practice needs and finds one passage per discourse.
          </p>
        )}
        {methods.includes("three_part") && (
          <p className="line-note">
            Search separately for practice, examples and concepts. Repeated passages count once toward the limit.
          </p>
        )}
        {methods.includes("sutta_lookup") && (
          <p className="line-note">
            Include a sutta title or ID. Try “Satipatthana Sutta” or “Section 4.1 of MN 10”.
          </p>
        )}
        {methods.includes("mmr") && (
          <label className="tuning">
            MMR candidates{" "}
            <input
              type="range"
              min={Math.max(5, limit)}
              max={40}
              value={Math.max(fetchK, limit)}
              onChange={(e) => setFetchK(Number(e.target.value))}
            />
            <output>{Math.max(fetchK, limit)}</output>
          </label>
        )}
        {methods.includes("threshold") && (
          <label className="tuning">
            Minimum similarity{" "}
            <input
              type="range"
              min={0}
              max={1}
              step={0.05}
              value={threshold}
              onChange={(e) => setThreshold(Number(e.target.value))}
            />
            <output>{threshold.toFixed(2)}</output>
          </label>
        )}
        {docs.length > 0 && (
          <div className="scope-selected">
            Filter after retrieval{" "}
            {docs.map((doc) => (
              <button
                type="button"
                key={doc.id}
                onClick={() => setDocs(docs.filter((d) => d.id !== doc.id))}
                aria-label={"Remove " + doc.title}
              >
                {doc.title}
                <X size={14} />
              </button>
            ))}
          </div>
        )}
        <div className="query-actions">
          <label>
            <input
              type="checkbox"
              checked={generate}
              onChange={(e) => setGenerate(e.target.checked)}
            />
            Generate an answer{second && " from " + strategyName(strategy)}
          </label>
          <button
            className="run-query"
            disabled={!question.trim() || !strategy || experiment.isPending}
          >
            <Search size={17} />
            {experiment.isPending ? "Searching…" : second ? "Compare strategies" : "Run search"}
          </button>
        </div>
        {strategies.isError ? (
          <p role="alert">
            Couldn’t load search strategies.{" "}
            <button type="button" className="control" onClick={() => strategies.refetch()}>
              Retry
            </button>
          </p>
        ) : (
          !choices.length && (
            <p role="status">
              {strategies.isPending ? "Loading strategies…" : "No strategies available."}
            </p>
          )
        )}
      </form>
      {picking && active && (
        <DocumentScope selected={docs} change={setDocs} close={() => setPicking(false)} />
      )}
      {experiment.isIdle && (
        <section className="examples">
          <h2>Try a question</h2>
          {examples.map((example) => (
            <button
              key={example}
              onClick={() => {
                setQuestion(example);
                queryField.current?.focus();
              }}
            >
              {example}
              <ArrowUpRight size={16} />
            </button>
          ))}
        </section>
      )}
      {experiment.isPending && (
        <p className="line-note" role="status">
          {experiment.variables.generate_answer
            ? "Finding passages and generating an answer…"
            : "Searching the corpus…"}
        </p>
      )}
      {experiment.isError && (
        <p className="line-note is-error" role="alert">
          {experiment.error instanceof BusyError
            ? experiment.error.message
            : "Search couldn’t finish. Check the connection and try again."}
        </p>
      )}
      {experiment.isSuccess && (
        <Results data={experiment.data} request={experiment.variables} active={active} />
      )}
    </main>
  );
}
