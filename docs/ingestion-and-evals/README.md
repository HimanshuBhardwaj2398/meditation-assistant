# Ingestion and evals

The v1 interface for this project: an HTTP API to ingest texts, retrieve and answer,
curate the eval set, and run and compare evals, with a console on top of it. It is built
in five phases, and each phase is a learning arc.

- **Status:** in progress. Started 2026-10-02.
- **Design canvas (private):** [API surface, eval loop, tools and console screens](https://claude.ai/artifact/GU5sxgY7SVD68Co9upVfrE)
- **Arcs so far:** [the corpus workbench](../learning/arcs/2026-11-17-corpus-workbench.md),
  added 2026-11-17 ahead of Phase 1 (a documents, chunks and genre-labels API with a React
  workbench on top), paused after its step 1. Phase 1,
  [the retrieval API](../learning/arcs/2026-10-02-retrieval-api.md), closed 2026-12-17
  after steps 1.1 to 1.3; step 1.4 moved to a later arc.

## Why

Everything works today, but only from inside Python:

- Ingesting means running `scripts/ingest_one.py` or `scripts/ingest_all.py`.
- An eval run means `python -m evals.run`, then reading a JSON file in `data/evals/results/`.
- Adding an eval row means hand-writing JSONL with chunk UUIDs looked up by hand.
- The Streamlit pages import the pipeline directly.

So every new client (a console, a notebook, a future app) would wire itself to internals.
And the one baseline that exists was scored against a corpus about a twentieth the size
of today's, with nothing in the result file that says so.

The fix is one small API that every client goes through, where the thing you evaluate is
exactly the thing you serve.

## What done looks like

A draft. Rewrite it in your own words before Phase 1 starts, because it defines "working".

1. `POST /v1/ingest` with a text that isn't in the corpus yet returns a job id, and
   `GET /v1/jobs/{id}` moves through parse, chunk, embed and persist to done.
2. `POST /v1/retrieve` with a question and `"strategy": "hybrid"` returns five ranked
   chunks, each with its sutta uid.
3. From the console, start a run of all four strategies on `retrieval-v1` and watch it
   finish. Each run is stamped with the 4,050-document corpus it searched.
4. Compare two runs: the deltas with a confidence interval, the rows that moved, and a
   verdict.
5. Take a question that lost, search for it, mark the chunks that should have ranked, and
   save it as a new row. It lands in the JSONL and in Langfuse.
6. Register a reranker, run it against hybrid, and get a verdict: promote or hold.

When it goes wrong:

- An unknown strategy gets an error that lists the valid ones.
- Ingesting a text that is already there says so, instead of silently skipping it.
- Comparing runs scored against different corpora is refused, with the reason.
- A worker killed mid-run leaves a job that is retried or marked failed, never stuck in
  "running".
- A row id that already exists is rejected, not duplicated.

## Design rules

These hold in every phase. The canvas has the full API surface.

1. **One strategy name everywhere.** `/retrieve`, `/answer` and `/evals/runs` take the same
   name from [`retrieval/registry.py`](../../retrieval/registry.py). A new technique is a
   new registry entry and nothing else.
2. **Slow work is a job.** Ingest takes about 19 s a document, mostly database round trips,
   and an eval sweep can take minutes. Both return `202` with a job id, and
   `GET /v1/jobs/{id}` reports progress.
3. **Every run is stamped** with the git sha, a hash of the dataset, the ground-truth
   manifest and the candidate pool (the documents and chunks retrieval searched). Compare
   refuses to name a winner across pools. These are two different things:
   [`data/evals/corpus_manifest_v1.json`](../../data/evals/corpus_manifest_v1.json) guards
   only the 20 documents that hold ground truth, and says nothing about how many documents
   retrieval searched. Today's result files record neither.
4. **JSONL in git is the source of truth.** The eval backend holds a synced copy, upserted
   by row id.
5. **The eval backend is a port.** Langfuse is the first adapter. Others plug in without
   touching the API.
6. **The console is just another client.** It speaks HTTP to the API and imports nothing
   from Python.

## How the work runs

Each phase is one learning arc, taken one step per sitting. Its notes live in
[`docs/learning/arcs/`](../learning/arcs/).

- Every step is a vertical slice: it ends with something new you can run by hand.
- **Core** steps: Claude writes the failing test and the plumbing, and you write the 10 to
  40 lines that carry the step's idea, marked `TODO(human)`.
- **Delegated** steps flip it: you write the brief, Claude builds it test-first, and you
  review the diff and name one thing you would change.
- Each step opens with one short reading and a design question about this codebase. It
  ends with a look-back: run it, try to break it, and explain it in your own words. The
  arc file records what you predicted and what happened instead.

## The phases

| Phase | What it builds | New for you | Steps |
|---|---|---|---|
| 1 | Retrieval API | FastAPI, HTTP interface design, dependency injection | 4 |
| 2 | Jobs, evals and ingestion API | A Postgres job queue, run provenance, the statistics behind a verdict | 6 |
| 3 | Eval console | React, TypeScript, server state, a client typed from the API's schema | 4 |
| 4 | A reranker through the loop | Two-stage retrieval with a cross-encoder | 3 |
| 5 | A second eval backend (optional) | Ports and adapters proven by contract tests, OpenTelemetry | 3 |

Each phase builds on the one before it. Phase 5 can come any time after Phase 2.

### Phase 1: the retrieval API

The synchronous endpoints, in a new FastAPI app. No jobs yet.

Status (2026-12-17): 1.1 to 1.3 done, in the app the corpus workbench started (`api/`).
1.4 is not built; it waits until the parked hybrid ranking fixes have gone through the eval.

| Step | What you can run when it's done | Idea | Kind |
|---|---|---|---|
| 1.1 | `POST /v1/retrieve` with a question returns real ranked chunks from hybrid, and `/docs` shows the schema | The shape of an interface, and blocking work inside a web server | Core: the request and response models, and the route |
| 1.2 | `GET /v1/strategies` lists the registry, and an unknown strategy gets an error naming the valid ones | An error contract a client can act on | Core: mapping bad input and `MeditationDBError` to one error shape |
| 1.3 | The API's tests pass with no database and no network | Dependency injection: the engine is built once at startup and handed to the routes, so a test can hand them a fake | Core: the dependency and the test override |
| 1.4 | `POST /v1/answer` returns an answer with citations and a trace link, and `POST /v1/agent/turn` returns an answer or a clarifying question | Putting existing services behind an API | Delegated |

Questions to settle along the way:

- `RetrievalEngine.search` blocks on the network. Should the route be `def` or
  `async def`, and what happens to other requests if you choose wrong?
- Is an unknown strategy a 400, a 404 or a 422?
- Where does the app's composition root call `set_default_database()`, the way the
  ingestion CLIs do?

Code, proposed: an `api/` package next to `retrieval/` and `evals/`.

### Phase 2: jobs, evals and ingestion

Long-running work moves onto a queue in the Postgres you already run. Eval runs, compare,
datasets and ingestion then come through the API.

| Step | What you can run when it's done | Idea | Kind |
|---|---|---|---|
| 2.1 | `POST /v1/evals/runs` returns `202` and a job id, a worker picks it up, and `GET /v1/jobs/{id}` goes from queued to running to done | A job queue in Postgres: workers claim jobs with `FOR UPDATE SKIP LOCKED` | Core: the claim and the state transitions |
| 2.2 | Kill the worker mid-run and start it again: the job is retried or marked failed, never stuck in "running" | Crash recovery: leases, retries, idempotent tasks | Core: the rule for when a lease has expired |
| 2.3 | `GET /v1/evals/runs` lists runs with their stamps, and the first real baseline on the 4,050-document corpus exists | Provenance: what makes two runs comparable | Core: computing the stamp |
| 2.4 | `GET /v1/evals/compare` returns deltas with intervals, the rows that moved and a verdict, and refuses runs from different pools | When is a difference real? A paired bootstrap, from [`evals/stats.py`](../../evals/stats.py) | Core: the verdict rule |
| 2.5 | `POST /v1/datasets/{name}/items` appends a validated row to the JSONL and upserts it to Langfuse, and a duplicate id is rejected | A write path with one source of truth | Core: the order of the writes, and what happens when the upsert fails after the append |
| 2.6 | `POST /v1/ingest` with SuttaCentral refs runs as a job with per-stage progress, and `GET /v1/documents?status=failed` shows what to retry | A second job type on the same queue | Delegated |

Questions to settle along the way:

- The test suite runs on in-memory SQLite, which has no `SKIP LOCKED`. How do you test the
  claim? [`docker/docker-compose.dev.yml`](../../docker/docker-compose.dev.yml) already runs
  pgvector Postgres on port 5433.
- Do run results live in a Postgres table, in JSON files under `data/evals/results/` as
  today, or both?
- Before the baseline in 2.3 means anything, does the ground-truth manifest still verify
  against the full corpus? `verify_manifest` in [`evals/corpus.py`](../../evals/corpus.py)
  will say. If those documents were re-chunked, the dataset's chunk UUIDs need
  regenerating first.
- The brief for 2.6 has known traps to state. Resume on `COMPLETED`, never on
  `check_duplicate`. `DocumentStatus` has no "persisting" state. Parallel workers must stay
  under Neon's connection ceiling.

Code, proposed: a `jobs/` package for the queue and the worker, and one Alembic migration
for the new tables.

### Phase 3: the eval console

The three screens from the canvas, as a React and TypeScript app that only speaks HTTP.

| Step | What you can run when it's done | Idea | Kind |
|---|---|---|---|
| 3.1 | `npm run dev` shows the Runs list, typed from the API's OpenAPI schema | The API schema as a contract: generate the client, don't hand-write it | Core: the Runs table |
| 3.2 | Start a run from the console and watch it finish | Server state and polling: when to poll, when to stop, what to show while waiting | Core: the polling and its states |
| 3.3 | Compare two runs: the verdict, deltas with intervals, segments, and the rows that moved | Showing uncertainty so people trust the verdict, and no more than it deserves | Core: the verdict panel |
| 3.4 | Add an entry: search, mark the relevant chunks, save, and see the API's validation errors | Briefing an agent from a design | Delegated: the canvas artboard is half the brief |

Questions to settle along the way:

- How does the console reach the API in development: through the dev server's proxy, or
  with CORS?
- Does the console replace any Streamlit page? The default is no. Ingestion, browsing and
  validation stay where they are.

Code, proposed: a `console/` folder at the repo root.

### Phase 4: a reranker through the loop

The first new technique to go from idea to verdict entirely through the interface. In the
July baseline, hybrid had the right chunk in its top 5 for 86% of questions, but an MRR of
only 0.557. It usually found the chunk but often didn't rank it first, and fixing the
ranking is what a cross-encoder reranker does.

| Step | What you can run when it's done | Idea | Kind |
|---|---|---|---|
| 4.1 | `POST /v1/retrieve` with `"strategy": "hybrid+rerank"` returns reranked chunks | Two-stage retrieval: a cheap first pass for recall, a cross-encoder for precision | Core: the adapter, which fetches N, reranks and cuts to k |
| 4.2 | Runs of `hybrid+rerank` at two depths of N, compared against hybrid in the console | The eval gate in practice | Delegated: you brief the sweep, then read the rows that moved |
| 4.3 | If it wins, `GET /v1/strategies` shows it as the default and `/answer` uses it. Promotion without a winning comparison on the current pool is refused | Enforcing the gate in code rather than by memory | Core: the promotion guard |

Questions to settle along the way:

- Voyage's reranker (the same API key, one network call per query) or a local
  cross-encoder (no key, but CPU time on every query)?
- How large should N be, and how will you know?

### Phase 5: a second eval backend (optional)

A port with one adapter is a guess, and a second adapter proves it. Phoenix is the
candidate: it is open source, runs locally, and teaches OpenTelemetry, which most tracing
tools speak. The March [framework research](../plans/2026-03-22-rag-query-layer-framework-research.md)
weighed it too, before the project settled on Langfuse.

| Step | What you can run when it's done | Idea | Kind |
|---|---|---|---|
| 5.1 | Everything works as before, but the evals code talks to an `EvalStore` port instead of [`observability/langfuse.py`](../../observability/langfuse.py) | What belongs in a port: sync items, record a run, link to it | Core: the protocol |
| 5.2 | One contract test suite, which the Langfuse adapter passes | Contract tests: a port's behaviour written once and run against every adapter | Core: the shared tests |
| 5.3 | `EVAL_BACKEND=phoenix` sends runs to a local Phoenix, and the console links there | OpenTelemetry basics | Delegated: the contract tests are most of the brief |

## Not in v1

- Auth, per-user collections, streaming answers and deployment.
- Answer-level evals such as faithfulness and citation accuracy. They need an LLM judge and
  their own dataset fields; Ragas or DeepEval fit once `/answer` is gated.
- Rebuilding the Streamlit pages that exist. They keep working as they are.
- A CLI over the API. It is worth adding once the API settles.

## Where things are

| What | Where |
|---|---|
| This plan | `docs/ingestion-and-evals/README.md` |
| Arc notes, one file per phase | [`docs/learning/arcs/`](../learning/arcs/) |
| The eval design this builds on | [Retrieval evaluation strategy](../plans/2026-07-13-retrieval-eval-strategy-design.md) |
| How the eval harness works today | [RETRIEVAL_EVALS.md](../RETRIEVAL_EVALS.md) |
| Design canvas (private) | [API surface, eval loop, tools and console screens](https://claude.ai/artifact/GU5sxgY7SVD68Co9upVfrE) |
