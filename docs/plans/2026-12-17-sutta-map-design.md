# Sutta map: pick the right suttas first, then read them

- **Status:** approved 2026-12-17. Not built yet.
- **Research:** [2026-12-17-sutta-map-research.md](2026-12-17-sutta-map-research.md)
- **Builds on:** [retrieval eval strategy](2026-07-13-retrieval-eval-strategy-design.md) (the eval
  gate). Takes its rules from [enrichment-layer-design.md](enrichment-layer-design.md).

## Decisions

| Question | Decision |
|---|---|
| Architecture | Catalog + needs index + router. Not a full knowledge graph, and not chunk enrichment alone |
| Whose interpretation | Many teachers. Every note is attributed, and disagreements are kept side by side |
| First slice | The hindrances and hard states in meditation |
| Where the eval's right answers come from | Split sources: each source sits on exactly one side, map or eval. Thanissaro Bhikkhu's material is held out for the eval |
| How it is built | Delegated, test-first. The maintainer writes the eval rows and the needs' everyday phrasings, and reviews everything else that is curated |
| Where the map's content comes from | Guidance is extracted from map-side sources with evidence a check verifies, then reviewed by the maintainer. Never written from a model's memory (see [Where the map's content comes from](#where-the-maps-content-comes-from)) |
| Whose voices in the first version | The canon itself, Nyanaponika (Wheel 26) and the Visuddhimagga. More teachers later, each after a licence check, once the first eval shows whether the map helps |

## Why

The idea is a **map of the canon**. For every sutta it records what is in it, what it is for, who
it is for, how to practise it and how to read it, and it links suttas to each other. An agent uses
the map to go from a question to the right suttas, reads inside them, and answers the way a
teacher would, saying who recommends what.

Three measurements from this repo say plain retrieval struggles at this:

1. **"Closest in meaning" separates suttas poorly.** The corpus forms no topic clusters, and 64% of
   every embedding points in one shared direction.
2. **The keyword half of hybrid gives up on conversational questions.** "how do I deal with
   restlessness while meditating" matched 0 chunks when every word must match.
3. **People describe experiences; suttas name teachings.** "My mind won't settle" is
   *uddhacca-kukkucca*, restlessness-and-worry, one of the five hindrances. Neither shared words
   nor embeddings reliably connect the two.

Teachers bridge this gap by **matching a text to a need**: Meghiya (Ud 4.1), MN 62, MN 20, SN 46.51,
and the Visuddhimagga's temperaments (see the research doc, §1). The map copies that method. An LLM
*classifies* the question into a fixed list of needs, and each need looks up the suttas teachers
recommend for it. That main path does not depend on word overlap or embedding similarity.
Similarity search over the cards stays as a fallback for questions the list does not cover.

## The picture

A librarian with three things:

1. **a card for every sutta**;
2. **a list of common needs**, each with the suttas teachers recommend for it;
3. **a few "see also" links** between cards.

A question flows: understand the need → pick suttas → read inside them → answer.

```
question
   │
   ▼
classify needs (fixed list) ───────┐
   │                               │
   ▼                               ▼
need → sutta lookup     search over cards     1 hop of links
   └──────────────┬──────────────────┘
                  ▼
     fuse (RRF), keep the "why" for each sutta
                  │
                  ▼
     read: best chunk inside each chosen sutta
     + a small global hybrid fallback
                  │
                  ▼
     answer with reading notes and cautions, attributed
```

## Sources, and the two sides

`data/suttamap/sources.yaml` lists every source:
- `id`, `name`, `url`, `licence`, `tradition`;
- `side: map | eval`;
- `storage: text_ok | refs_only`.

`refs_only` means only need → sutta pairs and our own one-line notes may be stored, never the
source's text. It applies to sources whose licence is unclear, such as Nyanaponika's Wheel 26.

Two sources are never used: the Comprehensive Index of Pāli Suttas (its terms ban AI use) and the
Ajahn Pasanno archive (it asks people not to build AI versions of him; ask permission first).

**Why two sides.** If one source both builds the map and supplies the eval's right answers, the eval
measures agreement with itself. `suttamap/checks.py` fails the build when:

1. a source appears on both sides;
2. a guidance entry cites an eval-side source;
3. an eval question is a near-copy of an `example_phrasings` entry in `needs.yaml` (difflib
   ratio ≥ 0.8), so the classifier can't win by recognising wording it was given;
4. a `refs_only` source carries more than a short note.

## Where the map's content comes from

Each part of the map has its own kind of source, and none of it is written from a model's memory.

| Part | What it says | Source | Made by |
|---|---|---|---|
| Card, v0 | What is in the sutta | SuttaCentral's title, Pāli title and blurb (CC0) | The build, automatically |
| Card, v1 (Phase 3) | Who it was taught to, why, how to practise it, when not to | The sutta's own text; every claim quotes it | An LLM drafts, the maintainer reviews |
| Needs | What people bring | The canon's names for problems (the five hindrances and the hard states around them), taken from the map-side sources' own headings | Claude drafts the skeleton; the maintainer adds everyday example phrasings and reviews |
| Guidance | Which sutta helps with which need | Map-side sources only (below) | Claude extracts, a check verifies, the maintainer reviews |
| Links | Which suttas belong together | SuttaCentral parallels; passages repeated across suttas, found by our own embeddings; the canon's own sequences | The build, plus a small hand-written file |

**Map-side sources for the first slice:**
- **The suttas that match a remedy to a problem themselves:** Ud 4.1 / AN 9.3, MN 20, SN 46.51,
  AN 6.13 and MN 62, with SN 54.9 as a caution.
- **Nyanaponika Thera, *The Five Mental Hindrances and Their Conquest* (Wheel 26):** arranged
  hindrance by hindrance. It cites about 22 distinct suttas; checked 2026-12-17, these include
  SN 46:51, SN 46:53, SN 46:55, AN 5:23, AN 5:51, MN 10 and MN 62. Refs only.
- **Visuddhimagga III §74–102:** which meditation subject suits which temperament. It names
  practices, not suttas, so it shapes the needs list rather than the guidance. Refs only.

More teachers come later, one at a time, each after a licence check. The first version measures
whether the map helps at all before widening whose voices it carries.

**Guidance is extracted with evidence, not written from memory.** Claude's training includes
Thanissaro Bhikkhu's writing, which supplies the eval's right answers, so guidance written from
memory could leak those answers into the map. Instead:

1. The build fetches each map-side source's text into a local cache that is never committed
   (`data/suttamap/build/sources/`).
2. Claude copies out each need → sutta pair the source itself cites and writes a short note in
   its own words. Each entry records its evidence:
   - teacher sources: `cited_as`, the citation exactly as the source prints it ("SN 46:51");
   - the canon's own prescriptions: `quote`, a short line from the sutta.
3. A check confirms the evidence. `cited_as` must appear in the cached source text and resolve to
   the entry's sutta. `quote` must appear in that sutta's text in the corpus. An entry that fails
   is dropped.
4. The maintainer reviews the file and keeps, edits or deletes each entry. The review copy shows
   the source's sentence around each citation. It stays in the uncommitted cache, because
   refs-only text may not be stored in git.

One risk remains: memory can still sway *which* of the cited pairs get picked out. The check makes
every pair traceable to a document, and the maintainer's review and the held-out eval guard the
selection.

**How much the free base layer covers.** These are SuttaCentral blurbs, measured 2026-12-17:

| Collection | Suttas with a blurb |
|---|---|
| DN | 34 of 34 |
| MN | 152 of 152 |
| AN 4 | 271 of 278 |
| SN 35 | 171 of 201 |
| SN 46 | 57 of 87 |
| AN 9 | 47 of 82 |

A sutta without a blurb gets a card with only its title. SuttaCentral's `difficulty` is set for DN
and MN only and is null for SN and AN, so many cards have no `level`.

## Data

YAML in git is the source of truth. The tables are a cache that can be rebuilt from it, the same
rule as the eval JSONL.

**Curated files** (made as [described above](#where-the-maps-content-comes-from), all reviewed by
the maintainer):
- `data/suttamap/needs.yaml`: about 20 needs for the first slice. Each has a `slug`, a `label`, a
  plain description, example phrasings (the maintainer's own words), canonical terms (e.g.
  *uddhacca-kukkucca*) and a `parent` (e.g. `hindrance`).
- `data/suttamap/guidance.yaml`: need → sutta entries. Each has a `role`
  (`core | supporting | advanced | caution`), a map-side `source_id`, a short note in our own words,
  and its evidence (`cited_as` or `quote`).
- `data/suttamap/sequences.yaml`: the canon's own orderings, such as the graduated talk and the
  gradual training in MN 27 and MN 107.

**Tables**, from one Alembic migration:

| Table | What a row is |
|---|---|
| `suttamap_sources` | One source, with its side, licence and tradition |
| `suttamap_needs` | One need |
| `suttamap_need_suttas` | "For this need, this source recommends this sutta, in this role" |
| `suttamap_cards` | One sutta: `uid`, `document_id`, titles, `blurb`, `level`, `card_text`, `card_level` (v0 or v1), plus a generated tsvector on `card_text`. Phase 3 adds the deep-card fields (`summary`, `audience`, `occasion`, `practice_instructions`, `use_when`, `cautions`, `reading_notes`, `model_version`, `reviewed`) |
| `suttamap_card_claims` (Phase 3) | One claim on a card, with its evidence quote and source, so you can always see who said it |
| `suttamap_links` | `parallel`, `same_formula` or `next_step`, with a source |

The tables carry a `suttamap_` prefix because names like `needs` are too generic for a shared schema.

## Cards

- **v0, for all ~4,050 suttas, with no LLM cost.** Title, SuttaCentral blurb (human-written, CC0),
  SuttaCentral's `difficulty` value as the card's `level` where it exists (DN and MN only),
  parallels and pericope-family membership. `card_text` is the title plus the blurb, or the title
  alone where SuttaCentral has no blurb. Blurbs are
  fetched one collection at a time with the existing `ingestion/suttacentral.py` client, pausing
  between requests.
- **v1 deep cards, for the slice only (~60–120 suttas), and only after the first eval verdict.**
  An LLM (local qwen3:8b or the Groq free tier) drafts them from the sutta's chunks. Every claim
  needs a quote that appears in the text, or it is rejected. The maintainer reviews them in a YAML
  review file. A v0-versus-v1 eval run then measures whether deep cards help beyond blurbs.

## Links

Only cheap, trustworthy kinds:

| Kind | Where it comes from |
|---|---|
| `parallel` | SuttaCentral parallels data |
| `same_formula` | `atlas/pericopes.py` families, rolled up from chunks to sutta pairs |
| `next_step` | `sequences.yaml` |
| `expands` | Curated by hand; deferred until a need for it shows |

## At question time: `SuttaMapService` behind `SuttaMapRetriever`

`suttamap/service.py` holds the logic. `retrieval/sutta_map.py` is the first adapter over it: it
implements the `Retriever` port (`retrieval/base.py`) and registers as `sutta_map` in
`retrieval/registry.py`. The eval harness, `POST /v1/retrieve` and the playground then get it for
free. Inside `retrieve(question, k)`:

1. **Classify needs.** `NeedClassifier` uses `LLMClient` and `parse_structured_with_retry` at
   temperature 0. Its output is validated against the slugs in `needs`, and it returns `needs[]`
   (possibly empty) plus a canonical-terms query.
2. **Gather candidate suttas from five channels:**
   - the guidance lookup in `suttamap_need_suttas`, leaving out `caution` entries;
   - card vector search: Voyage vector search over `card_text` in its own PGVector collection;
   - card keyword search over the card tsvector, run with the canonical terms (any term may match)
     rather than the raw question;
   - hybrid chunk search, with each chunk mapped to its sutta;
   - one hop of `suttamap_links` from the top five suttas so far.
3. **Fuse** the channels with reciprocal rank fusion (RRF): each list's rank becomes a score, and
   the scores are added. Keep the *why* for each sutta: the channel, the need and the source.
4. **Read inside the chosen suttas.** One scoped pgvector query over chunks
   (`WHERE document_id IN (…) ORDER BY embedding <=> query`) reuses the question's single embedding.
   It returns the best chunk per sutta (`chunks_per_sutta=1` by default), then a small global hybrid
   fallback, so the map can never hide a good chunk it doesn't know about.

`RetrievalEngine` is not changed, so the eval-gated ranking code stays as it is.

**The control arm.** `hybrid_one_per_sutta` wraps hybrid, fetches 3×k chunks and keeps the best
chunk per sutta. Hybrid often returns several chunks of one sutta, and the eval removes the
duplicates. If `sutta_map` beats hybrid only because it shows more *different* suttas, this control
will show that.

## How the map is exposed: one core, several doors

Decided 2026-12-17. The map's logic lives once, in a plain library, `suttamap/service.py`:
- `find_suttas(question)` returns ranked suttas, each with its *why*;
- `card(uid)`;
- `related(uid)`;
- `read_inside(uids, question)`.

Each way of using the map is a thin adapter over that service, added in this order:

| Door | When | Why this order |
|---|---|---|
| 1. The `sutta_map` retrieval strategy (`retrieval/sutta_map.py`) | Now | The eval gate is defined on the `Retriever` port. If the map can't beat hybrid at picking suttas, no wrapper will rescue it |
| 2. A fixed step in the agent's graph, which puts the chosen cards' notes and cautions into the answer prompt | After a winning verdict | Cautions (SN 54.9) must be applied by code every time, not only when a model chooses to call a tool |
| 3. Tools for follow-ups (`get_card`, `related`) through the registry-as-tool-catalog seam from the agentic RAG design | When the model ladder calls tools reliably, measured first | Follow-ups ("tell me more about MN 20", "what if that doesn't work?") are browsing, where tool calling fits. Small open models are weak at it, and tool paths can't be scored with IR metrics |
| 4. A read-only MCP server (find_suttas, get_card, related_suttas; the needs list and cards as resources) | Only if outside apps (Claude Desktop, other agents) should use the map | MCP is a transport, not a brain. The internal agent calling its own MCP server would add a hop for nothing. Expose only CC0 blurbs, our own notes, and references |

**Not a separate agent.** The map's job is to select suttas and supply context, and both are
deterministic. A second agent loop would add latency and a second thing to evaluate, for no gain
we can measure. Revisit this if the map must carry a practice across conversations (MN 20's "if
this method fails, try the next" over days). That is memory and state, and belongs with the
personal-memory layer in [enrichment-layer-design.md](enrichment-layer-design.md).

## Interpretation and safety

- **Attribution.** Every `use_when` and reading note names its source, and
  `suttamap_sources.tradition` records the lineage. Where teachers disagree, the views sit side by
  side. The answer prompt says "X recommends…, Y reads it as…" and never states an interpretation
  without naming its source.
- **Cautions.** A card's `cautions` field and the `caution` role carry "not for this person, not
  now". In SN 54.9, monks practising foulness meditation took their own lives. So questions that
  look like a crisis route to care, never to body-disgust or death contemplations. This gets a
  deterministic test.

## Eval gate

Nothing becomes the default without passing it.

- **The unit is the sutta.** `EvalRow.sutta_uids` already resolve to document ids
  (`resolve_sutta_anchors` in `evals/run.py`), and document-level scoring removes duplicates.
- **Dataset: `data/evals/suttamap_slice_v1.jsonl`, about 40 rows.** Questions are written in
  everyday words. The right suttas are labelled from held-out Thanissaro Bhikkhu material on
  dhammatalks.org. Each row records where its label came from in a new optional `label_source`
  field on `EvalRow`.
- **Arms:** `hybrid`, `hybrid_one_per_sutta` and `sutta_map`. They run on the slice set and on the
  23 `retrieval_v1` rows, which guard against getting worse on canonical questions.
- **Metrics:**
  - Recall@5 and Recall@10: how many of the right suttas appear in the top 5 or 10.
  - MRR: how high the first right sutta ranks.
  - The paired bootstrap from `evals/stats.py`.
- **Promotion:** `sutta_map` must beat **both** controls with a confidence interval clear of zero,
  and must not get worse on `retrieval_v1`.
- **Honest limits.** Forty rows can only show a big difference. Teacher Q&A rows, from the teacher
  Q&A plan, already sit on the eval side and will strengthen the set later. Record the classifier
  model id in each results file.

## Build order

- **Phase 0, the instrument first:**
  1. Freeze `corpus_manifest_v2.json`.
  2. Write `sources.yaml` and the checks.
  3. Add the `label_source` field.
  4. *Maintainer:* write the slice eval rows.
  5. Run a baseline of `hybrid` and `hybrid_one_per_sutta`.
- **Phase 1, the map data:**
  1. The migration and ORM models.
  2. The v0 card fetch.
  3. The links.
  4. The evidence check, then the extraction: Claude drafts `needs.yaml` and `guidance.yaml`
     from the map-side sources. *Maintainer:* review the drafts and add the everyday example
     phrasings.
  5. The `suttamap.build` CLI: YAML to tables, idempotent. It runs the checks first, and
     `--dry-run` prints counts.
  6. Card embeddings: about 0.6M Voyage tokens, batched and resumable.
- **Phase 2, the router and the verdict:**
  1. `NeedClassifier`.
  2. `SuttaMapRetriever` and the control arm.
  3. Registry entries.
  4. Eval runs. Write the verdict below.
- **Phase 3, only if Phase 2 wins or comes close:**
  1. v1 deep cards, with the quote check.
  2. *Maintainer:* review the cards.
  3. A v0-versus-v1 eval.
  4. Answer enrichment and caution routing.
  5. `needs` on the agent's `InterpretedQuery`, so the question is classified only once.
  6. Arm C (`hybrid_card_context`, chunks embedded with their card's summary in front) only if it is
     still worth testing.

## Cost

The budget is $0.
- v0 cards and links: free.
- Card embeddings: about 0.6M tokens, within Voyage's free allowance.
- The classifier: one LLM call per question, on Groq's free tier or local Ollama.
- Deep cards: about 100 drafting calls.
- Arm C's re-embedding of 7,144 chunks: deferred.

## What this is not

- **Not a general concept graph.** That stays in [enrichment-layer-design.md](enrichment-layer-design.md),
  deferred until this design shows a gap only multi-hop retrieval can close.
- **Not an answer-quality eval.** Phase 3's answer changes need a judged check, which is out of
  scope here.

## Verdict

**2026-12-18: do not promote.** `sutta_map` beat neither control on the slice, and it did clearly worse
on `retrieval_v1`. It stays registered but switched off (`SUTTAMAP_ENABLED` unset).

**What ran.** Two eval runs on the Neon branch, against corpus manifest v2:
- the slice, 40 rows, scored by each row's suttas: `data/evals/results/8a5792c-20261218T110203.json`;
- `retrieval_v1`, 23 rows, `--score-by sutta`: `data/evals/results/24c47c4-20261218T111958.json`.

The two commits differ only in a test fixture. The settings were frozen before either run:

| Setting | Value |
|---|---|
| Classifier | `groq/qwen/qwen3.8-27b`. Not GPT-family, because GPT wrote the slice's questions |
| Channel weights | guidance 1.5, chunk hybrid 0.6, card keyword 0.5, card vector 0.5, links 0.3 |
| Fusion | `rrf_k` 60, 20 candidate suttas, depth 30 per channel |

Neither run had errors or classifier fallbacks.

| Arm | Slice R@5 | Slice R@10 | Slice MRR | v1 R@5 | v1 R@10 | v1 MRR |
|---|---|---|---|---|---|---|
| hybrid | 0.225 | 0.275 | 0.118 | 0.435 | 0.522 | 0.309 |
| hybrid_one_per_sutta | 0.225 | 0.275 | 0.130 | 0.435 | 0.565 | 0.314 |
| sutta_map | 0.113 | 0.138 | 0.094 | 0.087 | 0.304 | 0.057 |

This table pairs `sutta_map` with `hybrid` question by question. Each cell gives the difference, its
95% confidence interval, and the counts of wins (W), losses (L) and ties (T):

| Metric | Slice | retrieval_v1 |
|---|---|---|
| R@5 | −0.11 [−0.25, +0.01], 3W 7L 30T | **−0.35 [−0.52, −0.17], 0W 8L 15T** |
| R@10 | −0.14 [−0.28, 0.00], 3W 8L 29T | **−0.22 [−0.39, −0.04], 0W 5L 18T** |
| MRR | −0.02 [−0.09, +0.05], 5W 9L 26T | **−0.25 [−0.41, −0.11], 1W 11L 11T** |

Against `hybrid_one_per_sutta`, the slice differences are the same or worse. That control itself tied
`hybrid`.

**Where it lost:**
- On colloquial slice rows, the map roughly matched hybrid: R@5 0.125 against 0.156, and MRR 0.096
  against 0.077.
- On canonical-register rows, it collapsed: R@5 0.06 against 0.50 on the slice, and 0.20 against 0.60
  on `retrieval_v1`.

**Why, from diagnostics that counted only.** No eval question was read. The `retrieval_v1` diagnostic
is valid, because the classifier fell back on none of its rows. The slice diagnostic is not: the
classifier fell back on 37 of 40 rows, because the eval runs had used up the Groq free tier.
- **The classifier sends too many questions to a need.** It chose a need for 13 of the 23
  `retrieval_v1` questions, which are general and not about hindrances or hard states.
- **Guidance then crowds the top 5.** At weight 1.5, guidance suttas took 54 of 115 top-5 slots, and
  none of them was a right answer.
- **Right answers are pushed down, not lost.** The control had 10 right suttas in its top 5; the map
  had 2. Of the 8 the map dropped, 7 were still among its 20 candidates.

**Coverage, counted after the runs.** The map knew every right sutta, but only thinly:
- All 36 right suttas in the slice are in the corpus, and 35 of them have a card. A v0 card holds
  only a title and SuttaCentral's one-line blurb.
- Only 8 of the 36 are in the teachers' guidance, under any need. In `retrieval_v1`, it is 4 of 18.
- So the curated channel could reach at most 8 of the slice's 40 rows. Giving guidance more weight
  cannot close that gap. Adding the eval's right answers to the map would close it only by copying
  the answers.

**What these runs cannot say.** 40 rows and 23 rows can show only large effects. The `retrieval_v1`
loss is large and clear. The slice loss is not statistically clear, but no reading of it favours the
map.

**Next (decided 2026-12-18).** These rows have now been looked at, so no setting is ever *tuned* on
them. A new arm may still be measured on them if it is designed without them and frozen before it
runs. Promotion needs a fresh held-out slice.
1. **Describe every sutta.** For all 4,050 suttas, write what each teaches, what it asks the listener
   to do, who it is for, the problems it speaks to and the questions it answers, in everyday words.
   Every claim carries a quote from the sutta's own text. Coverage then holds by construction.
2. **A new arm, `sutta_cards`, searches those descriptions with no classifier in the path.** Its
   channels are card vector, card keyword and chunk hybrid, with frozen weights 0.5 / 0.5 / 0.6. The
   ablation arm `sutta_cards_v0` runs the same code over the blurb cards.
3. **The classifier becomes a workbench with its own labelled practice questions.** Its job moves to
   answering: attaching teacher notes and cautions, and routing crisis questions. It does not rank.
4. The teachers' guidance stays, as attributed notes on the cards. It does not change the ranking.
