import { BookOpen, Database, MessageCircle, Workflow } from "lucide-react";

const architecture = [
  [MessageCircle, "Question", "Ask sends your question and search preference to /v1/answer."],
  [Workflow, "Routing", "FastAPI runs your chosen method or lets Auto select one."],
  [Database, "Retrieval", "PostgreSQL and pgvector supply matching texts and passages."],
  [BookOpen, "Cited answer", "The model cites numbered passages. Each citation opens its source."],
] as const;

export function Architecture() {
  return (
    <ol className="architecture" aria-label="From question to answer">
      {architecture.map(([Icon, title, detail]) => (
        <li key={title}>
          <span><Icon size={22} strokeWidth={1.6} aria-hidden="true" /></span>
          <strong>{title}</strong>
          {detail}
        </li>
      ))}
    </ol>
  );
}

type Method = {
  id: string;
  purpose: string;
  steps: [string, string][];
  detail: string;
};

export const methods: Method[] = [
  {
    id: "auto",
    purpose: "Choose a search to fit the question.",
    steps: [
      ["Find a reference", "A recognized title or ID goes to Specific sutta."],
      ["Check the scope", "A broad explanation goes to Three-part search."],
      ["Use the default", "Hybrid handles the remaining questions."],
    ],
    detail: "Ask checks these rules in order. A named discourse takes priority over a broad question. Choosing a method yourself skips Auto.",
  },
  {
    id: "hybrid",
    purpose: "Balance exact wording with related meanings.",
    steps: [
      ["Match meaning", "Compare the question’s embedding with passage vectors."],
      ["Match words", "Search the PostgreSQL full-text index for the question’s terms."],
      ["Combine ranks", "Give a passage credit for its position in each list."],
    ],
    detail: "Weighted reciprocal rank fusion adds 0.6 ÷ (60 + rank) for meaning and 0.4 ÷ (60 + rank) for keywords. Missing matches add zero. If semantic search is temporarily unavailable, keyword matches can still supply results.",
  },
  {
    id: "sutta_map",
    purpose: "Find teachings that address a practice need.",
    steps: [
      ["Identify the need", "A model matches everyday language to curated practice needs."],
      ["Gather readings", "Look up recommendations, search titles and run Hybrid on the question."],
      ["Rank discourses", "Give guidance the most weight. Agreement across searches can lift other texts."],
      ["Read within each", "Pick the closest passage per text. Fill gaps from Hybrid to preserve breadth."],
    ],
    detail: "Someone can describe a difficulty without knowing its traditional name. The need supplies search terms and recommended readings. Core readings come before supporting and advanced ones. Cautions never boost a result.",
  },
  {
    id: "sutta_lookup",
    purpose: "Stay within a named discourse or section.",
    steps: [
      ["Resolve the text", "Match the discourse ID or title to a document."],
      ["Narrow the scope", "Check for a section number or practice step."],
      ["Select passages", "Return passages from the requested text."],
    ],
    detail: "An explicit ID takes priority over a title. Restricting the search to that document keeps similar wording in other discourses from taking its place.",
  },
  {
    id: "three_part",
    purpose: "Cover practice, illustrations and concepts.",
    steps: [
      ["Identify a topic", "Separate the subject from the request for an explanation."],
      ["Search three ways", "Run Hybrid for instructions, similes and meaning."],
      ["Interleave", "Take turns drawing passages from each list and skip repeats."],
    ],
    detail: "The three searches share one passage budget. Alternating between them gives each angle a chance to contribute even when one has many close matches.",
  },
  {
    id: "sutta_cards",
    purpose: "Search descriptions of whole discourses.",
    steps: [
      ["Match descriptions", "Search teaching summaries by words and meaning."],
      ["Check passages", "Run Hybrid against the original text as well."],
      ["Select evidence", "Combine discourse ranks and read one passage from each text."],
    ],
    detail: "Descriptions capture what a teaching covers and who it may help. This method skips need classification, curated guidance and links. It requires a complete description index.",
  },
  {
    id: "hybrid_one_per_sutta",
    purpose: "Show a wider range of texts.",
    steps: [
      ["Run Hybrid", "Combine meaning and keyword rankings."],
      ["Group by text", "Keep the first passage from each discourse."],
      ["Preserve order", "Show the remaining passages in their original rank order."],
    ],
    detail: "A single discourse can dominate Hybrid results. Filtering repeated documents makes room for other readings, though it can hide useful passages from the same text.",
  },
  {
    id: "similarity",
    purpose: "Find passages with a similar meaning.",
    steps: [
      ["Embed", "Represent the question as a vector of numbers."],
      ["Compare", "Measure cosine distance to stored passage vectors."],
      ["Return neighbors", "Show the passages with the smallest distances first."],
    ],
    detail: "This works across differences in wording. Several passages with nearly identical language can occupy the top positions.",
  },
  {
    id: "threshold",
    purpose: "Exclude weak semantic matches.",
    steps: [
      ["Find candidates", "Search for the closest passage vectors."],
      ["Check relevance", "Compare each relevance score with the minimum."],
      ["Filter", "Keep only passages that meet the cutoff."],
    ],
    detail: "A stricter cutoff can return fewer passages than requested, including none. A relevance score measures similarity to the question.",
  },
  {
    id: "mmr",
    purpose: "Reduce repetition among similar passages.",
    steps: [
      ["Gather candidates", "Fetch a pool of nearby passage vectors."],
      ["Select a match", "Begin with the closest passage."],
      ["Diversify", "Favor relevant passages that add something different."],
    ],
    detail: "Maximal marginal relevance balances similarity to the question against overlap with passages already selected. A larger candidate pool gives the method more choices.",
  },
];

export function SearchFlow({ method }: { method: Method }) {
  return (
    <ol className="method-path" aria-label="Search steps">
      {method.steps.map(([title, description]) => (
        <li key={title}><strong>{title}</strong>{description}</li>
      ))}
    </ol>
  );
}
