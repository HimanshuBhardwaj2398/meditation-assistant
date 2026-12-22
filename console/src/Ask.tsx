import {
  ask,
  AskFailure,
  availableMethods,
  menuOrder,
  methodName,
  methods,
  type Result,
  type Step,
} from "./askApi";
import { Timeline, stepTitle } from "./Timeline";
import { getJson } from "./api";
import { Link, useLocation, useNavigate } from "react-router";
import { useEffect, useId, useRef, useState, type SyntheticEvent } from "react";
import { useMutation, useQuery } from "@tanstack/react-query";
import { ArrowRight, ArrowUp, Check, ChevronDown, Copy } from "lucide-react";
import { CitedText, SourcePassage } from "./Answer";
import type { Citation } from "./chatApi";
import { BusyError } from "./http";
import { cleanExcerpt } from "./passage";
import { collectionLabel } from "./corpus";
import { starters } from "./askStarters";
import { useWake } from "./WakeContext";
import { WakingBanner } from "./WakingBanner";
import "./playground.css";
import "./chat.css";


/** Scroll an opened "Try another approach" menu fully into view, clear of the docked question box. */
function revealMenu(event: SyntheticEvent<HTMLDetailsElement>) {
  const menu = event.currentTarget;
  if (!menu.open) return;
  const still = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
  requestAnimationFrame(() =>
    menu.querySelector("fieldset")?.scrollIntoView({ block: "nearest", behavior: still ? "auto" : "smooth" }),
  );
}

function ordered(choices: string[]) {
  return [
    ...menuOrder.filter((name) => choices.includes(name)),
    ...choices.filter((name) => !menuOrder.includes(name)),
  ];
}

// The search approach lives inside the question box: a quiet chip that opens a short menu.
function MethodChip({
  choices,
  value,
  change,
  disabled,
  up,
}: {
  choices: string[];
  value: string;
  change: (name: string) => void;
  disabled: boolean;
  up: boolean;
}) {
  const [open, setOpen] = useState(false);
  const root = useRef<HTMLDivElement>(null);
  const button = useRef<HTMLButtonElement>(null);
  const id = useId();
  useEffect(() => {
    if (!open) return;
    function away(event: PointerEvent) {
      if (!root.current?.contains(event.target as Node)) setOpen(false);
    }
    function escape(event: KeyboardEvent) {
      if (event.key !== "Escape") return;
      setOpen(false);
      button.current?.focus();
    }
    document.addEventListener("pointerdown", away);
    document.addEventListener("keydown", escape);
    return () => {
      document.removeEventListener("pointerdown", away);
      document.removeEventListener("keydown", escape);
    };
  }, [open]);
  if (choices.length < 2) return null;
  const hint = methods[value]?.hint;
  function close() {
    setOpen(false);
    button.current?.focus();
  }
  return (
    <div className={"method-chip" + (up ? " opens-up" : "")} ref={root}>
      <button
        ref={button}
        type="button"
        className="chip-button"
        aria-expanded={open}
        aria-controls={id}
        aria-label={"Search approach: " + methodName(value)}
        disabled={disabled}
        onClick={() => setOpen(!open)}
      >
        {methodName(value)}
        <ChevronDown size={16} aria-hidden="true" />
      </button>
      {hint && !open && <span className="chip-hint">{hint}</span>}
      {open && (
        <fieldset
          id={id}
          className="method-menu"
          onKeyDown={(event) => {
            // Enter picks, rather than sending the question.
            if (event.key === "Enter") {
              event.preventDefault();
              close();
            }
          }}
        >
          <legend>How should Inward search?</legend>
          {ordered(choices).map((name) => (
            <label key={name}>
              <input
                type="radio"
                name={id}
                value={name}
                checked={name === value}
                onChange={() => change(name)}
                // A pointer pick closes the menu; arrow keys only move the choice.
                onClick={(event) => event.detail > 0 && close()}
              />
              <span>
                <strong>{methodName(name)}</strong>
                <small>{methods[name]?.line}</small>
              </span>
              <Check className="tick" size={17} aria-hidden="true" />
            </label>
          ))}
          <Link to="/guide?open=auto" className="menu-link">
            How each approach works <ArrowRight size={15} aria-hidden="true" />
          </Link>
        </fieldset>
      )}
    </div>
  );
}

function CopyAnswer({ result }: { result: Result }) {
  const [copied, setCopied] = useState(false);
  useEffect(() => {
    if (!copied) return;
    const timer = setTimeout(() => setCopied(false), 2000);
    return () => clearTimeout(timer);
  }, [copied]);
  const sources = result.citations
    .map((c) => `[${c.number}] ${c.title ?? "Source"} (${collectionLabel(c.uid) ?? "Pali Canon"})`)
    .join("\n");
  return (
    <button
      type="button"
      className="quiet-button"
      onClick={() =>
        navigator.clipboard
          ?.writeText(result.answer + (sources ? "\n\nSources\n" + sources : ""))
          .then(() => setCopied(true))
          .catch(() => {})
      }
    >
      {copied ? <Check size={16} aria-hidden="true" /> : <Copy size={16} aria-hidden="true" />}
      {copied ? "Copied" : "Copy"}
      <span role="status" className="sr-only">
        {copied ? "Answer copied" : ""}
      </span>
    </button>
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
  const answer = useRef<HTMLElement>(null);
  const [question, setQuestion] = useState("");
  const [source, open] = useState<Citation | null>(null);
  const { ready, setHidden } = useWake();
  // A question asked while the server wakes waits here, then goes by itself.
  const [queued, setQueued] = useState<{ text: string; choice: string } | null>(null);
  const capabilities = useQuery({
    queryKey: ["strategies"],
    queryFn: ({ signal }) =>
      getJson<{
        items?: { name: string }[];
        ask_methods?: string[];
        ask_stream?: boolean;
      }>("/v1/strategies", signal),
    enabled: active && ready,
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
  const alternatives = ordered(choices).filter((name) => name !== data?.execution?.requested);
  const rerun = alternatives.includes(alternate)
    ? alternate
    : (alternatives.find((name) => name !== data?.execution?.resolved) ?? alternatives[0]);
  const { error, isPending, mutate, variables } = useMutation({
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
      setQuestion("");
      requestAnimationFrame(() => answer.current?.scrollIntoView({ block: "start" }));
    },
  });
  function submit(text: string, choice = method) {
    const trimmed = text.trim();
    if (!trimmed || isPending) return;
    if (!ready) {
      setQueued({ text: trimmed, choice });
      setQuestion("");
      setHidden(false);
      return;
    }
    mutate({ text: trimmed, choice });
  }
  useEffect(() => {
    if (!ready || !queued) return;
    mutate(queued);
    setQueued(null);
  }, [ready, queued]);

  // Home and the reader hand over a question in navigation state, never in the URL.
  const location = useLocation();
  const navigate = useNavigate();
  const handled = useRef<string | null>(null);
  useEffect(() => {
    if (!active || handled.current === location.key) return;
    handled.current = location.key;
    const state = location.state as { ask?: unknown; draft?: unknown; method?: unknown } | null;
    if (!state) return;
    if (typeof state.ask === "string") {
      submit(state.ask);
    } else if (typeof state.draft === "string") {
      setQuestion(state.draft);
      // For this question only: the saved default stays as it was.
      if (typeof state.method === "string") setPreference(state.method);
      requestAnimationFrame(() => input.current?.focus());
    }
    navigate({ pathname: location.pathname, search: location.search }, { replace: true, state: null });
  }, [active, location.key]);

  const current = progress
    .slice()
    .reverse()
    .find((item) => item.status === "started");
  const started = Boolean(data || isPending || error || queued);
  // While a question waits or is being answered, the box for the next one stays hidden;
  // it comes back with the answer, or with the error.
  const answering = isPending || Boolean(queued);
  const shown = isPending ? undefined : data;
  const cited = shown?.execution ? shown.execution.cited : shown?.citations.map((c) => c.number);
  const quoted = shown?.citations.filter((c) => cited?.includes(c.number)) ?? [];
  const unquoted = shown?.citations.filter((c) => !cited?.includes(c.number)) ?? [];
  const found = shown?.passages?.slice(shown.citations.length) ?? [];
  return (
    <main className="container ask-page" hidden={!active}>
      {started ? (
        <h1 className="sr-only">Ask</h1>
      ) : (
        <header className="archive-heading ask-heading" data-scene="ask">
          <h1>What is on your mind?</h1>
          <p>
            Ask in your own words. Inward answers from the Buddha’s early teachings and shows the
            passages behind every answer, so you can read them yourself.
          </p>
        </header>
      )}
      <div className="ask-column">
        {!started && <WakingBanner note="You can type your question now. It will be sent when Inward is awake." />}
        {queued && (
          <section className="answer-view" aria-label="Your question">
            <p className="question">{queued.text}</p>
            <WakingBanner note="Your question is saved and will be sent as soon as Inward is awake." />
          </section>
        )}
        {isPending && (
          <section className="answer-view" aria-label="Your question">
            <p className="question">{variables?.text}</p>
            <p className="thinking-line" role="status">
              <span className="breath" aria-hidden="true" />
              {current ? stepTitle(current) + "…" : "Looking through the texts…"}
            </p>
          </section>
        )}
        {error && !isPending && (
          <section className="answer-view" aria-label="Your question">
            {variables && <p className="question">{variables.text}</p>}
            <div className="ask-error" role="alert">
              <p>
                {error instanceof BusyError
                  ? error.message
                  : "Inward couldn’t answer just now. Please try again."}
              </p>
              {variables && (
                <button type="button" className="quiet-button" onClick={() => mutate(variables)}>
                  Try again
                </button>
              )}
            </div>
            {error instanceof AskFailure && error.execution && <Timeline run={error.execution} />}
          </section>
        )}
        {shown && !error && (
          <article className="answer-view" ref={answer} aria-label="Answer">
            <p className="question">{shown.question}</p>
            <p className="agent-name">
              Inward
              {quoted.length > 0 && (
                <span>
                  {" "}
                  · from {quoted.length} {quoted.length === 1 ? "passage" : "passages"} in the early
                  discourses
                </span>
              )}
            </p>
            {history.length > 1 && (
              <div className="answer-switch">
                <p id="answer-switch-label">You asked this two ways. Switch to compare:</p>
                <div role="group" aria-labelledby="answer-switch-label">
                  {/* Oldest first, so the order matches the order they were asked in. */}
                  {[1, 0].map((index) => {
                    const run = history[index].execution;
                    return (
                      <button
                        key={index}
                        type="button"
                        aria-pressed={index === selected}
                        onClick={() => select(index)}
                      >
                        {index === 1 ? "First answer" : "Second answer"}
                        {run && <small>{methodName(run.resolved ?? run.requested)}</small>}
                      </button>
                    );
                  })}
                </div>
              </div>
            )}
            {shown.degraded && (
              <p className="line-note">
                Inward is busy, so this answer matched your words only, not their meaning.
              </p>
            )}
            <div className="answer-reading">
              <CitedText text={shown.answer} citations={shown.citations} open={open} />
            </div>
            <div className="answer-actions">
              {rerun && shown.execution && (
                <details className="rerun" onToggle={revealMenu}>
                  <summary className="quiet-button">Try another approach</summary>
                  <fieldset>
                    <legend>Ask the same question a different way</legend>
                    {alternatives.map((name) => (
                      <label key={name}>
                        <input
                          type="radio"
                          name="rerun"
                          checked={name === rerun}
                          onChange={() => setAlternate(name)}
                        />
                        <span>
                          <strong>{methodName(name)}</strong>
                          <small>{methods[name]?.line}</small>
                        </span>
                      </label>
                    ))}
                    <button
                      type="button"
                      className="control"
                      onClick={() => submit(shown.question, rerun)}
                    >
                      Ask again this way
                    </button>
                    <small>This may use another of today’s questions.</small>
                  </fieldset>
                </details>
              )}
              <CopyAnswer result={shown} />
            </div>
            {quoted.length > 0 && (
              <section className="sources" aria-labelledby="sources-title">
                <h2 id="sources-title">Where this comes from</h2>
                <p>The numbers match the marks in the answer. Open any passage to read it in full.</p>
                <ol>
                  {quoted.map((c) => (
                    <li key={c.label}>
                      <button type="button" className="source-card" onClick={() => open(c)}>
                        <span className="source-number" aria-hidden="true">
                          {c.number}
                        </span>
                        <span className="source-body">
                          <span className="source-name">
                            <strong>{c.title ?? "Source passage"}</strong>
                            {collectionLabel(c.uid) && <span> · {collectionLabel(c.uid)}</span>}
                          </span>
                          <span className="source-excerpt">{cleanExcerpt(c.excerpt, c.title)}</span>
                          <span className="source-open">
                            Read the passage <ArrowRight size={15} aria-hidden="true" />
                          </span>
                        </span>
                      </button>
                    </li>
                  ))}
                </ol>
                <p className="credit">
                  Translations mostly by Bhikkhu Sujato, shared freely by{" "}
                  <a href="https://suttacentral.net" target="_blank" rel="noopener noreferrer">
                    SuttaCentral
                  </a>
                  .
                </p>
              </section>
            )}
            {unquoted.length + found.length > 0 && (
              <details className="unused-passages">
                <summary>Also looked at, but not quoted ({unquoted.length + found.length})</summary>
                {[
                  ...unquoted,
                  ...found.map((p) => ({
                    ...p,
                    label: "Rank " + p.rank,
                    source_title: p.title,
                    chunk_index: null,
                    header_path: null,
                    excerpt: p.text,
                  })),
                ].map((p) => (
                  <button key={p.label} type="button" className="source-row" onClick={() => open(p)}>
                    <strong>{p.title ?? "Untitled passage"}</strong>
                    <span>{collectionLabel(p.uid)}</span>
                  </button>
                ))}
              </details>
            )}
            {shown.execution && <Timeline key={shown.execution.request_id} run={shown.execution} />}
            <p className="care-note">
              Inward shares teachings, not professional advice, and its answers are written by AI,
              so they can be imperfect. If you are going through something heavy, please talk to
              someone you trust or a local support line.
            </p>
          </article>
        )}
        {!answering && (
        <div key="composer" className={started ? "ask-dock" : "ask-start"}>
          {reset && (
            <p className="line-note" role="status">
              The approach you picked before isn’t available right now, so Inward will choose.
            </p>
          )}
          <form
            className="composer"
            onSubmit={(e) => {
              e.preventDefault();
              submit(question);
            }}
          >
            <textarea
              ref={input}
              id="question"
              aria-label="Your question"
              aria-describedby="ask-privacy"
              value={question}
              maxLength={1000}
              rows={started ? 1 : 3}
              placeholder={started ? "Ask another question" : "Ask anything, in your own words"}
              onChange={(e) => setQuestion(e.target.value)}
              onKeyDown={(e) => {
                if (e.key === "Enter" && !e.shiftKey && !e.nativeEvent.isComposing) {
                  e.preventDefault();
                  e.currentTarget.form?.requestSubmit();
                }
              }}
            />
            <div className="composer-bar">
              <MethodChip
                choices={choices}
                value={method}
                change={choose}
                disabled={isPending}
                up={started}
              />
              <button
                className="icon-button send"
                aria-label={ready ? "Ask" : "Send when Inward is awake"}
                title={ready ? "Ask" : "Send when Inward is awake"}
                disabled={!question.trim() || isPending || Boolean(queued)}
              >
                <ArrowUp size={21} aria-hidden="true" />
              </button>
            </div>
          </form>
          <p id="ask-privacy" className="privacy-note">
            Questions go to an AI service, so leave out names and personal details.
          </p>
        </div>
        )}
        {!started && (
          <section className="starters" aria-labelledby="starters-title">
            <h2 id="starters-title">Or start with one of these</h2>
            <ul>
              {starters.map(({ theme, question }) => (
                <li key={theme}>
                  <button type="button" onClick={() => submit(question)}>
                    <span className="starter-theme">{theme}</span>
                    <span className="starter-question">{question}</span>
                    <ArrowRight size={17} aria-hidden="true" />
                  </button>
                </li>
              ))}
            </ul>
          </section>
        )}
      </div>
      {active && source && <SourcePassage source={source} close={() => open(null)} />}
    </main>
  );
}
