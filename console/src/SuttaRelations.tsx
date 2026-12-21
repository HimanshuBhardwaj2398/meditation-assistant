import { useState } from "react";
import "./relations.css";

const entities = {
  needs: ["Needs", "slug", "label, canonical_terms", "The classifier matches questions to practice needs. One need can have many recommendations."],
  need_suttas: ["Guidance", "id", "need_slug, source_id, sutta_uid, role", "Each recommendation pairs one need with a discourse and its source. Its role and position determine priority."],
  sources: ["Sources", "id", "name, author, url", "A source can support many recommendations and links. Its ID records where the guidance came from."],
  descriptions: ["Descriptions", "uid", "fields, card_text", "A card can have one richer description. The separate Sutta cards method searches these descriptions without classifying a need."],
  cards: ["Cards", "uid", "document_id, title", "A card connects a discourse UID to its document. Guidance and links use this UID to point to the discourse."],
  links: ["Links", "id", "src_uid, dst_uid, kind, source_id", "Each link joins two discourses and may cite a source. Parallels and shared formulas work both ways. Next steps only go forward."],
  documents: ["Documents", "id", "title, markdown", "A card can reference one document. A document may have several cards and contains the original text behind its passages."],
  chunks: ["Passages", "id", "document_id, uuid, chunk_text", "Each passage belongs to one document. Its UUID connects it to a vector so search can find the closest passage within that document."],
};
type Entity = keyof typeof entities;
const positions: Record<Entity, [number, number]> = {
  needs: [1, 1], need_suttas: [1, 3], sources: [1, 5],
  descriptions: [3, 1], cards: [3, 3], links: [3, 5],
  documents: [5, 3], chunks: [5, 5],
};

// Endpoints are ordered left to right or top to bottom.
const edges: [Entity, Entity, string, string, string, boolean?][] = [
  ["needs", "need_suttas", "1", "*", "slug → need_slug"],
  ["need_suttas", "sources", "*", "1", "source_id → id"],
  ["need_suttas", "cards", "*", "1", "sutta_uid → uid", true],
  ["sources", "links", "0..1", "*", "id → source_id"],
  ["descriptions", "cards", "0..1", "1", "uid → uid"],
  ["cards", "links", "1", "*", "uid → src_uid / dst_uid", true],
  ["cards", "documents", "*", "0..1", "document_id → id"],
  ["documents", "chunks", "1", "*", "id → document_id"],
];

function table(key: Entity) {
  return key === "documents" || key === "chunks" ? key : "suttamap_" + key;
}

export function SuttaRelations() {
  const [focus, select] = useState<Entity>("cards");
  const [, pk, fields, detail] = entities[focus];
  return (
    <figure className="relations">
      <figcaption>Select a table to trace its connections.</figcaption>
      <div className="er-map">
        {(Object.keys(positions) as Entity[]).map((key) => {
          const [gridRow, gridColumn] = positions[key];
          const [label, id] = entities[key];
          return (
            <button key={key} type="button" style={{ gridRow, gridColumn }}
              aria-label={table(key)} aria-pressed={focus === key} onClick={() => select(key)}>
              <strong>{label}</strong>
              <code>{table(key)}</code>
              <small>PK · {id}</small>
            </button>
          );
        })}
        {edges.map(([from, to, left, right, join, logical]) => {
          const [r, c] = positions[from];
          const [y, x] = positions[to];
          return (
            <div key={join} className="er-edge" aria-hidden="true"
              data-axis={r === y ? "row" : "column"} data-logical={!!logical}
              data-active={from === focus || to === focus}
              style={{ gridRow: (r+y)/2, gridColumn: (c+x)/2 }}>
              <span>{left}</span><span>{right}</span>
            </div>
          );
        })}
      </div>
      <div className="er-legend">
        <span>1 · one</span><span>* · zero or more</span><span>0..1 · optional</span>
        <span className="relation-key">Foreign key</span>
        <span className="relation-key logical">UID lookup</span>
      </div>
      <div className="er-detail" aria-live="polite" aria-atomic="true">
        <strong>{table(focus)}</strong>
        <code>Primary key · {pk}<br />Fields · {fields}</code>
        <p>{detail}</p>
        {edges.map(([a, b, first, last, join, logical]) => {
          if (a !== focus && b !== focus) return null;
          const [left, right] = join.split(" → ");
          return (
            <div key={join} className={logical ? "relation-key logical" : "relation-key"}>
              <code>{a}.{left} ({first}) ↔ {b}.{right} ({last})</code>
            </div>
          );
        })}
      </div>
    </figure>
  );
}
