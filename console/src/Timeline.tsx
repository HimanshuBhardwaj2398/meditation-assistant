import type { Execution, Step } from "./askApi";
import { strategyName } from "./playgroundApi";

const reasons: Record<string, string> = {
  named_text: "You named a discourse",
  broad_question: "Your question asks for a broad explanation",
  topic: "Your question focuses on a topic",
  user_selected: "You chose the search method",
  one_text_required: "One discourse title or ID is needed",
  small_talk: "Reply without searching",
  one_word: "More detail is needed",
  missing_step_reference: "The step needs a text or practice",
};

const actions: Record<string, string> = {
  route: "Choose a search method",
  retrieve: "Find passages",
  semantic: "Match meaning",
  keywords: "Match words",
  fusion: "Combine rankings",
  enrich: "Look up source details",
  merge: "Interleave results · duplicates skipped",
  resolve: "Match discourse IDs",
  load_text: "Load passages from the text",
  sections: "Select relevant sections",
  classify: "Match practice needs",
  embedding: "Encode the question",
  guidance: "Look up guidance",
  titles: "Match title keywords",
  card_vector: "Match discourse descriptions",
  links: "Follow related discourses",
  map_hybrid: "Search for supporting discourses",
  map_fusion: "Rank discourses",
  select_passages: "Choose one passage per discourse",
  backfill: "Additional Hybrid passages",
  context: "Prepare passages for the model",
  generate: "Write the answer",
  citations: "Identify cited passages",
};
export function stepTitle(step: Step) {
  if (step.kind === "facet")
    return "Search for " + (step.reason === "concept" ? "concepts" : (step.reason ?? "passages"));
  return reasons[step.reason ?? ""] ?? actions[step.kind] ?? "Search step";
}

function duration(ms: number) {
  return ms >= 1000 ? (ms / 1000).toFixed(1) + " s" : ms ? ms + " ms" : "<1 ms";
}

function Steps({ steps, parent = null }: { steps: Step[]; parent?: number | null }) {
  const items = steps.filter((s) => s.parent_id === parent);
  if (!items.length) return null;
  return (
    <ol>
      {items.map((s) => {
        const children = steps.some((child) => child.parent_id === s.id);
        const label = (
          <span className="step-line">
            <span>
              {stepTitle(s)}
              {s.count !== null && <b> · {s.count}</b>}
              {s.status === "fallback" && (
                <em>
                  {" "}
                  ·{" "}
                  {s.kind === "classify"
                    ? "Continued without practice labels"
                    : s.kind === "backfill"
                      ? "Hybrid fallback"
                      : "Keyword fallback"}
                </em>
              )}
              {s.status === "failed" && <em> · Failed</em>}
            </span>
            <small>{duration(s.duration_ms)}</small>
          </span>
        );
        return (
          <li key={s.id}>
            {children ? (
              <details>
                <summary>{label}</summary>
                <Steps steps={steps} parent={s.id} />
              </details>
            ) : (
              label
            )}
          </li>
        );
      })}
    </ol>
  );
}

export function methodLabel(run: Execution) {
  return run.requested === "auto" && run.resolved
    ? "Auto → " + strategyName(run.resolved)
    : strategyName(run.requested);
}
export function Timeline({ run }: { run: Execution }) {
  const found = run.steps.find((s) => s.kind === "retrieve")?.count;
  const sent = run.steps.find((s) => s.kind === "context")?.count;
  return (
    <div className="execution">
      <p>
        <strong>{methodLabel(run)}</strong> · {duration(run.duration_ms)}
        {found != null && <> · {found} found</>}
        {sent != null && <> · {sent} sent to the model</>}
        {run.outcome === "answer" && <> · {run.cited.length} cited</>}
      </p>
      <details>
        <summary>
          {run.outcome === "answer" ? "How this answer was made" : "Search details"}
        </summary>
        <Steps steps={run.steps} />
        <small>
          Times include nested steps. Request ID <code>{run.request_id}</code>
        </small>
      </details>
    </div>
  );
}
