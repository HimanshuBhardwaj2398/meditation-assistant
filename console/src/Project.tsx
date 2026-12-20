import { issues, roadmapUrl, suggestionUrl } from "./roadmap";
import { Link } from "react-router";
import { strategyName } from "./playgroundApi";
import "./project.css";

const methods = [
  [
    "similarity",
    "Question vector → nearest passages",
    "Cosine distance ranks meaning. Lower is closer, even when the wording differs.",
  ],
  [
    "threshold",
    "Vector matches → minimum relevance",
    "Drops weak matches. A strict cutoff can leave fewer than k passages.",
  ],
  [
    "mmr",
    "Candidate pool → diverse selection",
    "Maximal marginal relevance penalizes similarity to passages already selected. Increase fetch_k to give it more candidates.",
  ],
  [
    "hybrid",
    "Vector + full-text ranks → fused list",
    "Reciprocal rank fusion adds weighted contributions of 1 / (60 + rank) across lists. A high rank in both helps.",
  ],
  [
    "hybrid_one_per_sutta",
    "Hybrid ranks → distinct discourses",
    "Keeps one passage per discourse. Useful for breadth when one text dominates the results.",
  ],
  [
    "three_part",
    "Practice + examples + concepts → interleaved list",
    "Runs three hybrid searches and removes duplicates as it alternates between lists.",
  ],
  [
    "sutta_lookup",
    "ID or title → passages within one text",
    "An explicit ID takes priority. A section number can narrow the search further.",
  ],
  [
    "sutta_cards",
    "Descriptions + keywords + passages → discourses",
    "Matches discourse descriptions alongside hybrid passage search. Requires a complete description index.",
  ],
  [
    "sutta_map",
    "Question → practice needs → discourses",
    "A model selects curated needs. Guidance, titles and hybrid matches help pick one passage per discourse.",
  ],
];

function Flow({ steps }: { steps: string[][] }) {
  return (
    <ol className="flow">
      {steps.map(([title, ...lines]) => (
        <li key={title}>
          <strong>{title}</strong>
          {lines.map((line) => (
            <span key={line}>{line}</span>
          ))}
        </li>
      ))}
    </ol>
  );
}

export function Guide() {
  return (
    <main className="container project">
      <header className="archive-heading">
        <h1>How it works</h1>
        <p>Follow a question from the search box to the passage behind a citation.</p>
      </header>
      <h2>Ask the texts</h2>
      <Flow
        steps={[
          ["Question", "POST /v1/answer", "Each request starts fresh."],
          [
            "Auto chooses a search",
            "Named text → Specific sutta",
            "Broad explanation → Three-part search",
            "Focused topic → Hybrid",
          ],
          [
            "Gather evidence",
            "Rank passages and assemble the model’s context with numbered sources.",
          ],
          ["Read the answer", "Open a citation to check the wording against the original passage."],
        ]}
      />
      <p>
        Choose a method yourself to override Auto. SuttaMap adds a model call to match practice
        needs. Expand “How this answer was made” to see each search step and distinguish passages
        found, sent to the model and cited in the answer. Run the original question again to compare
        the last two answers.
      </p>
      <h2>Compare search methods</h2>
      <p>
        Try “How do I work with restlessness?” with Hybrid and MMR. Compare the first five passages
        for relevance and repetition. Scores use different scales across methods. Available methods
        depend on the server.
      </p>
      <dl className="methods">
        {methods.map(([id, path, detail]) => (
          <div key={id}>
            <dt>{strategyName(id)}</dt>
            <dd>
              <strong>{path}</strong>
              {detail}
            </dd>
          </div>
        ))}
      </dl>
      <Link to="/retrieval">Compare searches →</Link>
      <h2>Conversational chat</h2>
      <p>
        The development API adds an evidence check and a retry loop. This flow is separate from{" "}
        <Link to="/ask">Ask the texts</Link>.
      </p>
      <Flow
        steps={[
          [
            "Interpret",
            "POST /v1/chat",
            "Other intent → reply directly",
            "Text question → retrieve",
          ],
          ["Retrieve", "Search for passages using the interpreted query and strategy."],
          [
            "Grade evidence",
            "Enough → answer",
            "Weak → rewrite and return to retrieval if allowed",
          ],
          [
            "Respond",
            "Cite supporting passages. If evidence is weak for a specific sutta or retries run out, ask for clarification.",
          ],
        ]}
      />
      <Link to="/releases">Releases &amp; research →</Link>
    </main>
  );
}

const linear = roadmapUrl(import.meta.env.VITE_PUBLIC_LINEAR_URL);

const studies = [
  {
    topic: "Finding discourses in everyday language",
    finding:
      "On 40 questions, the first five results recovered 25% of the labeled discourses on average with description cards and 22.5% with hybrid search. The difference was too uncertain to change the default.",
    next: "Keep the settings fixed and compare both methods on new questions labeled independently. Measure search time separately.",
  },
  {
    topic: "Rewriting a question before search",
    finding:
      "Across two question sets, no rewrite method consistently improved how many relevant discourses appeared in the first five results. The tests measured retrieval only.",
    next: "Compare the original question with a search that also uses rewrites. Check whether citations support the answer and record how long readers wait.",
  },
];

export function Releases() {
  return (
    <main className="container project">
      <header className="archive-heading">
        <h1>Releases &amp; research</h1>
        <p>What’s changed in Inward and which questions we’d like to study next.</p>
      </header>
      <h2>Release notes</h2>
      <time dateTime="2026-12-20">20 December 2026</time>
      <h3>Search within a discourse</h3>
      <p>
        <Link to="/ask">Ask the texts</Link> recognizes titles and IDs. Try “Summarise section 4.1
        of MN 10” and open a citation to check the section.
      </p>
      <h3>Explore a topic from three angles</h3>
      <p>
        Broad questions now draw on practice instructions, examples and concepts.{" "}
        <Link to="/guide">See how the methods work</Link> or{" "}
        <Link to="/retrieval">compare results</Link> side by side.
      </p>
      <h2>Research roadmap</h2>
      <p>Explore the December experiments and the next tests we’re considering.</p>
      {linear && <a href={linear}>View the roadmap on Linear ↗</a>}
      <div className="studies">
        {studies.map(({ topic, finding, next }) => (
          <details key={topic}>
            <summary>{topic}</summary>
            <p>
              <strong>What we found</strong> {finding}
            </p>
            <p>
              <strong>Proposed test</strong> {next}
            </p>
            <a href={suggestionUrl(topic)}>Suggest a follow-up on GitHub ↗</a>
          </details>
        ))}
      </div>
      <h2>Suggest a change</h2>
      <p>GitHub opens a draft for you to review before posting. Leave out personal details.</p>
      <div className="feedback-links">
        <a href={suggestionUrl("Inward")}>Start a suggestion ↗</a>
        <a href={issues}>Browse existing issues ↗</a>
      </div>
    </main>
  );
}
