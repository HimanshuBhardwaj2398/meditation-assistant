import { Link } from "react-router";
import { useRef, useState } from "react";
import { useMutation } from "@tanstack/react-query";
import { ArrowUp, ArrowUpRight, BookOpen, Leaf, MessagesSquare } from "lucide-react";
import { CitedText, SourcePassage } from "./Answer";
import type { Citation } from "./chatApi";
import { apiFetch, BusyError } from "./http";
import "./playground.css";
import "./chat.css";

const examples = [
  { Icon: Leaf, question: "Explain mindfulness of breathing with practice instructions and an example." },
  { Icon: BookOpen, question: "What did the Buddha teach in the Satipatthana Sutta?" },
  { Icon: MessagesSquare, question: "Summarise section 4.1 of MN 10." },
];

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
  const input = useRef<HTMLTextAreaElement>(null);
  const [question, setQuestion] = useState("");
  const [source, open] = useState<Citation | null>(null);
  const { data, error, isPending, mutate, variables } = useMutation({
    mutationFn: ask,
    retry: false,
  });
  return (
    <main className="container ask-page" hidden={!active}>
      <header className="archive-heading" data-scene="ask">
        <h1>Ask the texts</h1>
        <p>
          Ask one question at a time and read the passages behind the answer. Each question starts
          fresh.
        </p>
        <Link className="guide-link" to="/guide">How answers work →</Link>
      </header>
      <div className="ask-column">
        <div className="ask-modes">
          <h2>
            <BookOpen size={17} aria-hidden="true" />
            Single question
          </h2>
          <span>
            Agent chat <small>Coming soon</small>
          </span>
        </div>
        <form
          className="composer"
          onSubmit={(e) => {
            e.preventDefault();
            if (question.trim() && !isPending) mutate(question.trim());
          }}
        >
          <textarea
            ref={input}
            id="question"
            aria-label="Your question"
            aria-describedby="ask-privacy"
            value={question}
            maxLength={1000}
            rows={2}
            placeholder="What would you like to understand?"
            onChange={(e) => setQuestion(e.target.value)}
            onKeyDown={(e) => {
              if (e.key === "Enter" && !e.shiftKey && !e.nativeEvent.isComposing) {
                e.preventDefault();
                e.currentTarget.form?.requestSubmit();
              }
            }}
          />
          <button
            className="icon-button"
            aria-label="Ask"
            title="Ask"
            disabled={!question.trim() || isPending}
          >
            <ArrowUp size={21} aria-hidden="true" />
          </button>
        </form>
        <p id="ask-privacy" className="privacy-note">
          Questions go to an AI service. Leave out personal details.
        </p>
        {!data && !isPending && !error && (
          <section className="starters">
            <h2>Try a question</h2>
            {examples.map(({ Icon, question }) => (
              <button
                key={question}
                onClick={() => {
                  setQuestion(question);
                  input.current?.focus();
                }}
              >
                <Icon size={18} aria-hidden="true" />
                {question}
                <ArrowUpRight size={17} aria-hidden="true" />
              </button>
            ))}
          </section>
        )}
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
              <p className="line-note">
                Semantic search is busy. This answer used keyword matches.
              </p>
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
      </div>
      {active && source && <SourcePassage source={source} close={() => open(null)} />}
    </main>
  );
}
