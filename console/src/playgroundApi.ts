import { apiFetch } from "./http.ts";
import type { Citation } from "./chatApi";

export interface Strategy {
  name: string;
  score_meaning: string | null;
}
export interface ScopeDocument {
  id: number;
  title: string;
}
export interface SearchOptions {
  question: string;
  strategy: string;
  compare_with: string | null;
  k: number;
  fetch_k: number;
  score_threshold: number;
  document_ids: number[];
  generate_answer: boolean;
}
export interface Passage {
  headers: string[];
  result: {
    text: string;
    score: number | null;
    chunk_uuid: string | null;
    document_id: number | null;
    source_title: string | null;
    chunk_index: number | null;
    metadata: Record<string, unknown>;
    rank: number;
  };
}
interface Trace {
  langfuse_trace_url: string | null;
  duration_ms: number;
}
export interface Run {
  degraded?: boolean;
  strategy: string;
  items: Passage[];
  score_meaning: string | null;
  retrieved_count: number;
  duration_ms: number | null;
  trace: (Trace & { fts_query_used: boolean }) | null;
  error: string | null;
}
export interface GroundedAnswer {
  answer: string;
  citations: Citation[];
  trace: Trace & {
    model_id: string;
    context_chunk_count: number;
    system_prompt: string;
    user_prompt: string;
  };
}
export interface PlaygroundResponse {
  runs: Run[];
  answer: GroundedAnswer | null;
  answer_error: string | null;
}

export function strategyName(name: string) {
  const labels: Record<string, string> = {
    mmr: "MMR",
    sutta_map: "SuttaMap",
    sutta_cards: "Sutta cards",
    hybrid_one_per_sutta: "Hybrid (one per sutta)",
    sutta_lookup: "Specific sutta",
    three_part: "Three-part search",
  };
  return labels[name] ?? name.charAt(0).toUpperCase() + name.slice(1);
}

export function scoreLabel(score: number | null) {
  return score === null ? "Unscored" : "Score " + score.toFixed(4);
}

// Do not conflate identical text from different documents or different versions of a chunk.
export function passageKey({ result }: Passage) {
  if (result.chunk_uuid) return "uuid:" + result.chunk_uuid;
  if (result.document_id !== null && result.chunk_index !== null)
    return "index:" + result.document_id + "/" + result.chunk_index;
  return null;
}

export function ranks(items: Passage[]) {
  const map = new Map<string, number>();
  for (const item of items) {
    const key = passageKey(item);
    if (key) map.set(key, item.result.rank);
  }
  return map;
}

export function matches(item: Passage, filter: string) {
  const label = item.result.metadata?.sutta_label;
  return [item.result.text, item.result.source_title, typeof label === "string" ? label : "", ...item.headers].some((value) =>
    value?.toLocaleLowerCase().includes(filter.trim().toLocaleLowerCase()),
  );
}

export async function search(options: SearchOptions): Promise<PlaygroundResponse> {
  const response = await apiFetch("/v1/playground", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(options),
  });
  if (!response.ok) throw new Error("Search failed");
  return response.json();
}
