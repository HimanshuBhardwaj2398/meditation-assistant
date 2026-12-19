# Query rewriting for Sutta Map · 20 December 2026

**Keep the original question.** No rewrite strategy consistently improved top-five recall across both evaluation sets. Use Inkling 2 Mini for further experiments with combined search. It returned 61 usable rewrites and had the lowest median latency. Nemotron gave the highest combined recall at five on the 40-question slice, but failed on 24 of 63 questions and lost ground at five on the regression set.

## Method

The run used b63020f with the local description corpus from the [previous evaluation](sutta_cards_2026-12-19.md). The manifest matched v2 and all 4,050 stored vectors matched their card text hashes. No new description embeddings were needed.

The application interpreter sent the same prompt at temperature zero with a 1,200-token cap through provider chat APIs. Groq served GPT-OSS 20B, OpenRouter served free Nemotron 3.5 Lightning, and NVIDIA served both Inkling models. Each request allowed 45 seconds of read inactivity and one retry. Questions were shuffled with seed 20261219. Up to two workers ran per Inkling model and one per other model. Provider load, quotas and backoff affect measured times. Small had timeouts and HTTP 529 responses. Nemotron encountered rate limits and truncated responses. Mini’s two failed rows hit the output cap. GPT-OSS classified 11 questions as unrelated.

For each question the first strategy searched the first rewrite alone. The combined strategy pooled the original and up to three distinct rewrites with equal-weight reciprocal rank fusion over each top ten, using k=60 and UID tie breaks. Both strategies retained the original on failure or other intent. The successful-only subsets differ by model and are unsuitable for direct model comparisons.

Voyage embedded 534 distinct search strings in batches. The evaluation ranked sutta identifiers directly with batched SQL and the project’s fusion functions, skipping final passage selection. Each search used 30 results per channel and weights of 0.5 for card vectors, 0.5 for card keywords and 0.6 for hybrid passages. Bootstrap intervals use 10,000 paired resamples and are exploratory. These previously examined sets cannot establish readiness for deployment.

All 63 original-question recall scores matched the previous app run at five and ten. Two first-hit ranks shifted by one position, moving slice MRR from 0.1704 to 0.1686. On rerun the regular retriever matched one old and one new rank. Three rewrite checks with the app returned identical top-ten membership, with a different ordering on one. Use the within-run baseline below.

The [row-level scores](../data/evals/results/sutta_rewrites_20261220.json) include ordered UID lists, response status, attempt outcomes and timing without prompt text. Combined results may require more searches than a single query. End-to-end latency and generated answer quality were not evaluated.

## Rewrite reliability and latency

| Model | Usable | Other intent | Failed | Median seconds, all | Median seconds, usable | Mean similarity |
|---|---:|---:|---:|---:|---:|---:|
| Inkling 2 Mini | 61/63 | 0 | 2 | 2.82 | 2.66 | 0.784 |
| Inkling 2 Small | 6/63 | 0 | 57 | 45.41 | 60.48 | 0.714 |
| GPT-OSS 20B | 52/63 | 11 | 0 | 8.91 | 8.91 | 0.796 |
| Nemotron Lightning | 39/63 | 0 | 24 | 8.25 | 7.88 | 0.732 |

Latency includes one possible retry and rate-limit backoff, excluding retrieval. Usable means the interpreter produced a nonempty query list different from the original singleton. Similarity is the mean cosine similarity of a successful first rewrite to its question using local BGE small English v1.5. It measures wording and semantic overlap, not factual accuracy. Questions and rewrites were not manually graded.

## suttamap_slice_v1

| Search | Recall@5 | Recall@10 | MRR@10 | Δ R@5 vs original, 95% CI | Wins / losses / ties at 5 |
|---|---:|---:|---:|---|---|
| Original | 0.2500 | 0.2750 | 0.1686 | — | — |
| Inkling 2 Mini first | 0.2000 | 0.2500 | 0.1683 | -0.0500 [-0.2000, +0.0875] | 4 / 6 / 30 |
| Inkling 2 Mini combined | 0.2750 | 0.3375 | 0.2174 | +0.0250 [-0.1000, +0.1500] | 5 / 3 / 32 |
| Inkling 2 Small first | 0.2500 | 0.2750 | 0.1686 | +0.0000 [+0.0000, +0.0000] | 0 / 0 / 40 |
| Inkling 2 Small combined | 0.2500 | 0.2750 | 0.1686 | +0.0000 [+0.0000, +0.0000] | 0 / 0 / 40 |
| GPT-OSS 20B first | 0.1875 | 0.2500 | 0.1401 | -0.0625 [-0.1750, +0.0375] | 2 / 5 / 33 |
| GPT-OSS 20B combined | 0.2375 | 0.2875 | 0.1794 | -0.0125 [-0.1125, +0.0750] | 3 / 3 / 34 |
| Nemotron Lightning first | 0.2875 | 0.3250 | 0.1878 | +0.0375 [+0.0000, +0.0875] | 3 / 0 / 37 |
| Nemotron Lightning combined | 0.3000 | 0.3000 | 0.2092 | +0.0500 [+0.0000, +0.1125] | 3 / 0 / 37 |

### Successful rewrites only

| Model | Rows | Original R@5 | First R@5 | Combined R@5 | Combined colloquial R@5 vs original |
|---|---:|---:|---:|---:|---|
| Inkling 2 Mini | 38 | 0.2632 | 0.2105 | 0.2895 | 0.2167 vs 0.2000 (30 rows) |
| Inkling 2 Small | 3 | 0.0000 | 0.0000 | 0.0000 | 0.0000 vs 0.0000 (3 rows) |
| GPT-OSS 20B | 31 | 0.2581 | 0.1774 | 0.2419 | 0.1522 vs 0.1739 (23 rows) |
| Nemotron Lightning | 20 | 0.2000 | 0.2750 | 0.3000 | 0.2333 vs 0.2000 (15 rows) |

## retrieval_v1

| Search | Recall@5 | Recall@10 | MRR@10 | Δ R@5 vs original, 95% CI | Wins / losses / ties at 5 |
|---|---:|---:|---:|---|---|
| Original | 0.4783 | 0.5217 | 0.3207 | — | — |
| Inkling 2 Mini first | 0.3044 | 0.4348 | 0.2385 | -0.1739 [-0.3913, +0.0000] | 1 / 5 / 17 |
| Inkling 2 Mini combined | 0.4348 | 0.4783 | 0.2924 | -0.0435 [-0.1739, +0.0870] | 1 / 2 / 20 |
| Inkling 2 Small first | 0.4348 | 0.4783 | 0.3098 | -0.0435 [-0.1304, +0.0000] | 0 / 1 / 22 |
| Inkling 2 Small combined | 0.4348 | 0.4783 | 0.3446 | -0.0435 [-0.1304, +0.0000] | 0 / 1 / 22 |
| GPT-OSS 20B first | 0.1739 | 0.2609 | 0.1091 | -0.3044 [-0.4783, -0.1304] | 0 / 7 / 16 |
| GPT-OSS 20B combined | 0.3913 | 0.4783 | 0.2101 | -0.0870 [-0.2174, +0.0000] | 0 / 2 / 21 |
| Nemotron Lightning first | 0.2609 | 0.3913 | 0.2100 | -0.2174 [-0.4348, +0.0000] | 1 / 6 / 16 |
| Nemotron Lightning combined | 0.3913 | 0.5652 | 0.2424 | -0.0870 [-0.3044, +0.1304] | 2 / 4 / 17 |

### Successful rewrites only

| Model | Rows | Original R@5 | First R@5 | Combined R@5 | Combined colloquial R@5 vs original |
|---|---:|---:|---:|---:|---|
| Inkling 2 Mini | 23 | 0.4783 | 0.3043 | 0.4348 | 0.1538 vs 0.3077 (13 rows) |
| Inkling 2 Small | 3 | 0.6667 | 0.3333 | 0.3333 | 0.3333 vs 0.6667 (3 rows) |
| GPT-OSS 20B | 21 | 0.5238 | 0.1905 | 0.4286 | 0.1818 vs 0.3636 (11 rows) |
| Nemotron Lightning | 19 | 0.4737 | 0.2105 | 0.3684 | 0.3000 vs 0.3000 (10 rows) |
