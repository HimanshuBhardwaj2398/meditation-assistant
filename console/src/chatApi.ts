import { apiFetch } from "./http.ts";

export interface Citation {
  label: string;
  source_title: string | null;
  document_id: number | null;
  chunk_index: number | null;
  chunk_uuid: string | null;
  header_path: string | null;
  excerpt: string;
}

export interface Reply {
  type: "done";
  degraded?: boolean;
  text: string;
  outcome: "answer" | "direct" | "clarify";
  citations: Citation[];
  debug: {
    intent: string | null;
    queries: string[];
    strategy_hint: string | null;
    sufficient: boolean | null;
    missing_info: string | null;
    iterations: number;
    chunks: number;
  };
  trace_url: string | null;
}

export interface Turn {
  question: string;
  text: string;
  reply?: Reply;
  error?: string;
}

type ChatEvent = Reply | { type: "delta"; text: string } | { type: "error" };

export async function askAgent(
  message: string,
  prior: Turn[],
  signal: AbortSignal,
  onText: (text: string) => void,
): Promise<Reply> {
  // Only complete exchanges form context. Never replay a failed or stopped answer.
  const history = prior
    .filter((turn) => turn.reply)
    .slice(-3)
    .flatMap((turn) => [
      { role: "user", content: Array.from(turn.question).slice(0, 2000).join("") },
      { role: "assistant", content: Array.from(turn.text).slice(0, 2000).join("") },
    ]);
  while (history.reduce((n, m) => n + Array.from(m.content).length, 0) > 8000) history.splice(0, 2);
  const response = await apiFetch("/v1/chat", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ message, history }),
    signal,
  });
  if (!response.ok || !response.body) throw new Error("Chat request failed");

  // Transport chunks can split UTF-8 characters and NDJSON lines anywhere.
  const reader = response.body.pipeThrough(new TextDecoderStream()).getReader();
  let buffer = "";
  let text = "";
  try {
    while (true) {
      const { done, value } = await reader.read();
      if (done) throw new Error("Stream ended before the final reply");
      const lines = (buffer + value).split("\n");
      buffer = lines.pop()!;
      for (const line of lines) {
        if (!line.trim()) continue;
        const event: ChatEvent = JSON.parse(line);
        if (event.type === "done") return event;
        if (event.type !== "delta") throw new Error("Agent turn failed");
        text += event.text;
        onText(text);
      }
    }
  } finally {
    reader.cancel().catch(() => {});
  }
}
