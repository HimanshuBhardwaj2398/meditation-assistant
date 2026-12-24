import { ask, AskFailure, availableMethods, methods, type Result, type Step } from "./askApi";
import { Timeline, methodLabel, stepTitle } from "./Timeline";
import { strategyName } from "./playgroundApi";
import { getJson } from "./api";
import { Link } from "react-router";
import { useEffect, useRef, useState } from "react";
import { useMutation, useQuery } from "@tanstack/react-query";
import { ArrowUp, ArrowUpRight, BookOpen, Leaf, MessagesSquare } from "lucide-react";
import { CitedText, SourcePassage } from "./Answer";
import type { Citation } from "./chatApi";
import { BusyError } from "./http";
import "./playground.css";
import "./chat.css";

const examples = [
  {
    Icon: Leaf,
    question: "Explain mindfulness of breathing with practice instructions and an example.",
  },
  { Icon: BookOpen, question: "What did the Buddha teach in the Satipatthana Sutta?" },
  { Icon: MessagesSquare, question: "Summarise section 4.1 of MN 10." },
];

function MethodPicker({
  label,
  choices,
  value,
  change,
  disabled,
}: {
  label: string;
  choices: string[];
  value: string;
  change: (name: string) => void;
  disabled: boolean;
}) {
  return (
    <label className="method-picker">
      {label}
      <select value={value} disabled={disabled} onChange={(event) => change(event.target.value)}>
        {choices.map((name) => (
          <option key={name} value={name}>
            {strategyName(name)}
          </option>
        ))}
      </select>
    </label>
  );
}

function savedMethod() {
  try {
    return sessionStorage.getItem("ask-method") || "auto";
  } catch {
    return "auto";
  }
}

export default function Ask({ active }: { active: boolean }) {
  const input = useRef<HTMLTextAreaElement>(null);
  const [question, setQuestion] = useState("");
  const [source, open] = useState<Citation | null>(null);
  const capabilities = useQuery({
    queryKey: ["strategies"],
    queryFn: ({ signal }) =>
      getJson<{
        items?: { name: string }[];
        ask_methods?: string[];
        ask_stream?: boolean;
      }>("/v1/strategies", signal),
    enabled: active,
    staleTime: 60000,
    retry: false,
  });
  const advertised = capabilities.data?.ask_methods ?? capabilities.data?.items?.map(({ name }) => name);
  const choices = availableMethods(advertised);
  const [preference, setPreference] = useState(savedMethod);
  const [reset, setReset] = useState(false);
  const method = choices.includes(preference) ? preference : "auto";
  function choose(name: string) {
    setPreference(name);
    setReset(false);
    try {
      sessionStorage.setItem("ask-method", name);
    } catch {
      /* Storage is optional. */
    }
  }
  useEffect(() => {
    if (capabilities.data && preference !== method) {
      choose("auto");
      setReset(true);
    }
  }, [capabilities.data, preference, method]);
  const [history, setHistory] = useState<Result[]>([]);
  const [selected, select] = useState(0);
  const data = history[selected];
  const [progress, setProgress] = useState<Step[]>([]);
  const [alternate, setAlternate] = useState("");
  const alternatives = choices.filter((name) => name !== data?.execution?.requested);
  const rerun = alternatives.includes(alternate)
    ? alternate
    : (alternatives.find((name) => name !== data?.execution?.resolved) ?? alternatives[0]);
  const { error, isPending, mutate } = useMutation({
    mutationFn: ({ text, choice }: { text: string; choice: string }) =>
      ask(text, choice, Boolean(capabilities.data?.ask_stream), (item) => {
        setProgress((previous) => [...previous.filter((s) => s.id !== item.id), item]);
      }),
    retry: false,
    gcTime: 0,
    onMutate: ({ text }) => {
      setProgress([]);
      if (data && data.question !== text) {
        setHistory([]);
        select(0);
      }
    },
    onSuccess: (result) => {
      setHistory((previous) => [result, ...previous].slice(0, 2));
      select(0);
      setAlternate("");
    },
  });
  const current = progress
    .slice()
    .reverse()
    .find((item) => item.status === "started");
  // Small talk and one-word messages get a reply without a search.
  const searched = data?.execution?.outcome !== "direct";
  const extra = data?.passages?.slice(data.citations.length) ?? [];
  return (
    <main className="container ask-page" hidden={!active}>
      <header className="archive-heading" data-scene="ask">
        <h1>Ask the texts</h1>
        <p>
          Ask one question at a time and read the passages behind the answer. Each question starts
          fresh.
        </p>
        <Link className="guide-link" to="/guide">
          Under the hood →
        </Link>
      </header>
      <div className="ask-column">
        <div className="ask-options">
          <MethodPicker
            label="Search method"
            choices={choices}
            value={method}
            change={choose}
            disabled={isPending || choices.length === 1}
          />
          <p>
            {methods[method]} {method !== "auto" && "An explicit choice overrides Auto."}
          </p>
        </div>
        {reset && <p role="status">Your saved method is unavailable. Auto is selected.</p>}
        {capabilities.isError && (
          <p role="status">
            Only Auto is available.{" "}
            <button className="control" onClick={() => capabilities.refetch()}>
              Retry loading methods
            </button>
          </p>
        )}
        <form
          className="composer"
          onSubmit={(e) => {
            e.preventDefault();
            if (question.trim() && !isPending) mutate({ text: question.trim(), choice: method });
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
        {isPending && (
          <p role="status">{current ? stepTitle(current) + "…" : "Waiting for the answer…"}</p>
        )}
        {error && (
          <p role="alert">
            {error instanceof BusyError ? error.message : "Couldn’t answer. Please try again."}
          </p>
        )}
        {error instanceof AskFailure && error.execution && <Timeline run={error.execution} />}
        {data && (
          <section className="synthesis" aria-live="polite">
            <h2>{data.question}</h2>
            {history.length > 1 && (
              <div className="answer-switch" role="group" aria-label="Compare recent answers">
                {history.map((item, index) => (
                  <button
                    key={index}
                    className="control"
                    aria-pressed={index === selected}
                    onClick={() => select(index)}
                  >
                    {index === 0 ? "Latest" : "Previous"} ·{" "}
                    {item.execution ? methodLabel(item.execution) : "Auto"}
                  </button>
                ))}
              </div>
            )}
            {data.degraded && (
              <p className="line-note">
                Semantic search is busy. This answer used keyword matches.
              </p>
            )}
            <CitedText text={data.answer} citations={data.citations} open={open} />
            {data.execution && searched && (
              <Timeline key={data.execution.request_id} run={data.execution} />
            )}
            {data.citations.length > 0 && <h3>Passages sent to the model</h3>}
            {data.citations.map((c) => (
              <button className="source-row" key={c.label} onClick={() => open(c)}>
                <strong>
                  {c.label} {c.source_title ?? "Source passage"}
                  {data.execution?.cited.includes(c.number) && " · Cited"}
                </strong>
                <span>{c.excerpt}</span>
              </button>
            ))}
            {extra.length > 0 && (
              <details className="unused-passages">
                <summary>Found but not sent to the model ({extra.length})</summary>
                {extra.map((p) => (
                  <button
                    key={p.rank}
                    className="source-row"
                    onClick={() =>
                      open({
                        ...p,
                        label: "Rank " + p.rank,
                        source_title: p.title,
                        chunk_index: null,
                        header_path: null,
                        excerpt: p.text,
                      })
                    }
                  >
                    {p.title ?? p.uid ?? "Passage " + p.rank}
                  </button>
                ))}
              </details>
            )}
            {rerun && data.execution && searched && (
              <div className="rerun">
                <MethodPicker
                  label="Try another method"
                  choices={alternatives}
                  value={rerun}
                  change={setAlternate}
                  disabled={isPending}
                />
                <button
                  className="control"
                  disabled={isPending}
                  onClick={() => mutate({ text: data.question, choice: rerun })}
                >
                  Run again
                </button>
                <p>
                  {methods[rerun]} Running the original question again may use another daily turn.
                </p>
              </div>
            )}
          </section>
        )}
      </div>
      {active && source && <SourcePassage source={source} close={() => open(null)} />}
    </main>
  );
}
