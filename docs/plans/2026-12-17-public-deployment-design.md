# Design: A Public, Free-to-Run Deployment

**Date**: 2026-12-17
**Status**: Approved
**Author**: Himanshu (with Claude)
**Branch**: `feature/retrieval-api` (design only; implementation branches come later)
**Scope**: Put the app on the public internet at no cost. Anyone can browse the corpus,
search it, and ask questions through plain RAG or the agent. Only the admin can ingest,
reprocess or delete. Streamlit is retired, and React becomes the only frontend.

---

## 1. Context

Today the app runs on one laptop for one trusted user. FastAPI serves the React workspace
(reader, RAG playground, agent chat) and mounts Streamlit at `/tools` for the remaining
tools (ingest, library, queue, statistics, validation). A custom component in
`workspace_ui.py` keeps Streamlit's page in step with the React sidebar.

Going public changes three things the local setup never had to handle:

1. **Who may do what.** Reads are safe to share. Writes spend money and change the shared
   corpus.
2. **Where the Python backend runs.** A static host serves only the React build. The API
   needs a server that stays up long enough to stream chat.
3. **Cost.** The budget is zero. No paid tier can be relied on, and every paid API needs a
   ceiling.

Measured on 2026-12-17: the API with the agent wired up peaks at **258 MB** of memory and
never imports PyTorch. Only ingestion needs PyTorch (the `bge-small` semantic chunker).

## 2. Decisions

| Question | Decision |
|---|---|
| Access model | **Public read, admin write.** Anyone may browse, retrieve, and use RAG or the agent, with rate limits. Only the admin may ingest, reprocess or delete. |
| Budget | **Free only.** Cold starts and slower ingestion are acceptable. |
| Backend host | **Oracle Cloud Always Free ARM VM first, Render free as fallback.** Both run the same Docker image. |
| Frontend host | **Cloudflare Pages.** It is free indefinitely with no card. AWS Amplify was considered, but new AWS accounts get time-limited credits, not a permanent free tier. |
| Query embeddings | **Keep Voyage `voyage-3.5`, and fall back to full-text search when Voyage is unavailable.** The account has no payment method and will not get one. That caps it at about 3 requests a minute. Switching models (re-embedding into a second collection) was considered and declined for now. |
| Admin login | **One admin token**, sent as a `Bearer` header. No users table, no cookies. |
| Ingestion worker | **GitHub Actions**, started by the API. The repo is public, so the minutes are free. |
| Ingestion queue | **The `documents` table.** `admit()` and the claim lease already behave like a queue. No new jobs table. |
| PDF upload | **Out of v1.** Only SuttaCentral references and URLs. |
| Streamlit | **Retired.** Each view is replaced, merged into React, or dropped (section 7). |

## 3. Architecture

```
Browser ──► Cloudflare Pages: static React build (free, always fast)
   │          shows "Waking the server…" while the API cold-starts
   │
   └──► API host: one Docker image, no PyTorch, one uvicorn worker
          (Oracle ARM VM with Caddy for HTTPS, or Render free)
          ├─ public:  /v1/retrieve, /v1/answer, /v1/chat, /v1/playground,
          │           /v1/documents…, /v1/strategies, /v1/stats, /healthz
          ├─ admin:   /v1/ingest…, reprocess, delete  (require_admin)
          └─ Voyage gate: query cache → token bucket → full-text fallback
                │
                ▼
          Neon Postgres (free): documents, chunks, pgvector, query cache
                ▲
                │ resume() each queued document, then exit
          GitHub Actions runner: `python -m ingestion.worker --drain`
          (PyTorch chunker; Voyage throttled to the free limit)
```

Other free services: **Groq** free tier for the LLM (already supported through litellm;
when the limit is reached it returns rate-limit errors and never bills), **Neon** free tier
for the database, and **Langfuse Cloud** free tier for tracing.

The API never runs ingestion itself. It records the work and starts a worker. So moving
between Oracle and Render changes only the host. The API code and the worker stay the same.

## 4. The public query API

### Endpoints

| Route | State | Purpose |
|---|---|---|
| `POST /v1/retrieve` | exists | Ranked passages from one named strategy. |
| `POST /v1/answer` | **new** | Plain RAG, single-shot: hybrid retrieval, then `GroundedAnswerService`. Returns the answer, citations, passages and `degraded`. |
| `POST /v1/chat` | exists | The agent, streamed as NDJSON. Supports follow-up questions (below). |
| `POST /v1/playground` | exists | Compare two strategies side by side. |
| `GET /v1/documents…`, `/v1/strategies` | exist | Browsing. |
| `GET /v1/stats` | **new** | Counts by status, type and category, plus recent documents. |
| `GET /healthz` | **new** | Cheap liveness check for the cold-start banner. It does not touch the database. |

`/v1/answer` gives the public site a small, stable contract. The playground stays the
place for comparing strategies.

### The Voyage gate

Every strategy, the playground and the agent share one `RetrievalEngine`
(`retrieval/registry.py`), and Voyage is called in one place: the `embeddings` property in
`retrieval/query.py`. The gate wraps that call:

1. **Cache.** Normalize the query (trim it, lowercase it, collapse runs of spaces) and look
   it up in a Neon table, `query_embedding_cache`. A hit spends no Voyage call. The cache is
   in Postgres so it survives restarts and Render's sleep. Example questions on the home page
   are always hits.
2. **Token bucket.** A token bucket is a counter that refills at a fixed rate; each call
   spends one token. Its rate is a setting (starting around 30 calls a minute; see section
   10 for the measured limit), shared by the whole process.
3. **When the bucket is empty** (or Voyage returns `429` or an error):
   - **hybrid**, the default, skips the dense half and returns full-text results only, with
     `"degraded": true` on the response;
   - **similarity, MMR and threshold** have nothing to fall back to, so they return `503`
     with `Retry-After`.

React shows degraded results with a quiet note: "Semantic search is busy; these are keyword
matches."

The fallback is weak on purpose, and we accept that. Full-text search currently needs every
query word to match (measured 2026-12-11), so long natural-language questions often return
little. That ranking issue is parked behind the retrieval eval gate and is not fixed here.

### Abuse and cost limits

The limits are kept in memory in the API process, so the API runs **one uvicorn worker**.

- **Per IP:** about 10 requests a minute for retrieve and answer, and fewer for chat. Over
  the limit gives `429` with `Retry-After`. The client IP comes from the forwarding header
  only when the request arrives through the trusted proxy (Caddy or Cloudflare).
- **Daily LLM cap**, shared by everyone. When it is reached, answer and chat return `503`
  ("daily limit reached, back tomorrow"). Retrieval keeps working.
- **Groq rate limits** become the same "busy" message. In chat they arrive as the stream's
  existing `error` event.
- **Errors** use the single error shape from commit `c09dbc1`.

### Follow-up questions in chat

Chat is stateless and stays that way. The browser keeps the conversation and sends the last
three exchanges with each question (`console/src/chatApi.ts`). The interpreter rewrites a
follow-up into a self-contained search query from the last six messages, and the answer step
sees the last four. Nothing is stored on the server, which suits a free host that restarts.

Changes for a public deployment:

- **Size limits on history.** Each history message may currently hold 16,000 characters, so
  one request could carry about 96,000, enough to use up the Groq free tier in a few calls.
  New caps: about 2,000 characters per history message and about 8,000 in total.
- **Forged history is accepted as a risk.** A client can send made-up assistant turns. That
  only affects that user's own reply, because nothing is stored or privileged.
- **One agent turn can embed one to three times** (retrieve, grade, rewrite, retrieve again),
  so under load the agent falls back to keyword search before plain RAG does. `degraded`
  makes that visible.

## 5. Admin login

Only the write routes are protected: ingest, retry, reprocess, delete.

- A long random **admin token** lives in the server's environment, never in the code.
- In React, the admin pastes it once into a small login page. It is kept in
  `sessionStorage`, which is cleared when the tab closes, and sent as
  `Authorization: Bearer <token>` on admin calls.
- A FastAPI dependency, `require_admin`, compares it with `hmac.compare_digest`. That
  comparison takes the same time whether the guess is close or not, so response times leak
  nothing. Failed attempts are rate-limited, and the header is never logged.
- The server enforces this on every write route. Hiding admin pages in React is only for
  convenience.
- `react-markdown` must keep raw HTML off. Model output must never be able to inject a
  script that could read the token.

Why not cookies: the frontend (`*.pages.dev`) and the API are on different sites, and
browsers increasingly block cookies between sites. Cookie-based login would need a domain we
own (about $10 a year). If one is bought later, switching to GitHub sign-in changes only
`require_admin`.

## 6. Ingestion: jobs and the worker

The orchestrator (`ingestion/orchestrator.py`) already provides the pieces of a queue.
`admit()` creates a `PENDING` document. `resume()` claims it with a **lease**, a lock that
expires, so two workers never run the same document and a crashed run can be picked up
again. `DocumentStatus` already has `FAILED`.

```
React (admin) ─POST /v1/ingest {source, title?}─► API
   API: require_admin → orchestrator.admit() → 202 {document_id}
        → trigger the GitHub Actions "ingest" workflow (workflow_dispatch)
React polls GET /v1/ingest/{document_id} → status, current stage, error

GitHub Actions runner:
   python -m ingestion.worker --drain
     → select documents that are admitted but not finished, whose lease is free or expired
     → resume() each one, with embedding calls throttled to Voyage's free limit
     → exit when nothing is left
```

- **Why a drain-and-exit worker rather than an always-on one.** An always-on worker would
  have to poll Neon every few seconds. That keeps the free database from suspending and uses
  up its monthly compute allowance. A worker that runs only when triggered wakes Neon only
  when there is work. It also keeps PyTorch out of the API image on both hosts.
- **No overlapping runs.** The workflow sets `concurrency: ingest`, so runs queue. The lease
  protects each document anyway.
- **Failure.** A failed stage marks the document `FAILED` with its error, as today. React
  shows a **Retry** button that calls `POST /v1/ingest/{document_id}/retry`.
- **Crash.** If the runner dies, the lease expires and the next drain reclaims the document.
- **Selecting work.** The worker selects by status and lease. It never decides what to
  resume through `check_duplicate`.
- **Secrets.** The API holds a fine-grained GitHub token that may only dispatch workflows.
  The workflow reads Neon and Voyage credentials from repository secrets.
- **Shared Voyage limit.** The limit is per Voyage account, so ingestion and public queries
  share it. While ingestion runs, public searches fall back to keyword search more often.
  That is accepted, because `degraded` makes it visible.
- **The `EMBEDDING` status also covers persisting.** There is no separate persisting state,
  so the status endpoint labels it "Embedding and saving".
- **PDFs are out of v1.** The runner cannot read a file uploaded to the API host. PDFs need
  free file storage first, and LlamaParse has costs of its own.

This builds on the local-only ingestion console plan
(`docs/plans/2026-11-24-ingestion-console.md`) and replaces its in-process threaded runner
with the GitHub Actions worker.

## 7. Retiring Streamlit, and the React changes

| Streamlit view | What it does | Plan |
|---|---|---|
| `ingest.py` | Form: reference, URL or PDF, then start ingestion | **Replaced** by the admin Ingest page (section 6). |
| `queue.py` | Pending, in-progress and failed lists; Process, Retry, Delete | **Merged** into the Ingest page as its job list. |
| `browse.py` | Filtered document list, chunk inspector, Reprocess, Delete | **Merged** into the React Reader: filters, plus Reprocess and Delete shown only to the admin. |
| `document_detail.py` | Table of contents, original markdown, chunks by section | **Dropped.** The Reader covers it. |
| `stats.py` | Counts by status, type and category; recent documents | **Ported** to a public Statistics page using `GET /v1/stats`. |
| `validation.py` | Chunk and table-of-contents checks, and a button that runs pytest | **Dropped from the UI.** The CLI remains. A web button that runs pytest does not belong on a public site. |

New admin endpoints: `POST /v1/documents/{id}/reprocess`, and `DELETE /v1/documents/{id}`,
which removes the document's vectors in the same transaction.

React changes:

- **One API client.** Every call is built on `VITE_API_URL`, because relative paths such as
  `fetch("/v1/chat")` break once the API is on another domain. The client adds the admin
  token when one is set, and turns `429`, `503` and `degraded` into plain messages.
- **Cold-start banner.** "Waking the server…" retries `GET /healthz` until it answers.
- **Navigation.** Public: Library (the Reader), Ask (`/v1/answer`), Chat (the agent),
  Playground, Statistics. Admin only, after the token is entered: Ingest.
- **Removed.** The `/tools` iframe, the navigation bridge, and the "Corpus tools" sidebar
  section.
- **Routing on Cloudflare Pages.** With no `404.html`, Pages serves `index.html` for unknown
  paths, so client-side routes work. Confirm this during deploy.
- **Local development.** The Vite dev server forwards `/v1` to uvicorn on `:8000`, and
  `run_ui.sh` starts both.

Deleted at the end: `views/`, `workspace_ui.py`, `.streamlit/`, the Streamlit mount and page
routes in `app.py`, the `streamlit` dependency, and FastAPI serving `console/dist`. That
leaves `api.main:app` as the only server entry point. `services/` stays, because the CLIs
use it. README, `docs/ARCHITECTURE.md` and `CLAUDE.md` are updated to match.

## 8. Build order

1. **Public query API.** Add `/v1/answer`, `/v1/stats` and `/healthz`, the Voyage gate with
   its fallback, per-IP limits, the daily cap, the chat history caps, and CORS for the
   Cloudflare domain. Move the PyTorch chunker and Streamlit into optional Poetry groups so
   the API image installs neither.
2. **Deploy.** Write the Dockerfile. Try to create an Oracle ARM instance (Docker Compose,
   Caddy for HTTPS). If signup or capacity fails, use Render. **Signup update, 2026-12-17.** Oracle registration
   completed in India South (Hyderabad, `ap-hyderabad-1`) after Ashburn was unavailable.
   Use the registered home region for Always Free compute. Keep Neon in Virginia for
   the first deployment and measure cross-region latency (section 10). Build React on Cloudflare Pages with
   `VITE_API_URL`, and add the cold-start banner.
3. **Admin login and ingestion.** Add `require_admin`, the ingest and retry routes, the
   drain worker, the GitHub Actions workflow, and the React Ingest page.
4. **Retire Streamlit.** Add admin actions to the Reader, port Statistics, delete the
   Streamlit code and dependency, and update the docs.

The app goes public after step 2, with read access only. The riskier write path comes after
that.

## 9. Testing

External services stay faked, as in the existing suite. The gate gets a fake embedder and a
fake clock.

- **Gate:** a cache hit spends no token; an empty bucket makes hybrid return `degraded` and
  similarity return `503`; a Voyage `429` takes the same path.
- **Limits:** the per-IP limit returns `429` with `Retry-After`; the daily cap blocks answer
  and chat but not retrieve; oversized chat history is rejected with `422`.
- **Admin:** no token and a wrong token both give `401` on every write route; public routes
  never ask for a token.
- **Ingestion:** `admit` gives `202` and calls the trigger, through a fake trigger; the
  drain query works on SQLite and on real Postgres; an expired lease is reclaimed;
  `FAILED`, then Retry, gives `PENDING`.
- **Library:** delete removes both the document row and its vectors; `/v1/stats` counts are
  correct.
- **React:** the API client maps `429`, `503` and `degraded` to messages and adds the token
  header only when one is set.

## 10. Risks, and what to verify first

- **Does a card-less Voyage account answer `voyage-3.5` at all?** Checked 2026-12-17:
  **yes.** 25 query embeddings in under a minute all succeeded, evenly spaced at about
  300 ms each, so no hidden retries were covering for refusals. This account is not held
  to the documented 3-a-minute trial limit. The gate stays (the cache saves calls, and the
  fallback covers traffic spikes), but the token bucket's rate is a setting, starting
  around 30 a minute, instead of a hard-coded 3. The real limit is still unknown; a Voyage
  `429` takes the fallback path whatever the setting.
- **Oracle's free terms are unstable.** The ARM allowance was reportedly halved in mid-2026
  (to 2 CPUs and 12 GB) without an announcement. Idle instances (95th-percentile CPU under
  20% for 7 days) may be reclaimed. Signup needs a card for verification, and free ARM
  capacity is often unavailable. Render is the planned fallback.
- **Latency is round trips times distance (measured 2026-12-17, step 2 of the build).**
  From a laptop in India, one round trip to Neon (us-east-1) took 266 ms, and one hybrid
  search made about 26 of them: 6.9 s, of which Voyage was only 0.3 s. The query cache's
  lookup (about 5 round trips) took 1.35 s, slower than the Voyage call it replaces. Within
  one region a round trip is around a millisecond (an estimate, to be measured once
  deployed), so the same search should take tens of milliseconds and a cache hit becomes far
  cheaper than Voyage. The Hyderabad deployment keeps the existing Virginia database initially.
  Benchmark cold and repeated searches from the VM. If latency remains high, measure
  the impact of fewer database round trips before considering a database move.
- **Render's free tier** has 512 MB of memory, sleeps after 15 idle minutes, and takes
  about a minute to wake. The measured 258 MB peak fits, with limited headroom.
- **Neon's free compute allowance.** Confirm the current monthly limit. Constant traffic or
  polling could use it up.
- **The fallback's quality is poor** until the full-text ranking issue is fixed, and that
  fix is eval-gated.

## 11. Not in this design

- Re-embedding with a free or local model (declined for now; would need the eval gate).
- PDF upload and file storage.
- User accounts, or a corpus per user.
- A custom domain, cookies, or GitHub sign-in.
- Restoring the validation UI or the document-detail tabs.

## Sources (checked 2026-12-17)

- Oracle Always Free resources: https://docs.oracle.com/iaas/Content/FreeTier/resourceref.htm
- Oracle A1 reduction report: https://infoq.com/news/2026/07/oracle-cloud-free-tier-limits/
- AWS Amplify pricing and free-tier credits: https://aws.amazon.com/amplify/pricing/
- AWS Free Tier terms: https://aws.amazon.com/free/terms
- Render free tier: https://render.com/docs/free
- Voyage pricing: https://docs.voyageai.com/docs/pricing
- Voyage rate limits: https://docs.voyageai.com/docs/rate-limits
- Hugging Face Spaces (considered, rejected; free CPU access disputed in the forums):
  https://huggingface.co/docs/hub/en/spaces-overview
