# Arc: the public query API

Status: done
Started: 2026-12-17
Journal entry: [11. Going public for $0](../LEARNINGS_BLOG.md) (2026-12-18; the opening paragraph is a placeholder the learner chose to fill later)
Learning log page: https://claude.ai/artifact/AYZ9Fshmt67GEaWjb51YuA (slug 4d4a1cfd-32cc-4d46-b1c0-3fcf1920bcad; source docs/learning/2026-12-17-public-api-log.html)
Next: none; the arc is done (2026-12-18). Candidates for the next arc are under Ideas. Site
https://meditation-assistant.pages.dev, reader https://meditation-reader.himanshubhardwaj2398.workers.dev,
API https://meditation-api-e2m6.onrender.com.

Status is one of: framing, in progress, writing up, done.

**How this arc runs (learner's choice, 2026-12-17):** Claude writes all the code, test-first,
one step per sitting, explaining it as to a junior engineer. The learner still predicts
before each step and explains it back after, so every step is `given` and opens the next
sitting with the learner's explanation. A published HTML learning log records each step:
what was built, how to think about it, the decision and its alternatives, and what to read.

## What the project has already decided

- Design: `docs/plans/2026-12-17-public-deployment-design.md` (approved 2026-12-17). This
  arc is its build-order step 1: `/v1/answer`, `/v1/stats`, `/healthz`, the Voyage gate
  (cache, token bucket, full-text fallback with `degraded`), per-IP limits, a daily LLM cap,
  chat-history caps, CORS, and optional Poetry groups so the API image has no PyTorch or
  Streamlit.
- The retrieval API arc (`2026-10-02-retrieval-api.md`) parked `/v1/answer` in its Ideas,
  "best after the two ranking fixes pass the eval". The design brings it forward without
  those fixes, so public answers use today's hybrid ranking (pool tied to `k`, full-text
  needs every word). Accepted for now; the fixes stay eval-gated.
- Every strategy, the playground and the agent share one `RetrievalEngine`
  (`retrieval/registry.py`); Voyage is called only in its `embeddings` property
  (`retrieval/query.py`). One gate there covers the whole app.
- Errors use one shape (commit `c09dbc1`). Retrievers are built once at startup (`98d4147`).
- Step 0, done 2026-12-17: the card-less Voyage account answered 25 query embeddings in
  under a minute (about 300 ms each). The documented 3-a-minute limit does not apply to it.
  The bucket's rate becomes a setting.

## Demo script

Draft from the design doc; the learner approved the steps 2026-12-17.

- Who uses this, and to do what: a visitor to the public site asks a question about the
  suttas and gets an answer they can check against the sources. The admin watches that it
  stays free.
- How they use it: `POST /v1/answer {"question": "What is the simile of the saw?"}` from
  `/docs` or curl; the same question again; a follow-up in chat.
- What they see when it works: an answer citing MN 21 with the passages it used and
  `"degraded": false`. The repeat is faster, because the query embedding is cached.
- One way it fails, and what they see then: Voyage is busy, so the answer is built from
  keyword matches and says `"degraded": true`; or the visitor sends too many requests and
  gets `429` with "try again in N seconds".

## Concepts

| Concept | Lens | Where it already shows up in this repo | Resource | Read it to answer |
|---|---|---|---|---|
| A thin vertical slice with a response a client can rely on | software | `/v1/retrieve` (`api/routes/retrieve.py`) | Eugene Yan, Patterns for Building LLM-based Systems (RAG and defensive UX) | What must an answer carry so a reader can trust or doubt it? |
| Caching and graceful degradation | software / usability | hybrid already fuses two searches (`retrieval/query.py`) | Eugene Yan (caching, step 2); Gabrielson, "Avoiding fallback in distributed systems", https://builder.aws.com/content/3EuS9Sakq7L3VLQIF3qzfMfke1Y/avoiding-fallback-in-distributed-systems (step 3) | When is a worse answer better than no answer, and how does the user know? |
| Rate limiting a shared resource | software | `TokenBucket` (step 3) | Paul Tarjan, "Scaling your API with rate limiters" (Stripe, 2017), https://stripe.com/blog/rate-limiters | Which algorithm, and who pays when a client misbehaves? |
| Trust boundaries in a browser app | usability / software | `ChatRequest` limits (`api/routes/chat.py`) | MDN, "Cross-Origin Resource Sharing (CORS)", https://developer.mozilla.org/en-US/docs/Web/HTTP/Guides/CORS | What may the client be trusted with, and what does CORS protect? |

## Steps

| # | What you can run when it is done | Concept | Kind | Status |
|---|---|---|---|---|
| 0 | A probe that measures Voyage's real limit for this account | test the riskiest assumption first | given | done |
| 1 | `POST /v1/answer` returns a grounded answer with citations | vertical slice | given | given |
| 2 | Ask the same question twice; the second embedding comes from the Neon cache | caching | given | done |
| 3 | Drain the token bucket; hybrid answers with keyword results and `degraded: true` | graceful degradation | given | done |
| 4 | Hammer the API; get `429` with `Retry-After`; hit the daily cap and get `503` | rate limiting | given | done |
| 5 | Oversized chat history gets `422`; a browser on another origin is allowed or refused by CORS; `/healthz` and `/v1/stats` answer | trust boundaries | given | done |
| 6 | The API runs in a Docker container with no PyTorch or Streamlit installed | dependency boundaries | given | done |
| 7 | The API answers publicly from Render (Oracle had no capacity); searches timed; client IP correct behind proxies | infrastructure as code, trust boundaries | given | done |
| 8 | The React site on Cloudflare Pages calls the API; a cold visit shows a banner that says how long the wait is | visibility of system status | given | done |

## Notes

### Step 0: measure Voyage's limit

- Predicted (design doc, from Voyage's docs): about 3 requests a minute without a card,
  possibly no access to `voyage-3.5` at all.
- Turned out: 25 calls in under a minute, all fine, about 300 ms each when warm.
- Why it matters: the bucket would have throttled the app to a tenth of what the account
  allows. The rate is now a setting.

### Step 1: `POST /v1/answer`

- Predicted (verbatim): "200 saying the texts don't cover it" (for a question about baking
  bread, when search returns nothing about bread).
- Turned out: right, by two different routes. When search returns nothing, the route
  answers a fixed `NOT_COVERED` message itself, without calling the model (the service would
  have raised `ValueError`, a 500). When search returns passages that aren't about bread
  (hybrid nearly always returns something), only the model can judge relevance; the
  service's system prompt tells it to say the evidence is insufficient. The real sourdough
  run took the second route: search found passages and went to the model.
- Built: `api/routes/answer.py` (thin route, hybrid fixed), `AnswerRequest` / `CitationOut` /
  `AnswerOut` in `api/schemas.py`, `answer_service` seam in `create_app` built in the
  lifespan, `get_answer_service` in `api/deps.py`, 9 tests in `tests/api/test_answer.py`.
  Contract choices: `number` (int), not the service's `"[1]"` label; no `trace` or prompts in
  the response; a model failure becomes `503` with provider details kept in the log.
- Real run, 2026-12-17, first try: both questions returned the designed `503`; the log said
  Groq `401 Invalid API Key`. Claude first blamed the key, and the learner replaced it. Wrong
  diagnosis: under `uvicorn api.main:app` nothing copies `.env` into `os.environ` (only the
  Streamlit `app.py` calls `load_dotenv()`), and litellm's own `load_dotenv()` searches from
  its install folder, so no key was sent at all, which Groq reports as "invalid".
- Fix: `LLMSettings` reads `GROQ_API_KEY` / `OPENAI_API_KEY` as `SecretStr`, and `LLMClient`
  passes each provider's key on each call (`_api_key_for`, beside `_api_base_for`). Chosen
  over `load_dotenv()` in `api/main.py`, which would copy every `.env` value into the test
  process, the same leak behind the known-red router tests. Test first:
  `test_provider_keys_come_from_settings_and_go_per_call`. This also fixes `/v1/chat`
  under uvicorn.
- Real run after the fix: works end to end. "What is the simile of the saw?" at `k=5` did
  not retrieve MN 21; the model said it lacked evidence instead of inventing an answer. At
  `k=10` MN 21 was rank 1 and cited `[1]`, yet the model still declined, while quoting
  "a two-handed saw being used to sever limbs". Sourdough: passages found (MN 60, SN 47.8
  "Cooks"), the model said the texts don't cover it, which is the prediction, by the model
  route.
- Look-back (2026-12-17): the learner ran it, said "it works", asked to commit and move on.
  The explanation in their own words is owed; step 2 opens with it.
- Committed on `feature/public-query-api` (from `main`): `f915729` key fix, `a4ee3bb` route.
- In my words:
- Another way it could have been built:
- As a user:
- Ideas:

### Step 2: the query embedding cache

- Context found: `PGVector(embedding_function=self.embeddings)` calls `embed_query()` on
  whatever it is given (`retrieval/query.py`), so a wrapper with the same methods can sit
  between it and Voyage. Voyage embeds by `input_type` (query vs document).
- Predicted (verbatim): "the key should include model name and input type, plus question text".
- Turned out: right on what changes a vector. Two decisions the prediction didn't cover: the
  text is tidied (whitespace only, case kept) *before* embedding, so the key describes exactly
  what Voyage saw; and the key is a SHA-256 of the three parts joined by a separator, so
  ("ab","c") and ("a","bc") can't collide.
- Built: `retrieval/embedding_cache.py` (`CachedQueryEmbeddings`, a decorator around Voyage;
  `QueryEmbeddingStore` with `INSERT ... ON CONFLICT DO NOTHING` for the two-misses race; a
  broken store falls back to Voyage), `QueryEmbedding` in `db/schema.py`, migration
  `a9d3c7e15b20`, `RetrievalEngine(query_cache=...)` opt-in, the API opts in at startup.
  13 tests. The migration was applied to Neon with the learner's OK; `alembic check` clean.
- Demo (real API, Neon, Voyage): rows 1 -> 2 on a new question, unchanged on a messy-spacing
  repeat and an exact repeat; same passages all three times; no warnings. Correct.
- Turned out, the surprise: from the laptop in India, one Neon round trip is 266 ms; a cache
  lookup (~5 round trips) took 1,352 ms against 315 ms for Voyage itself. A hit is *slower*
  than no cache here. A whole hybrid search took 6.9 s, about 26 round trips; Voyage was 0.3
  s of it. Consequence written into the design: the API must run in the same region as Neon
  (US East, Virginia), where a round trip should be around a millisecond.
- Cleanup: deleted the one junk row the measurement made ("warm up: what is mindfulness?").
- Look-back: skipped by the learner (they moved on to step 3). Optional on the page.

### Step 3: token bucket and keyword fallback

- Mode (learner's choice, 2026-12-17): the other session ("Meditation assistant API arc") had
  already built steps 3-5 uncommitted in this working tree. Claude teaches from that code as
  guided reviews: explain, test against Neon and Voyage, fix with the learner's OK, then commit
  each step to a follow-up PR after #24. The other session is idle and must not edit meanwhile.
- The code: `TokenBucket` (`core/limits.py`); after a cache miss `CachedQueryEmbeddings` takes
  a token or raises `SemanticUnavailableError` (also on any Voyage error, but only when a bucket
  is set); `_hybrid_search` catches it, searches by keyword only and sets the request's flag;
  `keyword_fallback` is a ContextVar holding a per-request `threading.Event`, set by
  `api/limits.check_request`; routes report `degraded()`. Non-hybrid strategies get 503 with
  `Retry-After: 60`.
- Checked before the prediction: 115 API and retrieval tests pass. A scratch test (not
  committed) showed chat's agent runs search in worker thread `asyncio_0`, sees the flag, and
  the done event says `degraded: true`. A scratch script showed why it is an Event: a bool set
  in a worker thread stays in the thread's copy of the context.
- Findings held back until after the real run (they would spoil the prediction):
  1. Keyword search uses `plainto_tsquery`, which needs every word, so a degraded search can
     return nothing; `/v1/answer` then says the texts don't cover it, with `degraded: true`.
     That claim is unearned. Candidate fix: 503 + Retry-After in that case.
  2. No log line when a request degrades on an empty bucket, so the admin can't see how often
     it happens. Candidate fix: one warning in `_hybrid_search`.
  3. `Retry-After` is a fixed 60 s though the bucket knows the real wait (about 2 s at 30 a
     minute). Candidate fix: carry the seconds on the exception.
  4. Design note, no fix: `bucket is not None` also switches on "degrade on any Voyage error";
     two decisions share one parameter. `TokenBucket.retry_after()` spends a token despite its
     query-like name.
- Prediction asked: with `API_VOYAGE_RPM=1`, within a minute, A (new question), B (another new
  question), C (the cached saw question): `degraded` for each, and for B what passages come
  back and whether the list can be empty.
- Predicted (verbatim): "A false, B true with keyword passages, C false". Did not say
  whether B's list can be empty.
- Turned out (real run 2026-12-17, local API, Neon, Voyage, `API_VOYAGE_RPM=1`): A, C and B's
  `degraded` were all as predicted. But B came back with **no passages**, and so did a second
  new question (B2, "What is the first jhana?"). `/v1/answer` on B said "I couldn't find
  passages in the texts that address this question" with `degraded: true`: a claim the search
  never earned. After the refill, B was semantic and excellent (AN 6.116 "Restlessness" first).
  C stayed semantic: the cache sits in front of the bucket.
- Why keyword search found nothing (counted in Neon): `plainto_tsquery` needs every word.
  B became `deal & restless & medit`: "restless" is in 122 chunks and "medit" in 921, but "deal"
  in only 29, and no chunk has all three. B2 became `first & jhana`: "jhana" is in **0** chunks,
  because Sujato writes "jhāna" (or "absorption") and English text search keeps the diacritic.
  So the fallback that looked safe (the keyword half runs on every search) is rarely good *on
  its own*: the reading's warning, met in our own code. The all-words problem is the parked,
  eval-gated ranking issue; this run is new evidence for it, not a reason to fix it ad hoc.
- Server log: nothing about the three degraded requests (finding 2 confirmed).
- Fixes, approved by the learner and built test first: (1) degraded and nothing found -> `/v1/answer`
  returns 503 + Retry-After instead of the not-covered answer; (2) a warning log when a search
  degrades; (3) Retry-After from the bucket's real wait instead of a fixed 60 s. Fix 3 needed
  the wait to travel with the flag, so the `threading.Event` became `KeywordFallback`, a small
  object with `retry_after` (same reason it works across threads: a shared mutable object).
- Committed `99a4013` on `feature/public-api-limits`, built from `main` (PR #24 merged
  2026-12-17) in worktree `../meditation-assistant-public-limits` holding only step 3's lines
  (no Limits, CORS, history caps or public cache cap). 519 passed, 6 skipped there; the router
  tests pass in that folder because it has no `.env`. Step 3's 8 tests moved to
  `tests/api/test_fallback.py` (both folders), including a real chat test promoted from the
  scratch check. The main folder keeps the full uncommitted work plus the fixes. Not pushed.
- Look-back: optional (the learner skips them).

### Step 4: per-IP limits and the daily LLM cap

- The code (other session's): `Limits.check_client` keys a `TokenBucket` on (kind, client IP):
  GET = read 120/min, `/v1/chat` = chat 3/min, everything else (retrieve, answer, playground) =
  search 10/min; 429 + Retry-After. At most 10,000 buckets, oldest dropped. `reserve_turn` is
  one daily counter (UTC) for all visitors, default 100, 503 at the cap; called by answer, chat,
  and playground with `generate_answer`. In memory, so one uvicorn worker (Dockerfile
  `--workers 1`). Behind Caddy, `FORWARDED_ALLOW_IPS=172.29.77.2` (Caddy's fixed address in
  compose) makes uvicorn believe `X-Forwarded-For` only from Caddy.
- Candidate findings, held back until after the run:
  1. `reserve_turn()` runs before retrieval, so the not-covered answer and step 3's busy 503
     still spend one of the day's turns without calling the model.
  2. One visitor can spend the whole shared day: at 10 answers a minute, 100 turns go in ten
     minutes and everyone gets 503 until midnight UTC. A per-visitor daily share is a decision
     for the learner (and an IP-rotating abuser bypasses any per-IP rule anyway; the global cap
     is the real budget guard).
  3. IPv6: one home connection controls a whole /64 of addresses, so per-address keys don't
     limit it. Keying IPv6 on its /64 is a small fix.
  4. Locally, uvicorn trusts `X-Forwarded-For` from 127.0.0.1 by default (to check in the run),
     so request 7 may get through. In production that is Caddy's job; confirm Caddy replaces
     a client's own `X-Forwarded-For` (read Caddy's docs before claiming it).
  5. Restarts forget counts. On Render's free plan, which sleeps when idle, that resets the
     daily cap often. Note only.
- Recall asked: why did cached question C never touch the token bucket?
- Prediction asked: with `API_SEARCH_RPM=3 API_DAILY_LLM_LIMIT=1`: 1-3 retrieve, 4 retrieve,
  5 GET stats, 6 answer, 7 retrieve with `X-Forwarded-For: 203.0.113.9`; after a token: 8 answer,
  9 chat. Status code for each.
- Recall answer: not given (not pressed).
- Predicted (verbatim): "200, 200, 200, 429, 200, 429, 429, then 200 and 503"
- Turned out (real run 2026-12-17, local, Neon, Voyage, Groq; 1-3 sent at once so the bucket
  couldn't refill): 200, 200, 200, 429 (Retry-After 20), 200, 429 (Retry-After 12), **200**,
  then 200 and 503 ("Daily answer limit reached"). Eight of nine right. Request 6 shows answer
  and retrieve share one bucket.
- Request 7, the surprise: uvicorn logged it as from `203.0.113.9`. Uvicorn's docs: proxy
  headers are on by default and `--forwarded-allow-ips` defaults to `$FORWARDED_ALLOW_IPS`, else
  127.0.0.1 and ::1. On the laptop the client *is* 127.0.0.1, so a header the client wrote
  itself was believed. In production compose sets `FORWARDED_ALLOW_IPS` to Caddy's fixed
  address, the API's port isn't published, and Caddy's docs say `reverse_proxy` ignores
  incoming `X-Forwarded-*` values unless `trusted_proxies` is set, writing the real address
  itself. So production is safe as configured; trust is set in two places and both matter.
- Finding 3 (IPv6 /64) dropped: the API is reached at an IPv4 literal (`https://{$API_IP}` in
  the Caddyfile), so there are no IPv6 clients today.
- Fixes, approved by the learner and built test first: (1) `/v1/answer` calls `reserve_turn()`
  just before the model, not on arrival; (2) answer joins chat in a "model" bucket
  (`MODEL_ROUTES`, `API_CHAT_RPM`, 3 a minute). Per-visitor daily share: declined for now
  (the learner agreed with Claude's recommendation: the global cap protects the money; IP
  rotation beats per-IP rules anyway). Playground left as is (developer tool).
- Committed `da24cfd` on `feature/public-api-limits`: 524 passed, 6 skipped.
- Found on the way, older than this arc: on `main`, `pytest tests/api` alone in a folder with
  no `.env` errors (DatabaseSettings wants `DB_URL`); the whole suite passes because other
  tests set it, and CI runs the whole suite. Added to Ideas.
- Look-back: optional.

### Step 5: trust boundaries (input caps, CORS, /healthz, /v1/stats, public cache)

- Scope decided 2026-12-17: step 5 = chat history caps (2,000 a message, 8,000 total, 6
  messages), retrieve `max_length` 4,000 and `k <= 20`, playground `document_ids <= 100`,
  `API_WEB_ORIGIN` + `CORSMiddleware`, `/healthz`, `api/routes/status.py` (`/v1/stats`), the
  public cache (`public_limit`: empty text, 1,000-row cap). Step 6 = `secrets_dir`,
  `groq_only`, Dockerfile, Poetry groups, `deploy/`.
- Checked before the prediction: the console trims history the same way the server counts
  (`console/src/chatApi.ts`: `Array.from(...).slice(0, 2000)`, total 8,000, both in code
  points, like Python's `len`), so normal use never gets 422.
- Candidate findings to test after the run: the cache key is a SHA-256 of the question, so a
  guessed question can be confirmed by hashing it, and vectors can be partly inverted back to
  text: "no plaintext" is not anonymity. Whether 500s from outside the CORS middleware lose
  their CORS headers (the browser would then show a CORS error, not the 500).
- Prediction asked: with `API_WEB_ORIGIN=https://meditation-assistant.pages.dev`, via curl:
  1 POST retrieve with no Origin; 2 preflight from https://evil.example; 3 real POST with that
  Origin (and does the server run the search?); 4 preflight from the Pages origin; 5 chat with
  seven history messages; 6 GET /healthz.
- Predicted (verbatim): "200, 400, 200 and yes it runs, 200, 422, 200"
- Turned out (real run 2026-12-17, local, Neon, Voyage, `API_WEB_ORIGIN` set): all six right.
  1: 200, 5 passages, no CORS headers. 2: 400 "Disallowed CORS origin". 3: 200 in 5.7 s with
  5 passages, but no `Access-Control-Allow-Origin`: the server did all the work; a browser would
  only hide the answer from evil.example's page. 4: 200 with the Pages origin allowed. 5: 422
  ("at most 6 items"). 6: 200 instantly.
- What it means: CORS protects *visitors* (another site's page can't read our answers in their
  browser); it does nothing for *our budget*: a script, or a server, gets a full answer. The
  budget is guarded by step 3's bucket and step 4's limits.
- Public cache: the new row's text is `''`, as designed. But hashing a guessed question
  ("What did the Buddha say about anger?") found its row, and vectors can be partly turned
  back into text, so this is "not stored as readable text", not anonymity. The design doc
  makes no privacy promise, so nothing claims more than the code does.
- An unexpected 500 has no CORS headers (Starlette's error handler sits outside the CORS
  middleware); a 422 keeps them. In a browser a server bug then looks like a CORS error, a
  classic debugging trap, likely to hit first right after deploying.
- Fix, approved and built test first: `api/errors.py` `UnexpectedErrors`, a pure ASGI
  middleware added before CORS (so inside it): logs, returns 500 "Something went wrong. Please
  try again." with CORS headers, and re-raises if a stream already started. Privacy: no code
  change (learner agreed); say it honestly on the site when the console is finished.
- Committed `62c2448` on `feature/public-api-limits`: 529 passed, 6 skipped.
- Look-back: optional.

### Step 6: a slim container

- The code (other session's): two-stage `Dockerfile` (`poetry install --only main`, a build-time
  assert that `torch` and `streamlit` are absent, seven code folders copied, user 10001,
  `HEALTHCHECK` on `/healthz`, one worker, `--limit-concurrency 48`), allow-list
  `Dockerfile.dockerignore`, Poetry groups `ingestion` and `workspace` (installed by default
  locally, so dev is unchanged), `alembic` moved to main, `secrets_dir=/run/secrets` on DB,
  Embedding and LLM settings, `LLM_GROQ_ONLY` in `llm_client.py`, CI job `public-image`
  (build, offline smoke test, Trivy scan) and `public-console`, `deploy/` (Compose, Caddy,
  Terraform, cloud-init, release scripts).
- Reading: The Twelve-Factor App (vetted), II Dependencies, III Config, VI Processes.
- Reference given for the prediction: full dev venv 1.6 GB, PyTorch 372 MB. An older
  `meditation-api:local` image exists from the other session; its size was not shown to the
  learner.
- To check in the run: do secret files reach settings fields that use aliases (`DB_URL`,
  `VOYAGE_API_KEY`, `GROQ_API_KEY`)? Does the answer service's default model pass
  `groq_only`? Memory against the design's 258 MB.
- Predicted (verbatim): "around 600 MB, yes it works, about 300 MB"- Turned out (real run 2026-12-17, local Docker 29 on arm64, image built with `--no-cache`):
  644 MB (Python libraries 332 MB, Python 39 MB; litellm 37 MB is the largest), built in 62 s.
  Run like Compose (read-only, `--cap-drop ALL`, user 10001, keys only as files in
  `/run/secrets`, `LLM_GROQ_ONLY=true` and Compose's roles): starts clean, 222 MiB idle;
  `/v1/answer` 200 in 8.5 s (4 citations, not degraded); `/v1/chat` 200 in 37 s (outcome
  clarify on the saw question: the known ranking issue); peak 247 MiB from the cgroup's
  `memory.peak`. torch, streamlit and sentence-transformers are absent. All three predictions
  right; memory a little lower than guessed.
- Reviewed and fine: `release.sh` builds `--platform linux/arm64` (Oracle A1, 1 OCPU, 6 GB),
  ships with `docker save | ssh docker load`, writes the three key files mode 0400 owned by
  10001. CI installs with `poetry install --with dev`, which includes non-optional groups.
  `poetry check --lock` passes.
- Location reminder: the VM is in Hyderabad (Ashburn had no capacity) and Neon in Virginia;
  the design already says to measure from the VM before moving anything.
- No fixes. Committed `7e6ced3`: Dockerfile, ignore file, Poetry groups and lock, secrets_dir,
  groq_only, CI `public-image` job. Not committed: `deploy/`, CI `public-console` (needs the
  uncommitted console), `.gitignore` additions. Branch: 530 passed; image built from the
  branch passed CI's offline smoke test. Cleaned up the container, key files and test images.
- Pushed `feature/public-api-limits` and opened PR #25 (2026-12-18), with the learner's OK:
  https://github.com/HimanshuBhardwaj2398/meditation-assistant/pull/25

### Step 7: deploy to Oracle

- PR #25 merged 2026-12-18. Terraform validated and its 3 offline tests passed (Terraform 1.10
  in Docker).
- Found in the console: stack `meditation-api` (made 2026-12-17 13:14 UTC by the other
  session) with one PLAN job, "6 to add, 0 to change, 0 to destroy"; no instances, no boot
  volumes. Hyderabad is the home region. Variables: SSH key = local `id_ed25519.pub`,
  `ssh_source` = current public IP. The account is in a Free Trial; the VM fits Always Free.
- Concept: plan (a dry run that diffs code against reality) versus apply. Least exposure:
  only 80/443 public, SSH from one /32, the API port never published.
- Prediction asked: a repeated search from the Hyderabad VM against Neon in Virginia, versus
  the laptop (266 ms a round trip). Predicted (verbatim): "about the same"
- Apply started 2026-12-18 with the learner's OK.

- Apply 1 (2026-12-17 19:12 UTC): **failed, "500-InternalError, Out of host capacity"** on
  the VM. The other five resources (VCN, gateway, route table, security list, subnet) were
  created and are in the stack's state, so a re-Apply only tries the VM. Networking is free.
- Apply 2 (2026-12-17 19:16 UTC, four minutes later): same error, "Out of host capacity".
  Only the VM was attempted this time; the network from Apply 1 was reused from state.
- Learner chose the Render fallback (2026-12-18). Render facts read from render.com/docs: free
  web service 0.1 CPU / 512 MB, spins down after 15 min without traffic, ~1 min to spin up,
  750 free hours a month, 500 build minutes and 5 GB bandwidth, may restart at any time,
  region fixed at creation (Virginia offered), `PORT` defaults to 10000, health check = 2xx
  within 5 s. Not documented: how Render passes the client IP (X-Forwarded-For append or
  overwrite) — to measure.
- Wrote `render.yaml` (Blueprint): Docker runtime, `region: virginia`, `plan: free`,
  `PORT=8000`, `healthCheckPath: /healthz`, build filter on image paths, Compose's env vars,
  secrets as `sync: false` env vars (no `/run/secrets` on Render). No code changes.
- Findings to discuss: the in-memory daily cap resets on every spin-down/restart; Compose's
  read-only filesystem and memory cap have no Render equivalent; until the client IP is
  measured, uvicorn sees Render's proxy, so every visitor shares one rate-limit bucket.
- Prediction (verbatim), first `/healthz` after 15+ min asleep: "about 1 minute"
- Committed `render.yaml` as `b6c05a3` on `feature/deploy-render` (worktree
  `../meditation-assistant-render`, from origin/main), pushed, PR #26 opened 2026-12-18; the
  learner merges. Next: learner signs up to Render, connects GitHub, New → Blueprint on main,
  enters the three secrets.
- Deployed 2026-12-18 (Render, Virginia, free) at https://meditation-api-e2m6.onrender.com
  via Blueprint from the public repo URL (no GitHub OAuth; no auto-deploy). The learner pasted
  the three secrets. First build plus start: `/healthz` 200 about 40 s after polling began.
- Turned out (measured from the laptop in India): repeated hybrid `/v1/retrieve` 0.40-0.44 s
  end to end, of which `/healthz` alone is 0.27 s (the India-Virginia trip), so the server
  part is about 0.15 s, against 6.9 s when the laptop talked to Neon directly. The first
  retrieve after deploy took 7.1 s (warm-up). `/v1/answer` 200 in 2.6 s, 4 citations, not
  degraded (8.5 s locally). Hyderabad was never measured: Oracle had no capacity.
- Rate limit through Render's proxy: 12 searches in a minute all returned 200 (limit 10).
  The access log shows requests arriving from three rotating proxy addresses (10.27.158.13,
  10.25.190.63, 10.31.124.134), so each visitor's requests are spread over three buckets and
  all visitors share them. uvicorn 0.54: `FORWARDED_ALLOW_IPS="*"` takes the LEFTMOST
  X-Forwarded-For entry (spoofable); a CIDR list walks from the right and returns the first
  untrusted host. Proposed: `FORWARDED_ALLOW_IPS=10.0.0.0/8`, then test with a spoofed header.
- Learner's prediction for `FORWARDED_ALLOW_IPS=10.0.0.0/8` + spoofed header (verbatim): "my real IP"
- Turned out, try 1 (`10.0.0.0/8`): the log showed `127.0.0.1:40780` for every request; the
  burst got 429 on the 11th and the spoofed request was also 429. Render reaches the app
  through a local proxy on 127.0.0.1, which uvicorn trusted by default; replacing the default
  untrusted it, so every visitor became one bucket (safe, but one visitor can block all).
- Try 2 (`127.0.0.1,10.0.0.0/8`): 12 of 12 returned 200 again; the log showed rotating
  `172.71.x` and `104.23.x` addresses, which are Cloudflare's published ranges
  (172.64.0.0/13, 104.16.0.0/13). Chain: visitor -> Cloudflare -> Render 10.x -> 127.0.0.1 ->
  app. Each hop appends what it saw, so the rightmost untrusted entry is a Cloudflare edge.
  Spoofing still can't win; the per-visitor limit is just spread across Cloudflare edges.
- Try 3 (127.0.0.1, 10.0.0.0/8 and Cloudflare's 15 IPv4 + 7 IPv6 published ranges; checked
  first against uvicorn's `_TrustedHosts` locally): the log shows the real IP (my home address)
  on every request, the forged ones included; a burst of 12 gets 429 on the 11th; a forged
  header after the burst is 429 too. The prediction holds once every layer is trusted.
- Lesson in the learner's terms to confirm: the default trusted 127.0.0.1, so changing the
  setting replaced a default nobody had written down; each layer you trust moves the answer
  one hop left; "*" is the trap because uvicorn then reads the leftmost, client-written entry.
- Committed `2205200` on `fix/render-client-ip` (from origin/main), PR #27; the live service
  already runs the same value. Still to do: time the cold start after 15+ minutes idle.
- Cold start (measured 2026-12-18 21:02 UTC, after 19 min with no traffic; Render's events show
  no deploy after 20:38 UTC, and merging #27 did not trigger a Blueprint sync because the
  Blueprint came from the public URL): first `/healthz` 200 in **72.4 s**, the next in 0.33 s;
  the first search after waking 10.5 s, the second 0.42 s. Predicted "about 1 minute": right,
  slightly over. A visitor's first search after a quiet spell is about 83 s in total. The 10.5 s
  is probably Neon waking (free compute suspends when idle) plus new DB connections; not split
  out. This is what the design's cold-start banner on the site is for.
- Note: with a public-URL Blueprint, changes to render.yaml need "Manual sync" on the
  Blueprint page; nothing syncs on merge.

### Step 8: the public site on Cloudflare Pages, with the cold-start banner

- Found: Pages project `meditation-assistant` exists (Wrangler is signed in); production is the
  static reader build (commit 5d4932a, deployed about 7 h earlier), which needs no API. The
  `pages` build (uncommitted, other session) gates the whole app on `GET /healthz`: 8 tries,
  each cut off at 8 s, 3 s apart, so it gives up after about 85 s, and says only "Waking the
  server…". Measured cold start: 72 s (step 7). `deploy/pages.sh` still takes an Oracle IP.
- Reading: NN/g, 10 Usability Heuristics, #1 Visibility of system status (vetted).

- Learner chose to keep the static reader as its own Pages project (`meditation-reader`).
- Built on `feature/public-site` (worktree `../meditation-assistant-site`, from origin/main):
  `55fa311` = the other session's site and deploy work as it was (console pages/reader modes,
  Ask, Statistics, deploy/ with Oracle files, CI `public-console`); `65b8725` = test-first
  `wake.ts` (150 s deadline = twice the measured 72 s; explanation after 5 s; elapsed time
  outside the live region so screen readers hear the sentence once), `pages.sh` takes
  API_URL and waits 150 s for the first check, `reader.sh`, deploy README for Render.
  Console tests 15 passed, tsc clean, both bundles built; no key or DB URL in either bundle.
- Not yet: deploy (needs the learner's OK: it replaces the live reader at the main hostname).
- Prediction (verbatim), cold visit with the new banner: "about 75 seconds, no error"
- Incident: `wrangler@4.151.0 pages project create meditation-reader` printed "Delegating to
  the latest version of Cloudflare Pages, now part of Cloudflare Workers" and ran Workers
  autoconfig in console/: it rewrote package.json, the lockfile and vite.config.ts, added
  wrangler.jsonc and installed @cloudflare/vite-plugin, then its build failed. Nothing was
  created on Cloudflare (project list still shows only meditation-assistant). Reverted with
  git checkout + npm ci; tests 15 passed. Lesson: run a CLI that can scaffold from an empty
  directory, and read what a "create" command does in the current version.
- New Pages projects are now Workers. Option for the reader: a static-assets-only Worker
  (`assets.directory`, `not_found_handling: single-page-application`; static requests free and
  unlimited per Cloudflare's pricing page). Asked the learner before creating it.
- Learner said yes to the Worker. `wrangler login` first granted only `pages (write)` (403 on
  `/workers/subdomain`), then signed in to a different Cloudflare account (code 10000); the
  third login was the right account with both scopes. Deployed 2026-12-18: reader Worker
  (08:02 UTC, version 49c80d1f; every path returns the page), then the site via `pages.sh`
  (08:05 UTC, deployment 0360afb3, production branch `main`). The main hostname still served
  the old reader for under a minute after the deploy, then switched. All of `/`, `/ask`,
  `/retrieval`, `/chat`, `/statistics`, `/reader` and an unknown path return the app; the
  bundle holds the API URL and nothing matching a Voyage key, Groq key or Postgres URL.
  Committed as 7a239ce (Worker config, `reader.sh`, deploy README).
- Result, cold visit (unplanned: about 40 idle minutes passed before the browser check, so the
  "warm" test was the cold one). Page opened 08:46:35 UTC. Health checks at 0.7, 11.8, 22.9,
  34, 45, 56.6 s each cut off at 8 s with no answer; the server came up at about 68 s (a
  curl sent at 53 s got 200 at 68 s); the next page check started at 76.6 s and got 200 in
  0.4 s; workspace shown at **77 s, no error**. Prediction "about 75 seconds, no error": right.
  The banner showed "Connecting to the server…", then at 5 s the sleep explanation and the
  ticking "0:07 so far".
- Surprise: the retry after the 64.6 s check should have started at 67.6 s but started at
  76.6 s. TanStack Query 5.108.7 (`query-core/src/retryer.ts`) lets a retry continue only when
  `focusManager.isFocused()` (page visible); my automated tab was in the background, so the
  retry waited until a screenshot brought it forward. A visitor watching the page would have
  seen the workspace at about 68–70 s. A visitor who switches tabs stops sending requests,
  and the server keeps waking from the first one.
- Cited answer through the site after the wake: "How is mindfulness of breathing described?"
  → 200 in 8.4 s (first answer after a wake; warm was 2.6 s), 4 passages, cites [2] and [4],
  no fallback notice. `/statistics` loaded directly: 4,050 documents.
- PR #28 merged 2026-12-18 (merge 04a0e86); CI's four checks passed, `public-console` on its
  first run. Look-back skipped by the learner, who asked for the write-up. Worktree
  `../meditation-assistant-site` removed; the main folder moved to `main` after checking that
  every uncommitted copy there was identical to main or an older copy of a merged file.

## Ideas

Left open by this arc. Candidates for the next one; none is promised.

- **A daily cap that survives a wake.** The model-call counter is in memory, so Render's sleep
  resets it. A row in Neon would hold it, at the cost of one more round trip per answer.
- **The first search after a wake takes about 10 s** (72 s wake, then 10.5 s; measured
  2026-12-18). Probably Neon's free compute waking plus new connections; not split out.
- **"Read while you wait."** The banner could link to the static reader, which needs no API.
- **The two ranking problems**, still eval-gated: hybrid's pool is tied to `k` (the saw
  question at `k=5` misses MN 21), and the keyword half needs every word (the degraded search
  in step 3 found nothing; "jhana" matches no chunk because the text writes "jhāna").
- **`pytest tests/api` alone fails without `.env`** (DatabaseSettings wants `DB_URL`); the
  whole suite passes only because other tests set it (found in step 4, older than this arc).
- **Deploys by hand.** `deploy/pages.sh` and `deploy/reader.sh` run from a laptop; Render
  deploys only on Manual Deploy. A CI deploy needs a Cloudflare token kept as a secret.
- **Oracle, if it ever has capacity:** a server that doesn't sleep. The stack and its network
  are kept.

