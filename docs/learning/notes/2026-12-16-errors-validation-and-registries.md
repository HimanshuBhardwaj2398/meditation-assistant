# Errors, validation and registries: how to reason about them

A study note for step 2 of the retrieval API arc
([arcs/2026-10-02-retrieval-api.md](../arcs/2026-10-02-retrieval-api.md)). Written 2026-12-16.

It explains the ideas behind step 2 in plain words, using this project's code. It does not
contain the answer to the step's `TODO(human)`: that part is yours.

---

## 0. The journey of one request

Before talking about errors, know the order things happen in. Take this request:

```
POST /v1/retrieve
{"question": "how do I deal with restlessness", "strategy": "hybird", "k": 3}
```

FastAPI handles it in this order:

```
1. JSON arrives
2. Pydantic checks it against RetrieveRequest      (api/schemas.py)
      bad?  -> FastAPI sends a 422 itself. Your route never runs.
3. Dependencies run: RetrieversDep gives the dict   (api/deps.py)
      {"hybrid": ..., "mmr": ..., "similarity": ..., "threshold": ...}
4. Your route runs                                  (api/routes/retrieve.py)
      it can raise HTTPException -> FastAPI sends that error
5. The return value is checked against RetrieveResponse, then sent as JSON
```

Two things to notice:

- **Step 2 knows only the request.** The model sees the JSON the client sent, nothing else.
- **Step 3 is where the app's own things arrive.** The retriever dict is not in the request.
  It comes from the app (`create_app(retrievers=...)`, stored on `app.state`).

Keep this order in mind. Most design questions in this step are really "at which step
should this happen?"

---

## 1. An error is a message to a program and to a person

When a request is wrong, two readers see the error:

- **A program** (the client code). It needs to *decide what to do*: show a message
  next to a form field, retry, or give up. So it needs things it can check with code:
  a fixed error `type`, and *which field* was wrong.
- **A person** (a developer reading the response, or you in `/docs`). They need a
  sentence that says what went wrong and how to fix it: "Unknown strategy 'hybird'.
  Valid strategies: hybrid, mmr, similarity, threshold."

A good error body has both. Stripe's errors are the classic example. Each one has:

| Stripe field | What it is for | FastAPI's own 422 has it as |
|---|---|---|
| `type` | the kind of error, fixed words a program can check | `type`, e.g. `"greater_than"` |
| `param` | which field was wrong | `loc`, e.g. `["body", "k"]` |
| `message` | a sentence for a person | `msg`, e.g. `"Input should be greater than 0"` |

### Status codes, in one line each

- **4xx means "your request was wrong, fix it and try again."**
  - `404` the thing you asked for does not exist (`GET /v1/documents/999999`).
  - `422` the request was understood but a value is not allowed (`k: 0`, `"hybird"`).
- **5xx means "we broke, it's not your fault."** Retrying later might work. A client
  should never be able to cause a 500 by sending bad input. If it can, that's a bug.

### Why "one shape" matters

Right now this API sends two different 422 bodies:

```json
{"detail": "Unknown strategy 'hybird'. Valid strategies: ..."}
{"detail": [{"type": "greater_than", "loc": ["body", "k"], "msg": "...", ...}]}
```

A client now needs two pieces of code to read errors from *one* endpoint. And it
can't find out which field was wrong in the first one without parsing the
sentence. Every new endpoint that invents its own shape makes this worse. So the rule is:
**pick one error shape for the whole API, and make every error use it.**

There is a published standard shape too, RFC 9457 "Problem Details", with fields
`type`, `title`, `status`, `detail`. You don't have to use it. Knowing it exists helps when you
read other people's APIs.

---

## 2. Two kinds of checks: "shape" checks and "fact" checks

This is the main idea of step 2.

**A shape check can be answered from the request alone.**
- Is `k` a whole number? Is it above 0?
- Is `question` an empty string?
- Does this look like an email address (has an `@`, a dot)?

**A fact check needs knowledge from outside the request.**
- Is this email address *already taken*? Only the database knows.
- Does document 999999 *exist*? Only the database knows.
- Is this user *allowed* to do this? Only the login system knows.

The classic example is a sign-up form:

```
"email": "chetna@example"   -> shape check fails: not a valid email format
"email": "taken@example.com" -> shape is fine, fact check fails: already registered
```

Both are the client's fault, and both are 4xx errors. But they live in different
places:

- **Shape checks belong in the model** (Pydantic). They are free and they run before your
  code. All shape errors come back together, in one list.
- **Fact checks belong where the knowledge is.** For "email taken", that's the place that can
  reach the database: a route, a dependency or a service.

**The question to ask about any check: "what does this check need to know, and where
in the request's journey (section 0) is that knowledge available?"**

> Your turn (this is the step's design decision, so it's left to you): is
> "is `hybird` a strategy this app runs?" a shape check or a fact check? Where does
> the list of strategies come from in this app? Look at `create_app(retrievers=...)`
> in `api/main.py` and `get_retrievers` in `api/deps.py`, and remember that the tests
> hand the app their *own* dict.

### Getting every error into the same shape

Whichever place a check lives in, FastAPI and Pydantic give you ways to make its error
look like the others:

1. **Raise `ValueError` inside a Pydantic validator.** Pydantic turns it into a list
   entry with `type: "value_error"` and `msg: "Value error, <your text>"`, and FastAPI
   sends it as a normal 422. (Try the small `Demo` model from the hand-off in a REPL.)
2. **Raise `RequestValidationError` yourself**, from anywhere the request passes
   through. FastAPI sends it with its normal 422 handler, in the list shape.
3. **Register an exception handler** (`@app.exception_handler(...)`). This is one function
   that turns a kind of exception into a response, for the whole app. It's the tool for
   "every error in this API has one shape", whoever raised it.

---

## 3. Registries and "one place for each fact"

Open `api/routes/strategies.py`. Here it is, piece by piece:

```python
router = APIRouter(prefix="/v1/strategies", tags=["retrieval"])
```
A *router* is a group of routes that share a URL start. `tags` groups them in `/docs`.

```python
def list_strategies(retrievers: RetrieversDep) -> StrategyList:
```
`RetrieversDep` asks FastAPI: "give me the strategy dict". It's the **same** dict
`POST /v1/retrieve` uses to look names up (section 0, step 3).

```python
for name in sorted(retrievers)
```
Loops over the dict's keys (`"hybrid"`, `"mmr"`, ...), in A–Z order so the list is
stable.

```python
getattr(retrievers[name], "score_meaning", None)
```
"Give me this retriever's `score_meaning` if it has one, otherwise `None`." Why not
just `retrievers[name].score_meaning`? Because `score_meaning` is **not** part of the
`Retriever` contract (`retrieval/base.py`), which promises only `name` and `retrieve()`.
Seven test fakes implement that contract. Adding a required field would break all of them,
for a piece of information that is nice-to-have. The trade-off: `getattr` is a "soft"
promise. A typo like `"score_meanig"` would quietly give `None` everywhere. The other way
would be to add it to the contract and update every fake.

### The design idea: a single source of truth

A **registry** is a dict from a name to the thing that does the work:
`{"mmr": <MMR retriever>, "hybrid": <hybrid retriever>, ...}`
(`default_retrievers()` in `retrieval/registry.py`). It's how a *word* sent over HTTP
becomes an *object* in Python (step 1's lesson).

The important rule: **the list of valid names should live in exactly one place.** In
this app, three things need that list:

```
POST /v1/retrieve        looks the name up          -> uses the dict
GET  /v1/strategies      lists the names            -> uses the dict
the "unknown strategy"   says which names are valid -> should use ... ?
error message
```

If one of them keeps its *own* copy of the list (say, the `RetrievalStrategy` enum),
they can drift apart. Here's how. Phase 4 adds `"hybrid+rerank"` to the dict. The lookup and the list
both show it, but an error built from the enum would say it isn't valid. Now the API
contradicts itself. That's exactly what the `hybrid+rerank` test checks.

### Why have `GET /v1/strategies` at all

Without it, a client must *hard-code* the four names and guess what each score means.
With it, the client can **ask the server** what is allowed. That's called a
*self-describing* API. Listing the valid names inside the error message is the same idea,
just smaller: the error tells you how to fix the request.

---

## 4. A checklist for designing an endpoint's errors

Use this on any endpoint, not just this one:

1. **Who calls this, and what will they do with an error?** Show it to a person? Retry?
   Change one field?
2. **List what can go wrong.** For each: is it the client's fault (4xx) or ours (5xx)?
3. **For each check: what does it need to know, and where is that knowledge?** Request
   alone means a shape check, so it goes in the model. Needs the app, the database or the
   config means a fact check, so it goes where that's reachable.
4. **One shape for every error.** A client writes one piece of code to read them all.
5. **One place for each fact.** The names of strategies, the allowed range of `k`: each is
   written down once, and everything else reads it from there.
6. **Can the client find the rules without reading your code?** `/docs` descriptions and
   examples, `GET /v1/strategies`, errors that list the valid choices.
7. **Can a test swap the knowledge?** If the check reads the dict the app was given,
   a test can hand in fakes. If it reads a global list, the test can't.

---

## 5. Sources (read in this order, about 20 minutes each)

| Source | Read | To answer |
|---|---|---|
| [FastAPI: Handling Errors](https://fastapi.tiangolo.com/tutorial/handling-errors/) | "Use HTTPException", then "Override the default exception handlers" | What does FastAPI do on its own when a request is invalid, and how can you change the shape of every error in one place? |
| [Pydantic: Validators](https://github.com/pydantic/pydantic/blob/main/docs/concepts/validators.md) | "Field validators", then "Validation context" | What can a validator see when it runs, and what can't it see unless someone passes it in? |
| [Stripe API: Errors](https://docs.stripe.com/api/errors) | The top and the list of attributes | What does a client need in an error body to fix its own request? |
| [RFC 9457: Problem Details](https://www.rfc-editor.org/rfc/rfc9457.html) | Section 3 only ("The Problem Details JSON Object") | What fields does the standard error shape have, and which ones does our API already have under other names? |
| [NN/g: Error-Message Guidelines](https://www.nngroup.com/articles/error-message-guidelines/) | The whole article (short) | How do you word `msg` so that a person knows what to do next? |
| [Refactoring Guru: Strategy](https://refactoring.guru/design-patterns/strategy) | Already read in step 1 | Where does a new strategy get added so the API itself never changes? |
