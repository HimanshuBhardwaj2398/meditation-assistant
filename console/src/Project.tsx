import { SuttaRelations } from "./SuttaRelations";
import { Architecture, methods, SearchFlow } from "./SearchFlow";
import { issues, roadmapUrl, suggestionUrl } from "./roadmap";
import { lazy, Suspense, useEffect, useState } from "react";
import { Link, useSearchParams } from "react-router";
import { strategyName } from "./playgroundApi";
import "./project.css";

const Statistics = lazy(() => import("./Statistics"));

const channels = [
  ["Curated guidance", 1.5],
  ["Hybrid passages", 0.6],
  ["Card keywords", 0.5],
  ["Card embeddings", 0.5],
  ["Related discourses", 0.3],
] as const;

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

function MapDetails() {
  return (
    <>
      <details>
        <summary>Ranking and related discourses</summary>
        <p>
          Bundled SuttaMap combines guidance, title matches and Hybrid passages.
          The indexed version also searches card embeddings and follows direct links
          from the five leading discourses to parallels, shared formulas and next steps.
        </p>
        <figure className="rank-weights">
          <figcaption>Indexed SuttaMap weights</figcaption>
          {channels.map(([name, weight]) => (
            <div key={name}>
              <span>{name}</span>
              <span aria-hidden="true" style={{ width: (weight / 1.5) * 100 + "%" }} />
              <strong>{weight.toFixed(1)}</strong>
            </div>
          ))}
        </figure>
        <p>
          Each list contributes <code>weight ÷ (60 + rank)</code> once per discourse.
          After adding related texts, SuttaMap ranks again and searches inside up to
          20 candidates by default.
        </p>
      </details>
      <details>
        <summary>Database relationships · ER diagram</summary>
        <SuttaRelations />
      </details>
    </>
  );
}

function Research() {
  return (
    <>
      <details>
        <summary>Release notes</summary>
        <time dateTime="2026-12-20">20 December 2026</time>
        <p>
          Ask recognizes discourse titles, IDs and section references.
          Broad questions can draw on practice instructions, illustrations and concepts.
        </p>
      </details>
      {studies.map(({ topic, finding, next }) => (
        <details key={topic}>
          <summary>{topic}</summary>
          <p><strong>What we found</strong> {finding}</p>
          <p><strong>Proposed test</strong> {next}</p>
          <a href={suggestionUrl(topic)}>Suggest a follow-up on GitHub ↗</a>
        </details>
      ))}
      <details>
        <summary>Roadmap and feedback</summary>
        <p>GitHub opens a draft for review. Leave out personal details.</p>
        <div className="feedback-links">
          {linear && <a href={linear}>View the roadmap ↗</a>}
          <a href={suggestionUrl("Inward")}>Start a suggestion ↗</a>
          <a href={issues}>Browse issues ↗</a>
        </div>
      </details>
    </>
  );
}

export function Guide() {
  const [params] = useSearchParams();
  const target = params.get("open");
  const [library, setLibrary] = useState(false);
  useEffect(() => {
    if (!target) return;
    const panel = document.getElementById("guide-" + target);
    if (panel instanceof HTMLDetailsElement) {
      panel.open = true;
      panel.scrollIntoView({ block: "start" });
    }
  }, [target]);

  return (
    <main className="container project">
      <header className="archive-heading">
        <h1>How it works</h1>
        <p>
          For the curious: how Inward finds passages, writes an answer from them, and what we are
          still testing. You don’t need any of this to use Inward.
        </p>
      </header>
      <Architecture />
      <section aria-labelledby="methods-title">
        <div className="methods-heading">
          <h2 id="methods-title">Search methods</h2>
          <Link to="/retrieval">Compare searches →</Link>
        </div>
        {methods.map((method) => (
          <details className="guide-row" name="guide" id={"guide-" + method.id} key={method.id}>
            <summary>
              <strong>{strategyName(method.id)}</strong>
              <span>{method.purpose}</span>
            </summary>
            <div className="guide-body">
              <SearchFlow method={method} />
              <details>
                <summary>{method.id === "sutta_map" ? "Why search by practice need?" : "How it works"}</summary>
                <p>{method.detail}</p>
              </details>
              {method.id === "sutta_map" && <MapDetails />}
            </div>
          </details>
        ))}
      </section>
      <details
        className="guide-row"
        name="guide"
        id="guide-library"
        onToggle={(event) => event.currentTarget.open && setLibrary(true)}
      >
        <summary>
          <strong>The library</strong>
          <span>How many texts Inward holds, and which arrived most recently.</span>
        </summary>
        <div className="guide-body" id="library-overview">
          {library && (
            <Suspense fallback={<p role="status">Loading the library overview…</p>}>
              <Statistics />
            </Suspense>
          )}
        </div>
      </details>
      <details className="guide-row research-row" name="guide" id="guide-research">
        <summary>
          <strong>Releases &amp; research</strong>
          <span>Updates, findings and open questions.</span>
        </summary>
        <div className="guide-body"><Research /></div>
      </details>
    </main>
  );
}
