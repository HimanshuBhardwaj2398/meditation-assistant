import { useState } from "react";
import { useMutation } from "@tanstack/react-query";
import { Search } from "lucide-react";
import { CitedText, SourcePassage } from "./Answer";
import type { Citation } from "./chatApi";
import { apiFetch, BusyError } from "./http";
import "./playground.css";
import "./chat.css";

interface Answer {
  answer: string;
  degraded: boolean;
  citations: (Omit<Citation, "label" | "source_title" | "chunk_index"> & {
    number: number;
    title: string | null;
    uid: string | null;
  })[];
}

async function ask(question: string) {
  const response = await apiFetch("/v1/answer", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ question }),
  });
  if (!response.ok) throw new Error();
  const data: Answer = await response.json();
  return {
    ...data,
    citations: data.citations.map((c) => ({
      ...c,
      label: `[${c.number}]`,
      source_title: c.uid ? [c.uid.toUpperCase(), c.title].filter(Boolean).join(" · ") : c.title,
      chunk_index: null,
    })),
  };
}

export default function Ask({ active }: { active: boolean }) {
  const [question, setQuestion] = useState("");
  const [source, open] = useState<Citation | null>(null);
  const { data, error, isPending, mutate, variables } = useMutation({
    mutationFn: ask,
    retry: false,
  });
  return (
    <main className="container playground" hidden={!active}>
      <header className="archive-heading">
        <h1>Ask the texts</h1>
        <p>Ask one question and check the answer against the passages it draws on.</p>
      </header>
      <form
        className="query-panel"
        onSubmit={(e) => {
          e.preventDefault();
          if (question.trim() && !isPending) mutate(question.trim());
        }}
      >
        <label htmlFor="question">Your question</label>
        <div className="query-field">
          <Search size={20} aria-hidden="true" />
          <textarea
            id="question"
            value={question}
            maxLength={1000}
            rows={2}
            placeholder="How is mindfulness of breathing described?"
            onChange={(e) => setQuestion(e.target.value)}
          />
        </div>
        <div className="query-actions">
          <button className="control" disabled={!question.trim() || isPending}>
            Ask
          </button>
          <span>Questions go to external AI services. Leave out personal details.</span>
        </div>
      </form>
      {isPending && <p role="status">Searching the texts and writing an answer…</p>}
      {error && (
        <p role="alert">
          {error instanceof BusyError ? error.message : "Couldn’t answer. Please try again."}
        </p>
      )}
      {data && (
        <section className="synthesis" aria-live="polite">
          <h2>{variables}</h2>
          {data.degraded && (
            <p className="line-note">Semantic search is busy. This answer used keyword matches.</p>
          )}
          <CitedText text={data.answer} citations={data.citations} open={open} />
          {data.citations.map((c) => (
            <button className="source-row" key={c.label} onClick={() => open(c)}>
              <strong>
                {c.label} {c.source_title ?? "Source passage"}
              </strong>
              <span>{c.excerpt}</span>
            </button>
          ))}
        </section>
      )}
      {active && source && <SourcePassage source={source} close={() => open(null)} />}
    </main>
  );
}
