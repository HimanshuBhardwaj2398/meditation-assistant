# Lifespan: what happens when the app starts, and why it matters

A study note for step 3 of the retrieval API arc
([arcs/2026-10-02-retrieval-api.md](../arcs/2026-10-02-retrieval-api.md)). Written 2026-12-17.

It explains the ideas in plain words, using this project's code.

---

## 0. Three moments in an app's life

An API app has three moments when code can run:

| Moment | How often | Example in this repo |
|---|---|---|
| **Import time:** Python reads the file | once per process | `app = create_app()` at the bottom of `api/main.py` |
| **Startup and shutdown:** the server starts serving, or stops | once each per process | `lifespan` in `api/main.py` |
| **Request time:** one HTTP call comes in | once per request | `get_retrievers` in `api/deps.py`, then the route |

Most design questions in step 3 come down to one question: which of these three moments
should this work happen in?

---

## 1. The journey, from typing the command to pressing Ctrl+C

You type:

```
poetry run uvicorn api.main:app --reload
```

**1. Uvicorn imports `api/main.py`.** This is import time. Python runs the file top to
bottom. The last line, `app = create_app()`, runs now:

- `FastAPI(..., lifespan=lifespan)` makes the app object. It only *remembers* the
  `lifespan` function. It does not call it yet.
- `register_corpus_routes(...)` sets `app.state.retrievers = None` (no fakes were passed)
  and attaches the routers.

Nothing has talked to Voyage or Neon yet. No retrievers exist.

**2. Uvicorn starts the server and tells the app "you are starting up".** This is a
message in ASGI, the standard way Python web servers talk to apps. FastAPI (really
Starlette, the library under FastAPI) answers it by running your `lifespan` up to the
`yield`:

```python
if app.state.retrievers is None:              # nothing injected
    app.state.retrievers = default_retrievers()
yield                                         # <- pauses here
```

Now one `RetrievalEngine` and four retrievers exist, stored on `app.state`.

**3. If the code before `yield` raises, the server does not start.** Uvicorn prints
"Application startup failed" and exits. No request is ever served. That is a feature:
a broken app fails at once, in front of the person starting it, not later in front of a
user.

**4. The lifespan sits at `yield` while the app serves requests.** Every request now goes
through the journey from the step 2 note: the body is checked, the dependencies run,
then the route. `get_retrievers` just *reads* `request.app.state.retrievers`. It builds
nothing. The first search and the 100th search get the same objects.

**5. You press Ctrl+C. Uvicorn tells the app "you are shutting down".** The lifespan
continues after `yield`. Ours has nothing there. If the engine held something to close,
such as a connection pool, the closing line would go after `yield`. Then the process ends.

So `lifespan` is one function that wraps the app's whole life:

```
before yield  = startup   (runs once, before the first request)
yield         = "serve requests now"
after yield   = shutdown  (runs once, after the last request)
```

That is why it is written with `@asynccontextmanager`, the same tool as a `with` block:
`with open(...)` opens a file, runs your code, then closes it. `lifespan` starts the app,
serves requests, then cleans up.

---

## 2. Things this repo shows that the docs don't say loudly

### "Built once" is not the same as "connected once"

`default_retrievers()` builds a `RetrievalEngine`, and the engine is lazy: look at its
`vector_store` property in `retrieval/query.py`. It opens the Neon connection only the
first time a search needs it. So after step 3:

- startup is quick, because it only makes Python objects;
- the **first** search is still slow, because it opens the connection then;
- the **second** search is fast, because it reuses the same engine and connection.

A side effect: a wrong `DB_URL` does not stop the app at startup. It fails at the first
search. To fail at startup instead, the lifespan would have to touch the database, for
example by building `vector_store` before `yield` (often called "warming up"). That is a
trade-off: startup gets slower and needs the network, but a broken setup shows up at once.

### Two entry points, two lifespans

`api/main.py` is not the only way the app runs. `app.py` makes its own `FastAPI` object
for the Streamlit workspace, and it only calls `register_corpus_routes`. A FastAPI app
accepts **one** lifespan function, and `app.py`'s used to be Streamlit's alone. So in
`app.py` nobody built the retrievers, and `POST /v1/retrieve` failed.

The fix combines the two:

```python
async with corpus_lifespan(app), tools.lifespan()(app) as state:
    yield state
```

`async with a, b:` starts `a`, then `b`, and at shutdown closes them in the reverse order.
Rule to remember: **every place that makes a `FastAPI(...)` must say what runs at its
startup.** The routes alone don't bring their setup with them.

### Tests run the lifespan only inside `with`

`TestClient(app)` alone does not run startup. `with TestClient(app) as client:` does:
entering the block runs startup, and leaving it runs shutdown. `tests/api/test_engine_lifespan.py`
relies on this to count how many times `default_retrievers` was called.

---

## 3. Why `get_retrievers` raises instead of building

`get_retrievers` runs at request time. It could be written as "if nothing is there,
build it". It raises a `RuntimeError` instead. Why?

Picture the friendly version in `app.py` before the fix. The lifespan never ran, so the
dependency would quietly build a new engine **on every request**. Every search would work,
and every one would take about 26 seconds. No error, no log line, nothing to notice: just
slow. This is called *failing silently*, and it is the worst kind of bug to find, because
nothing points at it.

Raising turns a hidden slowness into a loud error at the exact place the setup was
forgotten. That is how step 3 found the `app.py` gap. The rule:

> When something *must* have happened earlier, check for it and fail loudly. Don't quietly
> do it again as a fallback.

(Note: the dict and "adding a new method is easy" is step 2's idea, and it is true. It is
about *what* the retrievers are keyed by. Step 3's question is *when* they get built.)

---

## 4. The other ways it could have been built

These are the three options from step 3's design question.

**(a) Import time: `retrievers = default_retrievers()` at the top of a module.**
Simplest. But it runs the moment anything imports the module: every test, every script,
even `mypy`-style tools that import code. Tests can't swap in fakes before it runs, and
if it ever needs the network, importing the file needs the network. (The `config/` entry
in the journal makes the same point about `settings = Settings()` at import time.)

**(b) Lifespan (what you built).** Runs once, at a known moment, per app. The test can
inject fakes first, because `create_app(retrievers=...)` runs before startup. It has a
matching place for cleanup. The cost: every entry point must remember to run it (the
`app.py` lesson).

**(c) Build on first use: a cache in `get_retrievers`, like `@lru_cache` on
`get_settings()`.** Also builds once, and no entry point can forget it. But the first user
pays the cost, the cache belongs to the whole process (so two apps in one test process
share it, which is why `get_settings.cache_clear()` exists), and there is no natural place
to close things at shutdown.

Question to ask yourself next time: **who pays the cost, when, and who sees it fail?**
(a) every importer pays; (b) the person starting the server pays and sees the failure;
(c) the first user pays and sees the failure.

---

## 5. Sources (read in this order, about 15 minutes each)

1. [FastAPI: Lifespan Events](https://fastapi.tiangolo.com/advanced/events/). Read the
   "Use Case" and "Lifespan" sections. Answers: where does startup code go, and why is
   shutdown in the same function?
2. [FastAPI: Testing Lifespan](https://fastapi.tiangolo.com/advanced/testing-lifespan/).
   Answers: why does the test need `with TestClient(app)`?
3. [ASGI lifespan protocol](https://asgi.readthedocs.io/en/latest/specs/lifespan.html).
   Short and dry; skim the message names (`lifespan.startup`, `lifespan.startup.failed`,
   `lifespan.shutdown`). Answers: what do uvicorn and the app actually say to each other
   in step 2 and step 5 of the journey above?
