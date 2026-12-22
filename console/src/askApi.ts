import type { Citation } from "./chatApi";
import { apiFetch, BusyError } from "./http.ts";

export interface Step {
  id: number;
  parent_id: number | null;
  kind: string;
  reason: string | null;
  status: "started" | "ok" | "failed" | "fallback";
  count: number | null;
  duration_ms: number;
}
export interface Execution {
  request_id: string;
  requested: string;
  resolved: string | null;
  outcome: string;
  duration_ms: number;
  steps: Step[];
  cited: number[];
}
interface Passage {
  rank: number;
  uid: string | null;
  title: string | null;
  text: string;
  document_id: number | null;
  chunk_uuid: string | null;
}
interface Answer {
  question: string;
  answer: string;
  degraded: boolean;
  execution?: Execution;
  passages: Passage[];
  citations: (Omit<Citation, "label" | "source_title" | "chunk_index"> & {
    number: number;
    title: string | null;
    uid: string | null;
  })[];
}

// Reader-facing names. Keys keep the API's order, which availableMethods preserves.
export const methods: Record<string, { name: string; line: string; hint: string }> = {
  auto: {
    name: "Let Inward choose",
    line: "Reads your question and picks a way to search. Texts you name come first.",
    hint: "",
  },
  hybrid: {
    name: "Search all the texts",
    line: "Matches your words and their meaning across the whole library.",
    hint: "Words and meaning, everywhere",
  },
  three_part: {
    name: "Practical guidance",
    line: "Looks for instructions, an example and the idea behind them.",
    hint: "Instructions, example and idea",
  },
  sutta_lookup: {
    name: "Inside one text",
    line: "Stays within one discourse you name, like MN 10 or An Arrow.",
    hint: "Name a text, like MN 10",
  },
  sutta_map: {
    name: "Match my situation",
    line: "Finds discourses about what you are going through. Takes an extra step.",
    hint: "A little slower",
  },
};

// The order people meet the choices in, most useful first.
export const menuOrder = ["auto", "three_part", "sutta_map", "sutta_lookup", "hybrid"];

export function methodName(name: string) {
  return methods[name]?.name ?? name.charAt(0).toUpperCase() + name.slice(1).replaceAll("_", " ");
}

export function availableMethods(names?: string[]) {
  return Object.keys(methods).filter((m) => m === "auto" || names?.includes(m));
}

export class AskFailure extends BusyError {
  execution?: Execution;
  constructor(detail: string, execution?: Execution) {
    super(detail);
    this.execution = execution;
  }
}

export async function readAnswer(
  response: Response,
  progress: (step: Step) => void,
): Promise<Answer> {
  if (!response.ok) {
    if (response.status === 422)
      throw new AskFailure("Check your question or choose Auto and try again.");
    throw new Error();
  }
  if (!response.headers.get("content-type")?.includes("application/x-ndjson"))
    return response.json();
  if (!response.body) throw new Error();
  const reader = response.body.pipeThrough(new TextDecoderStream()).getReader();
  let buffer = "";
  try {
    while (true) {
      const { done, value } = await reader.read();
      if (done)
        throw new AskFailure("The connection closed before the answer arrived. Please try again.");
      const lines = (buffer + value).split("\n");
      buffer = lines.pop()!;
      for (const line of lines) {
        if (!line.trim()) continue;
        const event = JSON.parse(line);
        if (event.type === "done") return event.answer;
        if (event.type === "error") throw new AskFailure(event.detail, event.execution);
        if (event.type !== "step") throw new Error();
        progress(event.step);
      }
    }
  } finally {
    reader.cancel().catch(() => {});
  }
}

export async function ask(
  question: string,
  strategy: string,
  stream: boolean,
  progress: (step: Step) => void,
) {
  const response = await apiFetch("/v1/answer", {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
      Accept: stream ? "application/x-ndjson" : "application/json",
    },
    body: JSON.stringify(strategy === "auto" ? { question } : { question, strategy }),
  });
  const data = await readAnswer(response, progress);
  if (strategy !== "auto" && data.execution?.requested !== strategy)
    throw new AskFailure("The server could not confirm your choice. Please retry with Auto.");
  return {
    ...data,
    citations: data.citations.map((c) => ({
      ...c,
      label: "[" + c.number + "]",
      source_title:
        c.uid && !c.title?.toLowerCase().startsWith(c.uid.toLowerCase())
          ? [c.uid.toUpperCase(), c.title].filter(Boolean).join(" · ")
          : c.title,
      chunk_index: null,
    })),
  };
}

export type Result = Awaited<ReturnType<typeof ask>>;
