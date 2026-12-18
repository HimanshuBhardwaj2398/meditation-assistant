import { apiFetch } from "./http.ts";
export interface DocumentSummary {
  id: number;
  title: string;
  uid: string | null;
  nikaya: string | null;
  status: string;
}

export interface DocumentDetail extends DocumentSummary {
  description: string | null;
  tags: string[];
  source: string | null;
  reading_url: string | null;
  author_uid: string | null;
  lang: string | null;
  doc_type: string | null;
  category: string | null;
  created_at: string;
}

interface DocumentPage {
  items: DocumentSummary[];
  total: number;
  limit: number;
  offset: number;
}

export interface Chunk {
  uuid: string;
  chunk_index: number;
  headers: string[];
  text: string;
}

export class ApiError extends Error {
  constructor(readonly status: number) {
    super("HTTP " + status);
  }
}

export async function getJson<T>(path: string, signal: AbortSignal): Promise<T> {
  const response = await apiFetch(path, { signal });
  if (!response.ok) throw new ApiError(response.status);
  return response.json();
}

export const pageSize = 20;

export function listDocuments(nikaya: string, offset: number, signal: AbortSignal) {
  const params = new URLSearchParams({ limit: String(pageSize), offset: String(offset) });
  if (nikaya) params.set("nikaya", nikaya);
  return getJson<DocumentPage>("/v1/documents?" + params, signal);
}

export function getChunks(id: number, signal: AbortSignal) {
  return getJson<{ items: Chunk[] }>(`/v1/documents/${id}/chunks`, signal);
}

export function getDocument(id: number, signal: AbortSignal) {
  return getJson<DocumentDetail>(`/v1/documents/${id}`, signal);
}
