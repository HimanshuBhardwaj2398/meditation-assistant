# Arc: the retrieval API (Phase 1 of ingestion and evals)

Status: done (2026-12-17)
Started: 2026-10-02 (picked up again 2026-12-07)
Journal entry: [LEARNINGS_BLOG.md, entry 10](../LEARNINGS_BLOG.md#10-building-the-retrieval-api--where-a-check-lives-and-when-a-thing-gets-built) (opening paragraph left to the learner)
Next: none; the arc is closed. Candidates for the next arc are under Ideas. Left open: the learner's opening paragraph in the journal entry; ruff's import-order finding on `app.py`.

Status is one of: framing, in progress, writing up, done.

On 2026-12-07 the learner asked to build "the retrieval API, which will accept a method of
retrieval as well". This pauses the corpus workbench arc (`2026-11-17-corpus-workbench.md`)
after its step 1; its file keeps its place.

The whole plan, all five phases: [docs/ingestion-and-evals/README.md](../../ingestion-and-evals/README.md).
This arc is Phase 1: the synchronous endpoints in a new FastAPI app, no jobs yet.

## What the project has already decided

- `docs/ROADMAP.md` names FastAPI for the REST API. The retrieval eval design
  (`docs/plans/2026-07-13-retrieval-eval-strategy-design.md`) deferred the HTTP
  layer until the eval loop existed; it now does (`evals/run.py`, `evals/sync.py`).
- Design canvas, 2026-10-02 (https://claude.ai/artifact/GU5sxgY7SVD68Co9upVfrE):
  five resources (ingest, retrieve, answer, datasets, evals); every call that
  searches takes one `strategy` name from `retrieval/registry.py`; slow work
  returns 202 and a job id; every run is stamped with git sha, dataset version
  and corpus snapshot, and compare refuses to call a winner across snapshots.
- `evals/stats.py` already computes a paired bootstrap, so compare can report an
  interval rather than a bare delta.
- The only baseline run (2026-07-15) scored a 206-document corpus. The corpus is
  now 4,050 documents, so that baseline is stale.
- The eval backend stays Langfuse for now, behind a port; other tools are on the
  table.
- `DocumentStatus` has no "persisting" state, so ingest progress can't be read
  straight off the documents table.

What changed between October and 2026-12-07:

- **The FastAPI app already exists.** The corpus workbench arc built `api/`: an app factory
  (`create_app(database=...)` in `api/main.py`) whose `database` argument is the injection
  seam, a per-request session dependency (`api/deps.py`), response models
  (`api/schemas.py`) and `GET /v1/documents...`. The learner wrote the response models and
  the paging rule there. So this arc adds routes to that app rather than starting a new one,
  and "the shape of an interface" is partly learned already.
- **The retrieval engine is not injected yet.** Only the database is. `RetrievalEngine`
  builds its Voyage client and vector store lazily on first use.
- **The method names are fixed.** `RetrievalStrategy` (`retrieval/query.py`) has four:
  `similarity`, `mmr`, `threshold`, `hybrid` (the default). `default_retrievers()`
  (`retrieval/registry.py`) keys them by those same strings. Plan design rule 1: every
  endpoint takes one name from the registry.
- **The plan's draft already names one failure:** an unknown strategy gets an error that
  lists the valid ones (plan README, "When it goes wrong").
- **"Score" means a different thing per method** (`SearchResult`, backlog #20 note):
  similarity returns a cosine distance (lower is better), hybrid a fused rank score (higher
  is better), MMR and threshold return none. A client comparing methods side by side would
  be misled by one `score` field.
- **`search()` takes more than a method:** `k` (how many), `score_threshold` (threshold
  only) and `fetch_k` (MMR's candidate pool). It is synchronous and calls the network.
- **Branch.** The `api/` commits sit on `feature/teacher-qa-evals` (and
  `feature/corpus-workbench`), not on `main` yet.

## Demo script

Written before any design. This is what "working" means for the arc.

The learner wrote the first two lines on 2026-12-08 ("me testing in /docs, send question +
strategy + k"). The last two are Claude's draft, awaiting the learner's OK or rewrite.

- Who uses this, and to do what: the learner, testing retrieval by hand in `/docs`.
- How they use it: start the API (`poetry run uvicorn api.main:app --reload`), open
  `/docs`, and send `POST /v1/retrieve` with a question, a strategy and `k`, for example
  "how do I deal with restlessness while meditating", `mmr`, 3.
- What they see when it works *(draft)*: `k` chunks, best first. Each shows its rank, its
  sutta (uid and title), the chunk text, and its score, plus which strategy ran.
- One way it fails *(draft)*: a misspelled strategy (`hybird`) gets an error that lists the
  four valid names, and `k: 0` gets an error that states the allowed range.

## Concepts

Two to four. One resource each.

| Concept | Lens | Where it already shows up in this repo | Resource | Read it to answer |
|---|---|---|---|---|
| Choosing a method by name | software | `default_retrievers()` in `retrieval/registry.py` maps each name to a retriever; `strategy_map` inside `RetrievalEngine.search`; the eval harness runs all four by name | [Refactoring Guru: Strategy](https://refactoring.guru/design-patterns/strategy), the Intent, Problem and Solution sections | In this API, what picks the strategy, and where would a fifth one (a reranker) be added so the API itself never changes? |
| An error contract a client can act on | usability | The 404 and 422 answers in `api/routes/documents.py`; the `MeditationDBError` hierarchy in `core/exceptions.py` | [Stripe API: Errors](https://docs.stripe.com/api/errors) | What does a client need in an error body to fix its own request, without reading your logs? |
| Who builds the engine, and when | software | `create_app(database=...)` in `api/main.py`; `get_session` in `api/deps.py`; `set_default_database()` in the ingestion CLIs | [FastAPI: Lifespan Events](https://fastapi.tiangolo.com/advanced/events/) | What runs once when the app starts, and how does a route reach what it built? |

## Steps

Each step ends with something new that can be run by hand.

| # | What you can run when it is done | Concept | Kind | Status |
|---|---|---|---|---|
| 1 | In `/docs`, `POST /v1/retrieve` with a question, `"strategy": "mmr"` and `"k": 3` returns three real chunks from Neon, best first, each with its sutta, text and score. Crude: every search builds a fresh engine | Choosing a method by name | core: the request and response models, and the route that turns the name into a retriever | done (look-back owed) |
| 2 | `GET /v1/strategies` lists the four methods and what each one's score means. `"strategy": "hybird"` or `"k": 0` gets an error that names the valid choices | An error contract a client can act on | core: where the name and `k` are checked, and the shape of the error | done |
| 3 | The engine is built once, when the app starts. The second search in `/docs` is visibly faster than the first, and the tests hand the route a fake through the same seam | Who builds the engine, and when | core: the startup hook and the dependency that reads from it | done |
| 4 | `POST /v1/answer` takes the same strategy name and returns an answer with citations (`POST /v1/agent/turn` too, if the brief includes it) | Briefing an agent | delegated | moved to a later arc |

- Kind: `core` means the learner writes the lines that carry the concept.
  `delegated` means the learner writes the brief and reviews the diff.
- Status: `todo`, `in progress`, `done`, or `given` (Claude wrote the core; the
  learner still owes an explanation of it).
- Claude's plumbing: the failing test for each step; a fake retriever so the API tests need
  no Voyage key and no Neon; the crude per-request engine in step 1; wiring the new router
  into `create_app`.
- Why step 3 is a real slice: `RetrievalEngine` connects lazily, and the first search opens
  a new connection pool to Neon and checks the vector tables. Building a fresh engine on
  every request pays that again each time.
- To settle in step 1: should the route be `def` or `async def`? The header comment of
  `api/routes/documents.py` gives the reason for the workbench routes. Check that it holds
  for `search()`, which calls Voyage and Neon.
- To settle in step 2: the strategy enum would give FastAPI's own 422 for free, but Phase 4
  adds `hybrid+rerank` as a registry entry, not an enum value (plan design rule 1).

## Notes

One block per step, filled in as the step happens. The learner's words, not
Claude's. No solution code.

### Step 1: choosing a method by name

- Steps table approved 2026-12-08 ("ok, start step 1"). The two drafted demo-script lines
  were neither kept nor rewritten explicitly; treat them as accepted unless the learner
  changes them.
- Opened 2026-12-11. Recall question (the workbench arc's owed look-back: page 3 and
  page 4), reading (Refactoring Guru: Strategy) and design question given.
- Prediction (verbatim): "I think it will be c as default_retrievals give us a list of dict ,
  but I dont get the point of turning it into a dict , can't we have two classes as given in
  design guru one context and strategy methods for retrievals ?"
- The recall question (workbench pages 3 and 4) went unanswered; it is still owed.
- Asked along the way: why a dict instead of Guru's Context and Strategy classes. Answer
  given: the Guru pieces already exist under other names. `Retriever` (`retrieval/base.py`)
  is the strategy interface, the four `EngineRetriever` objects are the concrete strategies
  (one class set up four ways, because all four live inside `RetrievalEngine`), and the
  route is the context. The dict is the piece Guru leaves to client code that can say
  `ConcreteStrategyA()`: an HTTP client can only send the word "mmr", so something must turn
  a word into an object. A separate Context class would only hold a retriever and call it,
  which the route already does; it earns its place once it does work around every strategy,
  such as timing or logging each search.
- Asked along the way: "whats the difference between RetrievalEngine and stratergy and wgy
  are these two needed". Answer given: `RetrievalStrategy` is only four names.
  `RetrievalEngine` holds the costly shared parts (the Voyage client, the Neon connection, the
  tracer, the title lookup) and the four search recipes. Each `EngineRetriever` is that one
  engine locked to one recipe, in the `Retriever` shape. All four share one engine, and so
  one connection. The extra layer pays off when a retriever that does not live inside the
  engine arrives: Phase 4's reranker wraps hybrid and joins the same dict, without touching
  the engine's enum. Conceded: today there are two layers that both pick by name
  (`strategy_map` and the registry), and that is duplication until such a retriever exists.
  Suggested check: `r["mmr"]._engine is r["hybrid"]._engine`.
- Scaffold (Claude), 2026-12-11, on branch `feature/retrieval-api` (from `f1e7c54`, so the
  teacher Q&A design docs stay on their own branch): `create_app(retrievers=...)` seam,
  `get_retrievers` and `RetrieversDep` in `api/deps.py` (crude: a fresh engine per request),
  the router wired into the app, `TODO(human)` in `api/routes/retrieve.py` and at the end
  of `api/schemas.py`. `tests/api/test_retrieve.py` uses fake retrievers that record their
  calls. 4 new tests fail at the TODOs; the 10 workbench tests pass. A throwaway fill passed
  all 14 and was removed.
- Asked along the way (2026-12-11): "lets see if this is the best code for retrieval or we
  should improve it ?" Claude reviewed `retrieval/query.py` and probed Neon read-only:
  - **Bug, fixed (Claude, plumbing):** the engine built `VoyageAIEmbeddings` without a key,
    so it worked only where `load_dotenv()` had run (Streamlit's `app.py`). The API never
    runs it, so a real `POST /v1/retrieve` would have been a 500. The engine now passes
    `EmbeddingSettings().voyage_api_key`, as ingestion's embedder does. Test:
    `test_retrieval_engine_reads_voyage_key_via_settings`. The `SearchResult` docstring,
    which said every score was "higher = more relevant", was corrected too.
  - **Two ranking problems, measured, left alone** (see Ideas): they change which chunks
    win, so by the project's rule they go through the eval first.
  - **Smaller things:** each method's `score` means something different (step 2's
    `/v1/strategies` explains it); the vector side keeps its own Neon pool apart from the
    app's database (step 3); `langchain_community`'s `PGVector` is marked pending
    deprecation in favour of `langchain_postgres`; the title lookup is one more Neon round
    trip per search.
- Decision (learner, 2026-12-11): "yes, park them and continue step 1". Both ranking
  problems wait for the eval; nothing in this arc changes how chunks are ranked.
- Core written by the learner, 2026-12-11. Their choices: (c), a lookup in the registry
  dict, as predicted; a plain `def` route; `uid` taken from the result's metadata; `score`
  allowed to be null; `strategy` echoed from the request; `k` defaults to 5 and must be
  above 0; the question must not be empty. They also went past step 1: an unknown strategy
  gets a 422 that lists the valid names, taken from the dict, not the enum, so a registry
  entry added later shows up in it unchanged. All 14 API tests pass; ruff clean; no mypy
  errors in the new code.
- Real run through the app (Claude, TestClient against Neon): 200 with three real chunks
  (AN 6.116 "Restlessness" first), score null for MMR, in **26.5 s**. That number is step 3's
  "before".
- Review: right: the route never knows which method it got; `def` for blocking calls; the
  `from_result` mirror of `from_row`. Two improvements asked for: (1) each chunk should carry
  `chunk_uuid` and `document_id`, the ids a client needs next (the reader's
  `GET /v1/documents/{id}`, and Phase 2's eval, which scores against chunk UUIDs); (2)
  `/docs` prefills `"strategy": "string"`, so "Try it out" fails on the first click; give
  the request model descriptions and a valid example
  ([Declare Request Example Data](https://fastapi.tiangolo.com/tutorial/schema-extra-example/)).
- 2026-12-15, change (1) done: the learner added both ids. Their first try typed them `str`
  and `int`, and the editor's type checker flagged it ("found `str | None`"). Asked what it
  meant, they answered "is it because these fields are optional": right. Weighing null
  against required-with-a-clear-error, they chose **null for both**; their reason is still
  owed. Along the way they asked why the code uses dataclasses inside and Pydantic in the
  API; answered with the rule "check at the edges, trust inside", shown by `rank="three"`
  passing a dataclass and `k="three"` failing a `BaseModel`, and `from_result` as the
  translation between the internal and the public shape.
- Claude added tests for both changes: the ids on each chunk, a missing `document_id` comes
  back null (pins the learner's choice), and "Try it out"'s prefilled body must get a 200,
  with a description on every request field. 16 pass; the `/docs` one fails as it should,
  on `Unknown strategy 'string'`.
- A stray `from banks.filters import document` appeared at the top of `api/schemas.py`
  (likely an editor auto-import) and breaks every import of the API; asked the learner what
  they make of it. Unsaved editor buffers also cost two rounds; Auto Save suggested.
- For step 2 (not raised with the learner yet): the endpoint now answers 422 in two shapes.
  The unknown-strategy 422 has `detail` as a string; FastAPI's own 422 (for `k: 0`) has
  `detail` as a list of objects. That is step 2's error-contract question.
- Planned for the look-back's "try to break it": ask "what is the simile of the saw" with
  `hybrid` at `k: 3`, then at `k: 10`, and compare.
- 2026-12-15: the stray `banks.filters` import is gone. Change (2) is **given**: the learner
  asked "help me make changes so that this test works out", and Claude added `examples` to
  `question` and `strategy` (not a default, which would change behaviour) and listed the four
  names in the `strategy` description. Explained then: `/docs` prefills each field from its
  example, else its default, else the word "string".
- Committed and pushed at the learner's request: `78e8ad2` (step 1) and `b592419` (ruff
  format), PR #20, CI green. The learner then chose to start step 2 before the look-back, so
  the look-back is owed.

### Step 2: an error contract a client can act on

- Opened 2026-12-15. Recall question: why a missing `document_id` comes back null (also the
  reason owed from step 1). Reading: Stripe API Errors. Design question: the two 422 bodies
  the API gives today (strategy `"hybird"`: `detail` is a string; `k: 0`: `detail` is
  FastAPI's list of objects); what one shape should both have, and where should the strategy
  check live to produce it?
- Prediction (verbatim, 2026-12-16): "(b), validator in RetrieveRequest using the registry
  names". The shape was not named; (b) implies FastAPI's own (a list of `{type, loc, msg}`).
  The recall question went unanswered; asked again.
- Scaffold (Claude), 2026-12-16: `GET /v1/strategies` (`api/routes/strategies.py`), listing
  each name in the retriever dict with its `score_meaning` (null for a retriever that gives
  none, read with `getattr`, so the `Retriever` protocol and its seven test fakes stay
  unchanged); `SCORE_MEANINGS` and `EngineRetriever.score_meaning` in `retrieval/registry.py`;
  `StrategyOut`/`StrategyList`; `TODO(human)` under `RetrieveRequest` in `api/schemas.py`.
  New tests: a misspelled strategy and `k: 0` both get FastAPI's error shape, the strategy
  error naming the valid names; `hybrid+rerank` injected into the dict is accepted and named
  (Phase 4's rule); the strategies list; every real strategy explains its score. 2 fail at the
  TODO, 20 pass. A throwaway fill passed all 22 and was removed.
- Not yet raised with the learner: where the validator can get the names from, given that the
  names live in the app's retriever dict (tests inject their own). The
  `hybrid+rerank` test is where that question will surface.
- 2026-12-16, asked along the way: "help me understand this topic and relevant code from good
  sources so that I can learn reasoning and designing these things from implementation point
  of view". Answered with a study note,
  [notes/2026-12-16-errors-validation-and-registries.md](../notes/2026-12-16-errors-validation-and-registries.md):
  the request's journey, error bodies for programs and people, shape checks against fact
  checks (sign-up email example), one place for each fact, a design checklist, and five
  sources. The note teaches the principle; applying it to the `TODO(human)` is left as a
  question to the learner.
- 2026-12-16, guided reading tour given (follow one value: test dict -> `create_app` ->
  `app.state` -> `get_retrievers` -> `RetrieversDep` -> route; then `RetrieveRequest`, then the
  enum loop in `default_retrievers`), ending in a fill-in-the-blanks question. Learner's answer
  (verbatim): "hybird is not a strategy that this app runs because its not a part of
  RetrievalStrategy type , and this should be a shape check because this knowledge comes
  directly from type , to answer it we need RetrievalStrategy in retrieval/query , it becomes
  available at dependencies which should kick in while making the app and then refering
  stratgey element". Right: the list arrives at the dependency step. Gap: they take the enum
  as the source of the names, not the app's dict, and "shape check" conflicts with "available
  at dependencies". Pointed at the `hybrid+rerank` test with a question and an experiment; not
  corrected.
- Learner, after the questions (2026-12-16, verbatim): "so it's a fact check, the names come
  from the dict". Prediction (b) revised by their own reasoning, before running code. Next:
  they choose where the check lives and how its error gets FastAPI's shape.
- Decision (learner, 2026-12-16): "in the route, raise RequestValidationError". They write it.
- Core written by the learner, 2026-12-16: `.get` on the dict, then `RequestValidationError`
  with `loc` `["body", "strategy"]`, `type` `"value_error"`, a `msg` listing the dict's keys.
  All API tests pass (44 now; the folder gained tests from the other work on the branch).
- Asked along the way: "why didn't we check strategy specifically in request but return this
  error when retriever is none". Answered: `.get` checks and fetches in one go, so the check
  and the use cannot drift apart (the `.lower()` example); `in` then `[]` behaves the same;
  `None` works as "missing" only because no value is ever `None`.
- Review: right: reads the app's dict, one error shape, exact `loc`. Two changes asked for:
  (1) a stray `from urllib.request import Request` (editor auto-import again) plus ruff's
  import-order and whitespace findings, which CI would reject; remove the schemas
  `TODO(human)`; (2) `type: "value_error"` is Pydantic's catch-all, so a client cannot tell
  this error apart; name it.
- Review changes done 2026-12-16: stray import gone, ruff clean, `type` is now
  `unknown_strategy`. Asked "what does type be here"; shown Pydantic's own words
  (`literal_error`, `enum`, `greater_than`, `string_too_short`) and offered a specific label
  (Stripe's style) or a Pydantic word. They chose the specific label. One more unsaved buffer
  on the way. 44 API tests pass.
- Look-back opened: `/docs` tries (`GET /v1/strategies`, `"hybird"`, `k: 0`), and the break
  attempt is both mistakes in one request. Awaiting what they saw and their own-words
  explanation.
- Look-back, what the learner saw (verbatim): "only the k error came back, the strategy error
  never showed. Because k error is part of shape check it only threw k error and not stratgey
  type one, also the valid strategies are shown as a list which user might not be familiar
  with". Right. Sharpened: the model fails at step 2 of the journey, so FastAPI answers before
  the route (step 4) runs; a client with two mistakes needs two round trips. Awkward as a
  user: the `msg` shows a Python list (`['hybrid', 'mmr', ...]`), in dict order. Suggested:
  a plain sentence in `msg` for people, and optionally the names as real data in `ctx` for
  programs (as Pydantic does with `{"gt": 0}`). Own-words explanation still owed.
- 2026-12-16: `msg` now reads `Valid names: hybrid, mmr, similarity, threshold` (sorted and
  joined; a first try with `list(sorted(...))` still printed a Python list). Tests and ruff
  green. Only the own-words explanation is left before step 2 is marked done.
- Explanation (learner, verbatim, 2026-12-16): "code checks the input parameters in request and
  the strategy dict becomes available in route step that why it is checked there and not
  directly in shape check which is checked before routing and for everything which is wrong
  and not a part of shape , would be inside handler , we threw reuest validation error because
  its an error from client request as strategy is mispelled or wrongly picked, I guess, we
  could have made the strategies a type in request shape but then it would make adding new
  strategy harder later". Right: where the check lives, and the enum alternative with its cost.
  Corrected: `HTTPException(422)` is a client error too; the reason for
  `RequestValidationError` is the body's shape (one list shape for every 422). Refined: fact
  checks go where their knowledge is, which is not always the route.
- Step 2 done, 2026-12-16.
- Meanwhile, uncommitted work that is not this arc's appeared on the branch (`app.py` now calls
  `register_corpus_routes` from `api/main.py`, `workspace_ui.py`, `views/reader.py`). Keep it
  out of step 2's commit.

### Step 3: who builds the engine, and when

- Opened 2026-12-17. Recall question (step 2): if Phase 4 adds `hybrid+rerank` to the
  retriever dict, what changes in `api/routes/retrieve.py` for its error message? Reading:
  FastAPI Lifespan Events. Design question: where the engine gets built once (import time,
  a lifespan in `create_app`, or a cache inside `get_retrievers`), and how the route reaches
  it. Wrinkle raised: `app.py` already gives its FastAPI app Streamlit's lifespan
  (`tools.lifespan()`) and only calls `register_corpus_routes`, so a lifespan written in
  `create_app` would not run there.
- Before number: step 1's real run took 26.5 s for one MMR search.
- Recall answer (verbatim): "nothing changes, it reads names from the dict..." Right.
- Prediction (verbatim): "I think its b because retrievers should be available from the get go
  uptill the app shuts down". The `app.py` wrinkle was not addressed; left for the code to show.
- Scaffold (Claude), 2026-12-17: `lifespan` stub passed to `FastAPI(...)` in `create_app`,
  `default_retrievers` imported into `api/main.py` (with a temporary noqa), `TODO(human)` in
  the lifespan and in `get_retrievers`. `tests/api/test_engine_lifespan.py` patches
  `api.main.default_retrievers` with a counter: building the app builds nothing; startup
  builds once and two requests reuse it; injected fakes are kept. 1 fails at the TODO, 46
  pass. A throwaway fill passed all 47 and was removed.
- Core written by the learner, 2026-12-17: the lifespan builds `default_retrievers()` into
  `app.state.retrievers` only when nothing was injected; `get_retrievers` reads
  `app.state` and raises `RuntimeError` if it is empty (fail loudly, not rebuild). Nothing
  after `yield`. 47 API tests pass; ruff clean.
- Review: right: `app.state` (per app, so two apps in one test process don't share), fakes
  kept, the per-request fallback gone, noqa removed. Change asked for: `app.py` builds its
  app with Streamlit's lifespan and only calls `register_corpus_routes`, so startup never
  builds the retrievers there and `POST /v1/retrieve` is a 500 (reproduced with a stand-in
  lifespan). Their loud failure caught it, as it should. Their prediction (b) is right for
  `create_app`; the gap is the second entry point. Fix left to the learner.
- 2026-12-17, `app.py` fixed: a lifespan of its own that enters `api.main.lifespan` and
  Streamlit's `tools.lifespan()` together in one `async with`, yielding Streamlit's state.
  Checked: 47 API tests pass, and entering `app.py`'s app builds the retrievers once. Left:
  ruff's import-order finding on `app.py` (I001), which CI would reject; `ruff check --fix`
  sorts it.
- 2026-12-17, the learner asked to wrap up the arc. Look-back opened with it.
- Explanation (learner, verbatim, 2026-12-17): "Lifespan allows us to define things which will
  be started at app startup. get_retrievers is a step in routing and it gets retrievers
  defined elsewhere and it loads them from dictionary so that adding a new method is
  convinient we want convinienece for fututre devel;opment here". Right about startup; added:
  it runs once, and the code after `yield` runs at shutdown. The `get_retrievers` part
  answers step 2's question (why a dict), not step 3's (why raise instead of build).
  Explained: a fallback that builds would hide a forgotten lifespan as silent 26 s searches,
  which is how the `app.py` gap would have gone unnoticed. Asked for help with "the other
  way" and with lifespan step by step; answered with a study note,
  [notes/2026-12-17-lifespan-and-app-startup.md](../notes/2026-12-17-lifespan-and-app-startup.md)
  (the journey from `uvicorn` to Ctrl+C, the lazy engine, two entry points, options a/b/c
  with "who pays, when, and who sees it fail").
- Found while writing the note: the engine is lazy, so startup builds objects but does not
  connect. The first search is still slow, the second fast, and a wrong `DB_URL` fails at
  the first search, not at startup. Warming up in the lifespan is an idea, not done.
- Look-back (learner, verbatim, 2026-12-17): "First time takes a bit of time as it builds the
  ngine and then it is faster". No times given. Corrected: the engine is built at startup; the
  first search is slow because it opens the Neon connection (the engine is lazy).
- Why `app.py` needs its own lifespan (learner, verbatim): "so that all the time takign and
  shared resources can be convieniently placed at startup time and cleaning code after yield
  also helps to keep logic simple and at one place". That is why lifespans exist in general.
  Corrected: `app.py` makes a second `FastAPI` object, an app runs only the lifespan it was
  given, and `app.py`'s was Streamlit's alone, so the corpus startup never ran there.
- Step 3 done, 2026-12-17.
- Opening paragraph for the journal: the learner chose to leave it for now.
- 2026-12-17: the learner closed the arc at step 3 ("yes, close it and write the journal
  entry"). Step 4 moved to Ideas. Journal entry 10 written from these notes.

## Ideas

Things that using the app made the learner want. Candidates for the next arc.

- **`POST /v1/answer`** (step 4, moved here 2026-12-17). Same strategy name, an answer with
  citations from `GroundedAnswerService`. Still a delegated step: the learner briefs, Claude
  builds, the learner reviews the diff. Best after the two ranking fixes below pass the eval.
- **Warm up the engine at startup** (found 2026-12-17). The lifespan could open the vector
  store before `yield`, so a wrong `DB_URL` stops the server at once instead of failing the
  first search. Costs a slower startup that needs the network.

- **Hybrid's candidate pool is tied to `k`** (found 2026-12-11). Each side fetches only `k`
  chunks before fusion, so which chunks win depends on how many you ask for. Measured on
  Neon: for "what is the simile of the saw", MN 21 (the Simile of the Saw) is first at
  `k=10` and missing from the top 3 at `k=3`. All three keyword-heavy questions tried gave a
  different top 3. The usual shape is to fetch a larger pool from each side (`fetch_k`
  already exists and hybrid ignores it), fuse, then keep `k`. It changes rankings, so it
  is an eval-ladder candidate: hybrid-with-pool against hybrid, on Recall@5 and MRR.
- **The keyword half needs every word** (found 2026-12-11). `plainto_tsquery` joins the
  words with AND. "how do I deal with restlessness while meditating" matched 0 chunks with
  every word and 1,031 with any word, so for conversational questions hybrid quietly becomes
  meaning-search alone. Also eval-gated.
