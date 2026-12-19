# Sutta Cards retrieval test · 19 December 2026

**Keep hybrid as the default.** The descriptions recovered the earlier map’s large losses, but the paired comparisons against both hybrid controls remain inconclusive. These two sets have been used before. Promotion requires a fresh held-out set.

## Setup

The separate Neon test branch matched corpus manifest v2. Migration d5e8f2a4c6b1 added the description cache. All 4,050 descriptions loaded and had Voyage vectors. The experiment used code b63020f plus the uncommitted descriptions. The SHA-256 of the concatenated batch files in filename order is 15d554dd2e18127717e65bd4d166c252a5d17754700dc5b35d0a0414932d894d.

Both card strategies used card vector 0.5, card keyword 0.5 and chunk hybrid 0.6, with 30 results per channel, RRF constant 60 and 20 candidates. No classifier, links or guidance affected ranking. Both runs scored by sutta at 5 and 10 with Langfuse disabled. All 252 question and strategy pairs returned scores without errors.

## Results

Recall averages the fraction of labeled suttas retrieved per question. MRR measures how early the first correct result appears.

| Strategy | Slice R@5 | R@10 | MRR | Retrieval v1 R@5 | R@10 | MRR |
|---|---:|---:|---:|---:|---:|---:|
| Hybrid | .2250 | .2750 | .1175 | .4348 | .5217 | .3094 |
| Hybrid, one per sutta | .2250 | .2750 | .1300 | .4348 | .5652 | .3138 |
| Blurb cards | .2125 | .2625 | .1292 | .2609 | .3913 | .1226 |
| Description cards | .2500 | .2750 | .1704 | .4783 | .5217 | .3207 |

[40-question slice](../data/evals/results/b63020f-20261219T132844.json) · [23-question regression set](../data/evals/results/b63020f-20261219T132858.json)

The slice R@5 gain over either hybrid control was 2.5 percentage points (paired bootstrap 95% interval −10 to +15). The new cards improved five rows, lost three and tied 32. On the 32 colloquial rows, R@5 rose from .1562 to .1875 versus hybrid, while R@10 fell from .2188 to .1875.

On retrieval v1, the R@5 gain over blurbs was 21.74 points (95% interval +4.35 to +39.13). The gain over hybrid was 4.35 points (−13.04 to +26.09). Canonical MRR rose from .4117 to .6393 against hybrid, while colloquial MRR fell from .2308 to .0756. Small subgroups warrant caution.

## Smoke test and next steps

Both card versions returned five identified suttas for each of five separate smoke questions. The description version ranked AN 7.61 first for sleepiness and SN 3.13 first for overeating. Its five searches took 12.1–26.1 seconds each during concurrent evaluations. Measure isolated latency before deployment.

Both versions surfaced MN 144, which records a suicide, for a question about helping a dying parent (fifth with descriptions and fourth with blurbs). Avoiding crisis phrasing in the card is insufficient protection. Test the planned separate safety routing and handling of study-only sources before exposing results to people seeking support.

Keep the settings frozen. Evaluate on new independently labeled everyday questions, including caregiver and grief scenarios. These tests measured retrieval only.
