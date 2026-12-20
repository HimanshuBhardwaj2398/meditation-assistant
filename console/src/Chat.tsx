import { useEffect, useLayoutEffect, useRef, useState } from "react";
import {
  ArrowUp,
  ArrowUpRight,
  BookOpen,
  Leaf,
  MessagesSquare,
  Plus,
  RotateCcw,
  Square,
} from "lucide-react";
import { Answer, SourcePassage } from "./Answer";
import { BusyError } from "./http";
import { askAgent, type Citation, type Turn } from "./chatApi";
import "./chat.css";

const starters = [
  { Icon: Leaf, question: "How can I notice when my mind starts to wander?" },
  { Icon: BookOpen, question: "What do the teachings say about comparing myself to others?" },
  { Icon: MessagesSquare, question: "How can I pause before responding in anger?" },
];

export default function Chat({ active }: { active: boolean }) {
  const [turns, setTurns] = useState<Turn[]>([]);
  const [draft, setDraft] = useState("");
  const [source, setSource] = useState<Citation | null>(null);
  const request = useRef<AbortController | null>(null);
  const transcript = useRef<HTMLDivElement>(null);
  const follow = useRef(true);
  const input = useRef<HTMLTextAreaElement>(null);
  const last = turns.at(-1);
  const started = !!last;
  const busy = !!last && !last.reply && !last.error;

  useEffect(() => () => request.current?.abort(), []);
  useLayoutEffect(() => {
    if (started) input.current?.focus({ preventScroll: true });
  }, [started]);
  useLayoutEffect(() => {
    const list = transcript.current;
    if (active && list && follow.current) list.scrollTop = list.scrollHeight;
  }, [active, turns]);
  useLayoutEffect(() => {
    const field = input.current;
    if (!active || !field) return;
    field.style.height = "auto";
    field.style.height = field.scrollHeight + "px";
  }, [active, draft, started]);

  async function send(message: string, retry = false) {
    const question = message.trim();
    if (!question || request.current) return;
    const controller = new AbortController();
    request.current = controller;
    follow.current = true;
    const prior = retry ? turns.slice(0, -1) : turns;
    function update(change: Partial<Turn>) {
      setTurns((current) => [...prior, { ...current[prior.length], ...change }]);
    }
    setTurns([...prior, { question, text: "" }]);
    if (!retry) setDraft("");
    input.current?.focus();
    try {
      const reply = await askAgent(question, prior, controller.signal, (text) => update({ text }));
      update({ text: reply.text, reply });
    } catch (error) {
      update({
        error: controller.signal.aborted
          ? "Response stopped."
          : error instanceof BusyError
            ? error.message
            : "The answer couldn’t be completed. Please try again.",
      });
    } finally {
      request.current = null;
    }
  }

  const composer = (
    <form
      className="composer"
      onSubmit={(e) => {
        e.preventDefault();
        send(draft);
      }}
    >
      <textarea
        ref={input}
        rows={1}
        maxLength={4000}
        aria-label="Ask Inward"
        placeholder={last ? "Ask a follow-up…" : "What’s on your mind?"}
        value={draft}
        onChange={(e) => setDraft(e.target.value)}
        onKeyDown={(e) => {
          if (e.key === "Enter" && !e.shiftKey && !e.nativeEvent.isComposing) {
            e.preventDefault();
            send(draft);
          }
        }}
      />
      {busy ? (
        <button
          type="button"
          className="icon-button"
          aria-label="Stop response"
          title="Stop response"
          onClick={() => request.current?.abort()}
        >
          <Square size={15} fill="currentColor" />
        </button>
      ) : (
        <button
          type="submit"
          className="icon-button"
          aria-label="Send message"
          title="Send message"
          disabled={!draft.trim()}
        >
          <ArrowUp size={21} />
        </button>
      )}
    </form>
  );

  return (
    <main className="chat" hidden={!active}>
      {!last ? (
        <div className="chat-start">
          <header className="archive-heading">
            <h1>Ask Inward</h1>
            <p>
              Ask about a teaching, check the cited passages and follow up in the same conversation.
            </p>
          </header>
          <div className="chat-column">
            {composer}
            <p className="privacy-note">
              Messages go to an AI service. Leave out personal details.
            </p>
            <section className="starters">
              <h2>Try a question</h2>
              {starters.map(({ Icon, question }) => (
                <button
                  key={question}
                  onClick={() => {
                    setDraft(question);
                    input.current?.focus();
                  }}
                >
                  <Icon size={18} aria-hidden="true" />
                  {question}
                  <ArrowUpRight size={17} aria-hidden="true" />
                </button>
              ))}
            </section>
          </div>
        </div>
      ) : (
        <>
          <header className="chat-bar">
            <h1>Ask Inward</h1>
            <button
              className="control"
              disabled={busy}
              onClick={() => {
                setTurns([]);
                setDraft("");
              }}
            >
              <Plus size={16} /> New chat
            </button>
          </header>
          <div
            className="transcript"
            ref={transcript}
            role="region"
            aria-label="Conversation"
            tabIndex={0}
            onScroll={(e) => {
              const list = e.currentTarget;
              follow.current = list.scrollHeight - list.scrollTop - list.clientHeight < 80;
            }}
          >
            <div className="chat-column">
              {turns.map((turn, index) => (
                <article key={index} className="turn">
                  <p className="question">{turn.question}</p>
                  <div className="agent-name">
                    <span className="archive-mark" aria-hidden="true" />
                    Assistant
                  </div>
                  {turn.reply?.degraded && (
                    <p className="line-note">
                      Semantic search is busy. This answer used keyword matches.
                    </p>
                  )}
                  {turn.reply ? (
                    <Answer reply={turn.reply} open={setSource} />
                  ) : turn.text ? (
                    <p className="answer-prose partial">{turn.text}</p>
                  ) : (
                    !turn.error && (
                      <p role="status" className="thinking">
                        Thinking…
                      </p>
                    )
                  )}
                  {turn.error && (
                    <div role="alert" className="chat-error">
                      {turn.error}
                      {turn === last && (
                        <button className="control" onClick={() => send(turn.question, true)}>
                          <RotateCcw size={14} /> Retry
                        </button>
                      )}
                    </div>
                  )}
                </article>
              ))}
            </div>
          </div>
          <div className="chat-column chat-footer">
            {composer}
            <span role="status" className="sr-only">
              {last.reply && "Response complete."}
            </span>
          </div>
        </>
      )}
      {active && source && <SourcePassage source={source} close={() => setSource(null)} />}
    </main>
  );
}
