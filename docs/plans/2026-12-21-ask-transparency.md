# How Ask found an answer

Proposal · 21 December 2026 · Branch `plan/ask-transparency-langfuse`

A reader should be able to tell which search ran, why it ran, which passages the model saw and where the answer cites them. A developer should be able to locate a slow or failed step in the same request. Keep these two views independent of whether Langfuse is reachable.

## Reader experience

Keep **Auto** selected initially. Place a labeled search method selector next to the submit button in `console/src/Ask.tsx`. Show one line explaining the current choice. Remember the method for this tab, never the question in browser storage. A saved method that is no longer available resets visibly to Auto. Changing the selector alone makes no request and never relabels an existing answer.

Example of a completed request, with illustrative numbers only

> **Auto → Three-part search** · 5 passages found · 4 sent to the model · 2 cited<br>
> **How this answer was made** ▾
>
> 1. **Chose a method.** You asked for both instructions and an example.
> 2. **Searched three angles.** Practice, examples and concepts each returned 5 matches. Expand an angle to inspect its search steps.
> 3. **Combined results.** Alternated between lists, skipped repeated passages and stopped at 5.
> 4. **Selected evidence.** Sent the first 4 passages to the answer model. Open any passage to read it in context.
> 5. **Wrote the answer.** The answer references [1] and [3]. Select a number to read its source.
>
> **Try another method** · Hybrid ▾ · **Run again**

Use a compact summary and native `details` with an ordered list. Each step can show elapsed time and its own nested operations. Keep the answer and citations first on phones. Use text for fallback and failure states. Never present a citation as proof of correctness. A list of execution steps describes observable actions only. Exclude private reasoning, inferred personal traits, hidden prompts and internal service links.

Run again submits the *original* question with the newly chosen method, keeps the previous result visible on failure and lets the reader switch between the last two results in memory. Show the normal usage cost before rerunning. A new question clears the comparison. Keep advanced tuning in [Compare searches](../../console/src/Playground.tsx).

## What runs today

- [Ask](../../api/routes/answer.py) calls `POST /v1/answer` once per question. [Routing](../../retrieval/registry.py) checks for a named text, then a broad question, then falls back to Hybrid. Ambiguous steps may return a clarification. The separate agent chat loop does not run here.
- [Answer generation](../../retrieval/answering.py) normally selects up to four passages, or five for named lookups. It prepares a citation record for **each context passage** before writing. Count the distinct valid inline labels in the final text separately using the same rules as [CitedText](../../console/src/Answer.tsx). Ignore unknown labels and repeated references when counting. Do not change citation numbering.
- [Search](../../retrieval/query.py), answer generation and [LLM calls](../../retrieval/llm_client.py) already create observations. Ask lacks a common request root. The [tracer](../../observability/langfuse.py) flushes at root exit. The [Render blueprint](../../render.yaml) sets production tracing off. Existing instrumentation can include raw queries, messages, answers and provider errors.

## Change 1 · Make the existing Auto route explain itself

Start with [API tests](../../tests/api/test_answer.py). Record one request-local timeline using a monotonic clock and stable step IDs. Capture decisions where they happen, including early exits. Pass structured events through a scoped recorder with a no-op default and reset it in a finally block. Never store a current request on shared retrievers. Test overlapping requests.

Add an optional `execution` field to [AnswerOut](../../api/schemas.py). Keep all current fields. An old client can ignore this object. A new client receiving an old response should omit the breakdown. Example of a complete early exit

```json
{
  "execution": {
    "version": 1,
    "requested": "auto",
    "resolved": null,
    "outcome": "clarification",
    "duration_ms": 2,
    "steps": [
      {"id":"1","parent_id":null,"kind":"route","status":"ok","reason":"missing_step_reference","duration_ms":2}
    ]
  }
}
```

Use typed, allowlisted step fields and reason codes. Translate them into readable copy in the UI. A completed step may carry counts, ranked passage references, a facet, a fallback code or valid citation numbers. Use the existing response passages for text. Record only executed operations, including partial failures. A clarification has no retrieval or generation. Empty retrieval has no generation. Preserve HTTP status, detail and Retry-After on errors and include safe completed steps when available. Do not imply a stage finished on a network disconnect.

| Method | Operations to record when executed | Reader-facing distinction |
|---|---|---|
| Hybrid | Semantic search, keyword search, rank fusion, enrichment | Indicate keyword-only fallback separately from normal fusion |
| Three-part | One child search per facet, interleaving and duplicate skips | Record actual skips before the limit, not all unused candidates |
| Specific sutta | Resolve ID or title, scope to discourse, select sections | Distinguish ambiguous text, missing section and successful lookup |
| SuttaMap | Classify practice needs, run enabled channels, fuse, choose passages, fill remaining slots | Separate map matches from Hybrid backfill. Do not display a guessed diagnosis |

Instrument [three-part](../../retrieval/three_part.py), [lookup](../../retrieval/sutta_lookup.py) and [SuttaMap](../../suttamap/service.py) at their decision points. Report only channels used by the configured map. Derive context membership inside the answer service, where truncation actually happens. Record parent durations as inclusive. Never sum nested timings.

## Change 2 · Add deliberate method selection

Add optional `strategy` to `AnswerRequest`, defaulting to `auto`. Keep automatic selection unchanged. Add an Ask capability flag to [the strategies endpoint](../../api/routes/strategies.py) for the four supported overrides. Only expose manual choices when the API explicitly advertises Ask support. Older servers may silently ignore an unknown request field. Keep Auto usable when discovery fails.

| Choice | Behavior |
|---|---|
| Auto | Keep current precedence. Show the actual matching rule, such as a named ID or a broad explanation. |
| Hybrid | Search by meaning and words. Warn when leaving a named text’s scope. |
| Three-part search | Search for practice, examples and concepts. |
| Specific sutta | Require one identifiable text. Ask for clarification before retrieval if missing or ambiguous. |
| SuttaMap | Match practice needs and return distinct discourses. Explain the extra model call. |

Validate against the live registry and the Ask allowlist. Return 422 for unsupported selections and offer Auto explicitly. Preserve ambiguous-step clarification. A deliberate override uses reason `user_selected`. For SuttaMap, reserve one turn **before** model-assisted retrieval and reuse that reservation for generation. The current route charges only after search. Follow the [playground](../../api/routes/playground.py) precedent and test exhausted budgets, empty results and no double charge. Keep ordinary empty searches free.

## Change 3 · Trace the same operations in Langfuse

Use the existing tracer and one root per request. The diagram shows an illustrative Three-part run. Reuse existing observations and add only missing boundaries.

```text
ask.request
├── ask.route
├── ask.retrieve (three_part)
│   ├── retrieval.search (practice) → semantic, fts, fusion, enrich
│   ├── retrieval.search (examples) → semantic, fts, fusion, enrich
│   ├── retrieval.search (concepts) → semantic, fts, fusion, enrich
│   └── ask.merge
├── ask.context
├── retrieval.answer
│   └── llm.completion (generation)
└── ask.citations
```

- Start the root before routing and finish it on success, clarification, empty results, throttling or failure. Attach a random request ID, release, requested and resolved method, reason code, outcome, degradation and aggregate counts. Use stable step IDs to correlate both views. Never return the Langfuse dashboard URL from Ask.
- For SuttaMap, nest classifier generation, channels, fusion, passage selection and backfill under retrieval. Record counts and duration per channel. For model retries record actual model, attempt, safe error category and provider-reported usage when available. Avoid counting usage twice. Missing usage stays unknown.
- Before enabling any public export, apply a metadata-only allowlist at observation creation, update and exception capture across the shared tracer, including nested model calls. Exclude raw inputs, outputs, questions, answer text, prompts, excerpts, embeddings, provider exceptions and identifiers tied to readers. Test with unique sentinel strings in every field and inspect serialized exports. Audit other routes using the same global switch, including playground trace links and agent calls. Keep hosted evaluation datasets separate.
- A failed export must never retry application work or change the response. Test disabled tracing, SDK entry and exit failures, and export timeouts. Measure root flush overhead. Prefer batched export with shutdown flush for the API if synchronous flush affects latency. Preserve explicit CLI and evaluation flushes.
- Monitor p50 and p95 by method, empty results, clarification, fallback, generation failure and token usage. Inspect slow child operations before changing routing. Citation count measures usage, not grounding quality.

## Change 4 · Roll out and verify

1. Ship the completed Auto timeline first. Test a named ID, broad request, ordinary question, unspecified step, no matches, keyword-only fallback, invalid citation and failed generation. Check keyboard navigation, mobile layout and source links. Keep the initial JSON response. Show a single pending state until it arrives.
2. Add overrides and reruns behind capability discovery. Test new UI against old API and the reverse. Confirm a failed rerun preserves the previous answer and a changed selector never rewrites its history.
3. Verify one trace tree per synthetic request with a fake exporter, then a private test project. Keep public export off pending review of redaction, retention, access, sampling and cost. Compare latency with tracing off and on.
4. Deploy the API on Render first. Confirm the live strategy list **and** a real Hybrid and SuttaMap answer with matching execution metadata before publishing Pages. Confirm a fresh browser can select both methods and inspect their citations. Roll back manual choices by removing the capability flag. Disable exports independently.
5. If readers need live progress, add a streaming endpoint using the same event schema with started, completed and failed events plus a final answer. Keep the JSON endpoint for compatibility. Never simulate progress with timers.

### First verification commands

```sh
poetry run python -m pytest tests/api/test_answer.py tests/api/test_sutta_search.py tests/api/test_engine_lifespan.py tests/retrieval/test_answering.py tests/retrieval/test_query_tracing.py tests/retrieval/test_tracing.py
npm --prefix console test
npm --prefix console run build
```
