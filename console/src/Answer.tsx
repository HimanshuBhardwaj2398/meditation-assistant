import { memo, useEffect, useRef } from "react";
import { useQuery } from "@tanstack/react-query";
import { ArrowRight, ExternalLink, X } from "lucide-react";
import { Link } from "react-router";
import Markdown from "react-markdown";
import { getChunks } from "./api";
import type { Citation, Reply } from "./chatApi";
import { splitPassage } from "./passage";

export function SourcePassage({ source, close }: { source: Citation; close: () => void }) {
  const dialog = useRef<HTMLDialogElement>(null);
  useEffect(() => {
    dialog.current?.showModal();
  }, []);
  const id = source.document_id;
  const chunks = useQuery({
    queryKey: ["chunks", id],
    queryFn: ({ signal }) => getChunks(id!, signal),
    enabled: id !== null && Boolean(source.chunk_uuid || source.chunk_index !== null),
  });
  // A re-ingest may assign the same index to a different passage.
  const passage = chunks.data?.items.find((chunk) =>
    source.chunk_uuid ? chunk.uuid === source.chunk_uuid : chunk.chunk_index === source.chunk_index,
  );
  const { crumbs, heading, body } = splitPassage(passage?.text ?? source.excerpt);
  const place = crumbs[0] ?? passage?.headers[0] ?? source.header_path?.split(" · ")[0];
  const full = source.source_title || heading || "Untitled passage";
  // "AN10.53 · Stagnation" repeats the place line above it, so keep only the name.
  const title = place ? full.replace(/^[A-Za-z]+\s?[\d.\-]+ · /, "") : full;
  const number = source.label.match(/^\[(\d+)\]$/)?.[1];
  return (
    <dialog className="passage" ref={dialog} aria-labelledby="passage-title" onClose={close}>
      <header>
        <span>{number ? "Passage " + number : "Passage"}</span>
        <button
          className="icon-button"
          aria-label="Close passage"
          onClick={() => dialog.current?.close()}
        >
          <X size={20} />
        </button>
      </header>
      {place && place !== title && <p className="chunk-path">{place}</p>}
      <h2 id="passage-title">{title}</h2>
      {heading && !title.toLowerCase().includes(heading.toLowerCase()) && (
        <p className="passage-heading">{heading}</p>
      )}
      {!passage && (chunks.isFetching || chunks.isError) && (
        <p className="passage-status" role="status">
          {chunks.isFetching ? "Loading the full passage…" : "Showing the short excerpt."}
          {chunks.isError && (
            <button className="control" onClick={() => chunks.refetch()}>
              Retry
            </button>
          )}
        </p>
      )}
      <div className="chunk-text passage-prose">
        <Markdown skipHtml disallowedElements={["img"]} components={{ a: SafeLink }}>
          {body}
        </Markdown>
      </div>
      {id !== null && (
        <Link
          className="passage-more"
          to={"/reader?document=" + id}
          onClick={() => dialog.current?.close()}
        >
          Read the whole text <ArrowRight size={15} aria-hidden="true" />
        </Link>
      )}
    </dialog>
  );
}

function SafeLink({ href, children }: { href?: string; children?: React.ReactNode }) {
  if (!href || !/^https?:\/\//i.test(href)) return <>{children}</>;
  return (
    <a href={href} target="_blank" rel="noopener noreferrer">
      {children}
    </a>
  );
}

export const Answer = memo(function Answer({
  reply,
  open,
}: {
  reply: Reply;
  open: (source: Citation) => void;
}) {
  const { citations, debug, trace_url } = reply;
  return (
    <>
      <CitedText text={reply.text} citations={citations} open={open} />
      <div className="reply-details">
        {citations.length > 0 && (
          <details>
            <summary>Source passages ({citations.length})</summary>
            {citations.map((source) => (
              <button className="source-row" key={source.label} onClick={() => open(source)}>
                <strong>
                  {source.label} {source.source_title || "Untitled source"}
                </strong>
                <span>{source.excerpt}</span>
              </button>
            ))}
          </details>
        )}
        <details>
          <summary>Agent details</summary>
          <dl>
            <dt>Response</dt>
            <dd>{reply.outcome}</dd>
            {debug.intent && (
              <>
                <dt>Intent</dt>
                <dd>{debug.intent.replaceAll("_", " ")}</dd>
              </>
            )}
            {debug.queries.length > 0 && (
              <>
                <dt>Queries</dt>
                <dd>{debug.queries.join(" · ")}</dd>
              </>
            )}
            {debug.strategy_hint && (
              <>
                <dt>Strategy hint</dt>
                <dd>{debug.strategy_hint}</dd>
              </>
            )}
            <dt>Passages</dt>
            <dd>{debug.chunks}</dd>
            <dt>Rewrites</dt>
            <dd>{debug.iterations}</dd>
            {debug.sufficient !== null && (
              <>
                <dt>Evidence</dt>
                <dd>{debug.sufficient ? "Sufficient" : "Insufficient"}</dd>
              </>
            )}
            {debug.missing_info && (
              <>
                <dt>Missing</dt>
                <dd>{debug.missing_info}</dd>
              </>
            )}
          </dl>
          {trace_url && /^https?:\/\//i.test(trace_url) && (
            <a href={trace_url} target="_blank" rel="noopener noreferrer">
              Langfuse trace <ExternalLink size={14} />
            </a>
          )}
        </details>
      </div>
    </>
  );
});

export function CitedText({
  text,
  citations,
  open,
}: {
  text: string;
  citations: Citation[];
  open: (source: Citation) => void;
}) {
  const byLabel = new Map(citations.map((source) => [source.label, source]));
  const markdown = text.replace(/\[(\d+)\](?!\()/g, (label, n) =>
    byLabel.has(label) ? `[${n}](#source-${n})` : label,
  );
  return (
    <div className="answer-prose">
      <Markdown
        skipHtml
        disallowedElements={["img"]}
        components={{
          a({ href, children }) {
            const number = href?.match(/^#source-(\d+)$/)?.[1];
            const source = byLabel.get(`[${number}]`);
            if (source)
              return (
                <button
                  className="cite"
                  aria-label={`Open source ${number}, ${source.source_title ?? "untitled"}`}
                  onClick={() => open(source)}
                >
                  {number}
                </button>
              );
            if (!href || !/^https?:\/\//i.test(href)) return <>{children}</>;
            return (
              <a href={href} target="_blank" rel="noopener noreferrer">
                {children}
              </a>
            );
          },
        }}
      >
        {markdown}
      </Markdown>
    </div>
  );
}
