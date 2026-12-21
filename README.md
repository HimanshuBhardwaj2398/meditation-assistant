# Inward

[![Quality](https://github.com/HimanshuBhardwaj2398/meditation-assistant/actions/workflows/quality.yml/badge.svg)](https://github.com/HimanshuBhardwaj2398/meditation-assistant/actions/workflows/quality.yml)

Inward helps people understand themselves and cultivate inner peace through Buddhist
teachings and daily practice. Start with a short reflection, read a passage from the
Pali Canon, or ask how a teaching might apply to an everyday situation.

![Inward home screen](docs/images/frontend/home.png)

Inward indexes SuttaCentral texts, PDFs and web pages in PostgreSQL with pgvector.
The chat links answers to source passages. The research tools compare retrieval
strategies against labeled passages and model evaluations.

## Architecture

```mermaid
flowchart LR
    subgraph sources [Sources]
        SC[SuttaCentral API]
        PDF[PDFs via LlamaParse]
        URL[Web pages]
    end
    subgraph pipeline [Ingestion pipeline — DAG of idempotent stages]
        P[Parsing<br/>strategy-selected parser] --> C[Semantic chunking<br/>bge-small boundary detection]
        C --> E[Embedding<br/>Voyage voyage-3.5]
        E --> D[Persistence]
    end
    SC & PDF & URL --> P
    subgraph storage [Neon Postgres]
        M[(documents + chunks)]
        V[(pgvector embeddings)]
        M <-. UUID link .-> V
    end
    D --> M & V
    subgraph query [Query layer]
        R[RetrievalEngine<br/>similarity · MMR · threshold · hybrid]
        A[Grounded answering<br/>with citations]
    end
    V --> R --> A
    A -.-> LF[Langfuse tracing]
```

## Engineering highlights

- **Retrieval evaluation, not vibes** — four strategies (top-k similarity, MMR,
  score threshold, hybrid Postgres full-text + dense) compared in LLM-judged
  eval runs, with an approved eval-gated ladder: every retrieval upgrade must
  beat the incumbent on IR metrics (Recall@5, MRR) against chunk-UUID ground
  truth.
  → [evaluation design](docs/plans/2026-07-13-retrieval-eval-strategy-design.md) ·
  [retrieval/](retrieval/)
- **Grounded answers with provenance** — every answer cites chunk → document →
  sutta, with prompt and latency traces attached.
  → [retrieval/answering.py](retrieval/answering.py)
- **SuttaCentral segmented-text parser** — SuttaCentral is an SPA, so generic
  scrapers see an empty shell. This parser reconstructs the site's HTML from
  bilara translation layers via the public API; a catalog crawler enumerates
  entire Nikāyas and a batch CLI ingests them with duplicate skipping.
  → [design doc](docs/plans/2026-07-10-suttacentral-ingestion-design.md) ·
  [ingestion/suttacentral.py](ingestion/suttacentral.py)
- **DAG ingestion pipeline** — four idempotent stages (parse → chunk → embed →
  persist) with dependency resolution; failed ingestions resume from where
  they stopped. → [ingestion/stages.py](ingestion/stages.py)
- **Dual-store integrity** — relational metadata and vector rows linked by
  UUID, with integrity enforced by tests, a validation UI page, and CLI
  verification scripts. → [db/schema.py](db/schema.py)
- **Multi-provider LLM client** — one interface over Groq, Ollama (local),
  and OpenAI via litellm; swap providers with an env var.
  → [retrieval/llm_client.py](retrieval/llm_client.py)
- **Design-docs-first process** — features are designed in written docs before
  implementation; the repo keeps them public.
  → [docs index](docs/README.md)

## Quickstart

**Prerequisites**: Python 3.11–3.12, Poetry, PostgreSQL with pgvector
(local Docker or [Neon](https://neon.tech)).

```bash
poetry install
cp .env.example .env        # fill in DB_URL, VOYAGE_API_KEY, LLAMAPARSE_API
poetry run alembic upgrade head
```

**Unified workspace**

Install Node.js 22.12+ with npm for the React frontend. The launcher installs the
locked frontend dependencies on first use and builds the workspace before starting the server.

```bash
./run_ui.sh
```

Open [Inward](http://localhost:8501). Choose **Ask** to get a cited answer,
**Explore** to read texts and open the library overview, **Research** to compare methods and follow releases,
or **Manage** to organize documents locally.
To import a PDF or web page, use [Add a document](http://localhost:8501/ingest). The same server provides [API docs](http://localhost:8501/docs)
and the `/v1` endpoints. Reader bookmarks include the collection, page, and document.

React and TypeScript power navigation, the reader, and both research playgrounds.
Use [Compare searches](http://localhost:8501/retrieval) to compare two retrieval strategies,
inspect passages, and optionally generate a cited answer from the primary search.
[Ask the texts](http://localhost:8501/ask) sends one question at a time to `POST /v1/answer`.
Select a numbered citation to read the source passage. Old `/chat` bookmarks open `/ask`.
Agent chat is marked as coming soon. Its API remains available at `POST /v1/chat` for development.
The other tools share one Streamlit session. For live frontend edits, run `npm --prefix console run dev`
alongside the launcher. Vite proxies API and Streamlit traffic to port 8501.

[Under the hood](http://localhost:8501/guide) brings together search diagrams,
technical details, release notes and research. Edit the notes in
`console/src/Project.tsx`. To link the roadmap, set
`VITE_PUBLIC_LINEAR_URL` to a published Linear document URL before building
the console. Verify signed-out access first. GitHub Issues stays available for
suggestions. Only the public URL belongs in the frontend.

**Choosing a search**

Ask starts in **Auto**. Choose a search method to override it for the current tab.
Open **How this answer was made** to inspect completed steps, timings and fallbacks.
**Run again** uses the original question and keeps the last two responses in memory.
Only the selected method goes into session storage.

API clients can discover supported overrides in `GET /v1/strategies` under `ask_methods`.
Send `strategy` in the JSON body of `POST /v1/answer` or omit it for Auto.
The response includes `execution` with a request ID, route, steps and cited source numbers.
When `ask_stream` is true, send `Accept: application/x-ndjson` for step events followed
by a single `done` or `error` event. A stream may report a failure after HTTP 200.
Wait for `done` before treating the answer as complete.

Auto recognizes a sutta ID such as `MN 10` or `SN 46.51` and titles such as
“Satipaṭṭhāna Sutta” with or without accents. Explicit IDs take priority.
Use one text per question. Try “Summarise section 4.1 of MN 10” or “Explain step 4 of MN 118”.
Overviews sample the opening and main sections. Step numbers use numbered headings,
with a separate check for the sixteen paired breathing instructions in Sujato’s MN 118.
Use **Specific sutta** to inspect those passages directly in **Compare searches**.

Auto uses **Three-part search** for broad explanations and combined questions.
It runs three hybrid searches for practice, examples and concepts, alternates their
results, and removes duplicate passages. One answer cites the available evidence.
Focused topical questions still use hybrid. In **Compare searches** you choose the method explicitly.

**SuttaMap** is an optional strategy in Ask and Compare searches. A model matches the question to
curated practice needs. The map combines guidance, SuttaCentral titles and hybrid
passages and selects one passage per discourse. This uses the API’s model budget.
The bundled titles come from the SuttaCentral catalog captured for the SuttaMap experiment.
The default uses existing passage vectors. Leave `SUTTAMAP_ENABLED` unset for this mode. Set it to `false` to
hide SuttaMap, or `true` for the full indexed version on a prepared database.
Results identify the discourse by ID, translated title and Pāli name when available.

For an API-only process, run `poetry run uvicorn api.main:app --reload`. To serve
the standalone reader at `/workbench/`, build it first with `npm --prefix console ci`
and `npm --prefix console run build`.

**CLI**:

```bash
# Ingest one sutta from SuttaCentral (targets NEON_DIRECT_URL from .env)
poetry run python scripts/ingest_one.py sc:mn10/sujato

# Enumerate whole Nikāyas into data/suttacentral_catalog.jsonl
poetry run python scripts/build_catalog.py dn mn

# Batch-ingest suttas (skips already-ingested duplicates)
poetry run python scripts/ingest_batch.py sc:mn1/sujato sc:mn2/sujato

# Ingest a PDF or URL
poetry run python scripts/ingest.py "Books/sutra.pdf" --title "Diamond Sutra"
```

**Query** (Python API):

```python
from retrieval.query import RetrievalEngine, RetrievalStrategy

engine = RetrievalEngine()
results = engine.search("what is mindfulness?", strategy=RetrievalStrategy.HYBRID, k=5)
```

### Sutta Map retrieval

On a prepared PostgreSQL database the API lists `sutta_cards` in `GET /v1/strategies`.
It combines description vectors, keyword matches and hybrid passage search. Each result
contains an original passage and its sutta UID. The strategy uses no query rewriter or
classifier. It is separate from the curated SuttaMap strategy.

```sh
curl -X POST http://localhost:8000/v1/retrieve \
  -H 'Content-Type: application/json' \
  -d '{"strategy":"sutta_cards","question":"Why do I get sleepy when I meditate?","k":5}'
```

Use the same request with `"compare_with":"hybrid"` at `POST /v1/playground` to compare.
For a database with the manifest v2 corpus and passage vectors, run these steps from the
repository checkout once. The final step sends searchable card text to Voyage and may
incur charges. Skip the build for an already prepared database.

```sh
poetry run alembic upgrade head
poetry run python -m suttamap.build cards
poetry run python -m suttamap.describe prepare
poetry run python -m suttamap.build descriptions
poetry run python -m suttamap.build embed-descriptions
```

Restart the API after building. Missing or stale description vectors keep this strategy
out of the list. Set `SUTTAMAP_CARDS_ENABLED=false` to disable it explicitly. The older
`sutta_map` classifier experiment has a separate switch. The blurb control
`sutta_cards_v0` is reserved for evaluations. See the [retrieval results](reports/sutta_cards_2026-12-19.md)
and [rewrite comparison](reports/sutta_rewrites_2026-12-20.md) for limitations.

## Corpus

Pali Canon translations by Bhikkhu Sujato (Creative Commons), ingested from
SuttaCentral: Dīgha, Majjhima, Saṃyutta, and Aṅguttara Nikāyas. The pipeline
also accepts arbitrary PDFs and web pages for other contemplative literature.

## Documentation

| Doc | What it covers |
|-----|----------------|
| [Architecture](docs/ARCHITECTURE.md) | System design, module map, design decisions |
| [Docs index](docs/README.md) | Guides, design docs, engineering journal |
| [UI guide](docs/UI_GUIDE.md) | Workspace walkthrough |
| [Public deployment](deploy/README.md) | Oracle ARM API, Cloudflare Pages, usage limits and rollback |
| [Changelog](docs/CHANGELOG.md) | Release history |
| [Roadmap](docs/ROADMAP.md) | What's next |

## Development

```bash
poetry run pre-commit install     # one-time: lint/format hooks
poetry run pytest --cov           # 23 test modules
poetry run ruff check . && poetry run mypy .
poetry run python scripts/check_doc_links.py   # docs link integrity
```

CI runs lint, format, mypy, and the test suite on every push and PR to `main`.

## Roadmap

- **Phase 1 — done**: ingestion pipeline, semantic chunking, vector storage, Streamlit UI
- **Phase 2 — in progress**: retrieval-strategy evaluation, grounded query layer with citations
- **Phase 3 — planned**: journaling integration, practice guidance, path exploration

## License

Personal and educational use. Pali Canon translations by Bhikkhu Sujato,
available under Creative Commons.
