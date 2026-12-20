import { useState, useRef, useEffect } from "react";
import { isPublic } from "./http";
import { Link } from "react-router";
import { ArrowUpRight, ChevronDown } from "lucide-react";
import { CitedText, SourcePassage } from "./Answer";
import type { Citation } from "./chatApi";
import {
  matches,
  passageKey,
  ranks,
  scoreLabel,
  strategyName,
  type Run,
  type GroundedAnswer,
  type PlaygroundResponse,
  type SearchOptions,
} from "./playgroundApi";
import "./chat.css";

function Trace({ title, trace }: { title: string; trace: { langfuse_trace_url: string | null } }) {
  const url = trace.langfuse_trace_url;
  return (
    <details className="diagnostic">
      <summary>{title}</summary>
      {url && /^https?:\/\//i.test(url) && (
        <a href={url} target="_blank" rel="noopener noreferrer">
          Open Langfuse trace <ArrowUpRight size={15} />
        </a>
      )}
      <pre>{JSON.stringify(trace, null, 2)}</pre>
    </details>
  );
}

function Synthesis({
  answer,
  active,
  strategy,
}: {
  answer: GroundedAnswer;
  active: boolean;
  strategy: string;
}) {
  const [source, setSource] = useState<Citation | null>(null);
  const { system_prompt, user_prompt, ...trace } = answer.trace;
  const used = answer.citations.filter((c) => answer.answer.includes(c.label));
  return (
    <section className="synthesis">
      <h3>Answer from {strategyName(strategy)}</h3>
      <p className="run-note">
        {trace.model_id} · {trace.context_chunk_count} context{" "}
        {trace.context_chunk_count === 1 ? "passage" : "passages"} · {Math.round(trace.duration_ms)}{" "}
        ms
      </p>
      <CitedText text={answer.answer} citations={answer.citations} open={setSource} />
      {!used.length && (
        <p className="line-note is-error">This answer has no matching inline citations.</p>
      )}
      <details className="diagnostic">
        <summary>
          Sources ({used.length} of {answer.citations.length} cited)
        </summary>
        {answer.citations.map((c) => (
          <button key={c.label} className="source-row" onClick={() => setSource(c)}>
            <strong>
              {c.label} {c.source_title || "Untitled"} · {used.includes(c) ? "Cited" : "Not cited"}
            </strong>
            <span>{c.excerpt}</span>
            <small>
              Document {c.document_id ?? "unknown"} · Index {c.chunk_index ?? "unknown"} ·{" "}
              {c.chunk_uuid}
            </small>
          </button>
        ))}
      </details>
      <Trace title="Answer trace" trace={trace} />
      <details className="diagnostic">
        <summary>Model prompts</summary>
        <h4>System</h4>
        <pre>{system_prompt}</pre>
        <h4>User</h4>
        <pre>{user_prompt}</pre>
      </details>
      {active && source && <SourcePassage source={source} close={() => setSource(null)} />}
    </section>
  );
}

function Ranking({
  run,
  other,
  filter,
  expand,
}: {
  run: Run;
  other?: Run;
  filter: string;
  expand: boolean;
}) {
  const otherRanks = ranks(other?.items ?? []);
  const visible = run.items.filter((item) => matches(item, filter));
  return (
    <section className="ranking" aria-label={strategyName(run.strategy) + " results"}>
      <h3>{strategyName(run.strategy)}</h3>
      {run.degraded && (
        <p className="line-note">Semantic search is busy. These are keyword matches.</p>
      )}
      {run.error ? (
        <p role="alert" className="line-note is-error">
          {run.error}
        </p>
      ) : (
        <>
          <p className="run-note">
            {visible.length}
            {visible.length !== run.retrieved_count && " of " + run.retrieved_count}{" "}
            {run.retrieved_count === 1 ? "passage" : "passages"} ·{" "}
            {Math.round(run.duration_ms ?? 0)} ms
            {run.trace?.fts_query_used && " · Full-text search"}
          </p>
          {run.score_meaning && <p className="score-note">{run.score_meaning}</p>}
          {run.trace && <Trace title="Search trace" trace={run.trace} />}
          {!visible.length && (
            <p className="line-note">
              {run.items.length
                ? "No passages match this filter."
                : run.retrieved_count
                  ? "The document filter excluded every passage. Try more results or a wider scope."
                  : "No passages found. Try a different question or strategy."}
            </p>
          )}
          {visible.map(({ result, headers }, index) => {
            const key = passageKey({ result, headers });
            const shared = key && otherRanks.get(key);
            return (
              <details
                key={result.rank + "-" + expand}
                className="match"
                open={expand || (!other && index === 0)}
              >
                <summary>
                  <span className="rank-index">{result.rank}</span>
                  <span className="result-title">
                    {typeof result.metadata.sutta_label === "string"
                      ? result.metadata.sutta_label
                      : result.source_title || "Unknown source"}
                  </span>
                  <ChevronDown size={17} aria-hidden="true" />
                  <span className="result-info">
                    {typeof result.metadata.search_facet === "string"
                      ? result.metadata.search_facet
                      : scoreLabel(result.score)}
                    {result.chunk_index !== null && " · Index " + result.chunk_index}
                    {shared && other && (
                      <strong>
                        {" "}
                        · #{shared} in {strategyName(other.strategy)}
                      </strong>
                    )}
                  </span>
                  <span className="result-preview">{result.text}</span>
                </summary>
                {headers.length > 0 && <p className="chunk-path">{headers.join(" / ")}</p>}
                <p className="chunk-text">{result.text}</p>
                <p className="result-info">
                  {result.text.length.toLocaleString()} characters · Document{" "}
                  {result.document_id ?? "unknown"}
                </p>
                {result.document_id !== null && (
                  <Link
                    to={isPublic ? `/reader?document=${result.document_id}` : "/library"}
                    state={{ documentId: result.document_id }}
                  >
                    Open document <ArrowUpRight size={15} />
                  </Link>
                )}
                <details className="diagnostic">
                  <summary>Chunk metadata</summary>
                  <pre>
                    {JSON.stringify(
                      {
                        uuid: result.chunk_uuid,
                        index: result.chunk_index,
                        headers,
                        metadata: result.metadata,
                      },
                      null,
                      2,
                    )}
                  </pre>
                </details>
              </details>
            );
          })}
        </>
      )}
    </section>
  );
}

export function Results({
  data,
  request,
  active,
}: {
  data: PlaygroundResponse;
  request: SearchOptions;
  active: boolean;
}) {
  const heading = useRef<HTMLHeadingElement>(null);
  useEffect(() => {
    if (!active || !heading.current) return;
    heading.current.focus({ preventScroll: true });
    heading.current.scrollIntoView({ block: "start" });
  }, [data]);
  const [filter, setFilter] = useState("");
  const [expand, setExpand] = useState(false);
  const [first, second] = data.runs;
  const primaryRanks = ranks(first.items);
  const shared = second
    ? [...ranks(second.items).keys()].filter((key) => primaryRanks.has(key)).length
    : 0;
  return (
    <section className="run-results">
      <h2 ref={heading} tabIndex={-1}>
        {request.question}
      </h2>
      <p role="status" className="run-note">
        Top {request.k} ·{" "}
        {request.document_ids.length
          ? "Filtered to " +
            request.document_ids.length +
            (request.document_ids.length === 1 ? " document" : " documents")
          : "All documents"}
        {second && !first.error && !second.error && (
          <>
            {" "}
            · {shared} {shared === 1 ? "passage" : "passages"} in both lists
          </>
        )}
      </p>
      {data.answer_error && (
        <p role="alert" className="line-note is-error">
          {data.answer_error} Search results are still available.
        </p>
      )}
      {data.answer && <Synthesis answer={data.answer} active={active} strategy={first.strategy} />}
      {data.runs.some((run) => run.items.length > 0) && (
        <div className="inspect-controls">
          <input
            type="search"
            aria-label="Filter passages"
            placeholder="Filter passages by text or title"
            value={filter}
            onChange={(e) => setFilter(e.target.value)}
          />
          <label>
            <input type="checkbox" checked={expand} onChange={(e) => setExpand(e.target.checked)} />
            Show full text
          </label>
        </div>
      )}
      <div className={"rankings" + (second ? " compare" : "")}>
        {data.runs.map((run, i) => (
          <Ranking
            key={run.strategy}
            run={run}
            other={data.runs[1 - i]}
            filter={filter}
            expand={expand}
          />
        ))}
      </div>
    </section>
  );
}
